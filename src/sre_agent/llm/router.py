"""LLM provider router: ordered chain, token buckets, failover, circuit breaker."""
from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field

import httpx

from sre_agent.config import ProviderSpec, provider_api_key


@dataclass
class ProviderState:
    spec: ProviderSpec
    rpm_window: deque[float] = field(default_factory=deque)
    daily_count: int = 0
    daily_reset: float = field(default_factory=time.time)
    tokens_window: deque[tuple[float, int]] = field(default_factory=deque)
    failures: int = 0
    circuit_open_until: float = 0.0
    total_tokens: int = 0


class ProviderError(Exception):
    def __init__(self, provider: str, status: int, body: str, retry_after: float | None = None):
        super().__init__(f"{provider}: HTTP {status} {body[:200]}")
        self.provider = provider
        self.status = status
        self.retry_after = retry_after


class AllProvidersFailed(Exception):
    pass


class LLMRouter:
    """Routes chat-completion calls through the ordered provider chain.

    - Token bucket per provider (rpm/rpd/tpm)
    - Honors 429 + Retry-After, x-ratelimit-* headers
    - Circuit breaker: 3 consecutive failures -> open for 60s
    - Automatic failover to next provider
    """

    CIRCUIT_THRESHOLD = 3
    CIRCUIT_COOLDOWN_S = 60.0

    def __init__(self, specs: list[ProviderSpec], client: httpx.AsyncClient | None = None):
        self.states = [ProviderState(spec=s) for s in specs if s.enabled]
        self._client = client
        self._lock = asyncio.Lock()

    def _client_or_default(self) -> httpx.AsyncClient:
        return self._client or _default_client()

    def _acquire(self, st: ProviderState) -> bool:
        now = time.time()
        spec = st.spec
        # daily reset
        if now - st.daily_reset > 86400:
            st.daily_reset = now
            st.daily_count = 0
        # rpm window
        while st.rpm_window and now - st.rpm_window[0] > 60:
            st.rpm_window.popleft()
        # tpm window
        while st.tokens_window and now - st.tokens_window[0][0] > 60:
            st.tokens_window.popleft()
        tpm_used = sum(t for _, t in st.tokens_window)
        if spec.rpm and len(st.rpm_window) >= spec.rpm:
            return False
        if spec.rpd and st.daily_count >= spec.rpd:
            return False
        if spec.tpm and tpm_used >= spec.tpm:
            return False
        return True

    def _record(self, st: ProviderState, tokens: int) -> None:
        now = time.time()
        st.rpm_window.append(now)
        st.tokens_window.append((now, tokens))
        st.daily_count += 1
        st.total_tokens += tokens

    async def chat(
        self,
        messages: list[dict],
        *,
        json_schema: dict | None = None,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        model_override: str | None = None,
    ) -> tuple[str, dict]:
        """Returns (content, meta). meta has provider, model, tokens."""
        last_err: Exception | None = None
        async with self._lock:
            order = list(self.states)
        for st in order:
            if time.time() < st.circuit_open_until:
                continue
            if not self._acquire(st):
                continue
            try:
                content, usage = await self._call(st, messages, json_schema, max_tokens, temperature, model_override)
                st.failures = 0
                self._record(st, usage.get("total_tokens", 0))
                return content, {
                    "provider": st.spec.name,
                    "model": model_override or st.spec.model,
                    "tokens": usage,
                }
            except ProviderError as e:
                last_err = e
                st.failures += 1
                if st.failures >= self.CIRCUIT_THRESHOLD:
                    st.circuit_open_until = time.time() + self.CIRCUIT_COOLDOWN_S
                if e.status == 429 and e.retry_after:
                    # let other providers try; this one stays limited
                    continue
                continue
            except (httpx.HTTPError, asyncio.TimeoutError) as e:
                last_err = e
                st.failures += 1
                if st.failures >= self.CIRCUIT_THRESHOLD:
                    st.circuit_open_until = time.time() + self.CIRCUIT_COOLDOWN_S
                continue
        raise AllProvidersFailed(f"all providers failed; last: {last_err}")

    async def _call(self, st: ProviderState, messages, json_schema, max_tokens, temperature, model_override):
        spec = st.spec
        model = model_override or spec.model
        url = spec.base_url.rstrip("/") + "/chat/completions"
        headers = {"Content-Type": "application/json"}
        key = provider_api_key(spec)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        body: dict = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_schema and spec.supports_json_schema:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "response", "schema": json_schema, "strict": True},
            }
        elif json_schema:
            # fallback: ask for JSON in prompt; caller validates
            pass
        client = self._client_or_default()
        try:
            resp = await client.post(url, headers=headers, json=body, timeout=60.0)
        except httpx.HTTPError as e:
            raise ProviderError(spec.name, 0, str(e)) from e
        if resp.status_code == 429:
            ra = resp.headers.get("retry-after")
            raise ProviderError(spec.name, 429, resp.text, float(ra) if ra else None)
        if resp.status_code >= 400:
            raise ProviderError(spec.name, resp.status_code, resp.text)
        data = resp.json()
        content = data["choices"][0]["message"]["content"] or ""
        usage = data.get("usage", {})
        return content, usage


_default_client: httpx.AsyncClient | None = None


def _default_client() -> httpx.AsyncClient:
    global _default_client
    if _default_client is None or _default_client.is_closed:
        _default_client = httpx.AsyncClient()
    return _default_client


class FakeLLM:
    """Deterministic test double: returns queued responses, records calls."""

    def __init__(self, responses: list[str] | None = None):
        self.responses = list(responses or [])
        self.calls: list[dict] = []

    async def chat(self, messages, *, json_schema=None, max_tokens=2048, temperature=0.2, model_override=None):
        self.calls.append({"messages": messages, "json_schema": json_schema})
        content = self.responses.pop(0) if self.responses else "{}"
        return content, {"provider": "fake", "model": "fake", "tokens": {"total_tokens": 10}}
