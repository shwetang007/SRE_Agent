import json

import pytest

from sre_agent.config import ProviderSpec
from sre_agent.llm.router import LLMRouter


def spec(name="fake", **kw):
    return ProviderSpec(name=name, base_url="http://x", model="m", key_env=None, **kw)


@pytest.mark.asyncio
async def test_router_failover_on_429():
    """First provider 429s, second succeeds."""
    import httpx

    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"retry-after": "0"}, text="rate limited")
        return httpx.Response(200, json={
            "choices": [{"message": {"content": "hello"}}],
            "usage": {"total_tokens": 5}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    router = LLMRouter([spec("p1"), spec("p2")], client=client)
    content, meta = await router.chat([{"role": "user", "content": "hi"}])
    assert content == "hello"
    assert meta["provider"] == "p2"
    await client.aclose()


@pytest.mark.asyncio
async def test_router_all_fail():
    import httpx
    from sre_agent.llm.router import AllProvidersFailed

    def handler(request):
        return httpx.Response(500, text="boom")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    router = LLMRouter([spec("p1")], client=client)
    # circuit opens after 3 failures; loop will retry then give up
    with pytest.raises(AllProvidersFailed):
        for _ in range(3):
            await router.chat([{"role": "user", "content": "hi"}])
    await client.aclose()


def test_rate_limit_gate():
    import time
    st = __import__("sre_agent.llm.router", fromlist=["ProviderState"]).ProviderState(
        spec=spec(rpm=2))
    router = LLMRouter([st.spec])
    st = router.states[0]
    assert router._acquire(st)
    router._record(st, 10)
    router._record(st, 10)
    assert not router._acquire(st)  # rpm=2 exhausted
