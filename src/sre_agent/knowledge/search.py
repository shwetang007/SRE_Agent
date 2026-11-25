"""Search ladder: SearXNG -> ddgs -> (optional) metered APIs. Cached + budgeted."""
from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from sre_agent.infra import QuotaManager, RunStore


@dataclass
class SearchHit:
    url: str
    title: str
    snippet: str = ""
    engine: str = ""
    tier: int = 4


TIER_BY_DOMAIN = [
    (1, ("kubernetes.io", "docs.", "man7.org", "rfc-editor.org", "cloud.google.com", "docs.aws.amazon.com",
         "learn.microsoft.com", "statuspage.io", "status.", "nvd.nist.gov", "osv.dev", "cisa.gov")),
    (2, ("github.com", "gitlab.com", "bitbucket.org")),
    (3, ("stackoverflow.com", "serverfault.com", "dba.stackexchange.com", "unix.stackexchange.com",
         "superuser.com", "stackexchange.com", "news.ycombinator.com")),
]


def tier_for_url(url: str) -> int:
    u = url.lower()
    for tier, domains in TIER_BY_DOMAIN:
        if any(d in u for d in domains):
            return tier
    return 4


class SearchLadder:
    def __init__(self, store: RunStore, quota: QuotaManager,
                 searxng_url: str = "http://localhost:8888",
                 brave_key: str | None = None, tavily_key: str | None = None,
                 serper_key: str | None = None):
        self.store = store
        self.quota = quota
        self.searxng = searxng_url.rstrip("/")
        self.keys = {"brave": brave_key, "tavily": tavily_key, "serper": serper_key}

    async def search(self, query: str, max_results: int = 8,
                     client: httpx.AsyncClient | None = None) -> list[SearchHit]:
        client = client or httpx.AsyncClient(timeout=20.0)
        own = client is None or client.is_closed
        try:
            ck = f"search:{query[:120]}"
            cached = self.store.cache_get(ck)
            if cached:
                import json
                return [SearchHit(**h) for h in json.loads(cached)]
            hits = await self._searxng(query, max_results, client)
            if not hits:
                hits = await self._ddgs(query, max_results)
            if not hits:
                hits = await self._metered(query, max_results, client)
            import json
            self.store.cache_set(ck, json.dumps([h.__dict__ for h in hits]), ttl_s=21600)
            return hits
        finally:
            if own:
                await client.aclose()

    async def _searxng(self, q: str, n: int, client: httpx.AsyncClient) -> list[SearchHit]:
        try:
            r = await client.get(f"{self.searxng}/search",
                                 params={"q": q, "format": "json", "pageno": 1}, timeout=15.0)
            if r.status_code != 200:
                return []
            data = r.json()
            return [SearchHit(url=x.get("url", ""), title=x.get("title", ""),
                              snippet=x.get("content", ""), engine="searxng",
                              tier=tier_for_url(x.get("url", "")))
                    for x in data.get("results", [])[:n] if x.get("url")]
        except Exception:
            return []

    async def _ddgs(self, q: str, n: int) -> list[SearchHit]:
        try:
            from ddgs import DDGS  # type: ignore
            with DDGS() as d:
                out = []
                for r in d.text(q, max_results=n):
                    url = r.get("href") or r.get("url") or ""
                    out.append(SearchHit(url=url, title=r.get("title", ""),
                                         snippet=r.get("body", ""), engine="ddgs",
                                         tier=tier_for_url(url)))
                return out
        except Exception:
            return []

    async def _metered(self, q: str, n: int, client: httpx.AsyncClient) -> list[SearchHit]:
        # optional budget-tracked metered providers
        if self.keys.get("tavily"):
            try:
                r = await client.post("https://api.tavily.com/search",
                                       json={"api_key": self.keys["tavily"], "query": q,
                                             "max_results": n}, timeout=20.0)
                if r.ok:
                    self.quota.record_fetch("tavily")
                    return [SearchHit(url=x.get("url", ""), title=x.get("title", ""),
                                      snippet=x.get("content", ""), engine="tavily",
                                      tier=tier_for_url(x.get("url", "")))
                            for x in r.json().get("results", [])[:n]]
            except Exception:
                pass
        if self.keys.get("serper"):
            try:
                r = await client.post("https://google.serper.dev/search",
                                       json={"q": q},
                                       headers={"X-API-KEY": self.keys["serper"]}, timeout=20.0)
                if r.ok:
                    self.quota.record_fetch("serper")
                    return [SearchHit(url=x.get("link", ""), title=x.get("title", ""),
                                      snippet=x.get("snippet", ""), engine="serper",
                                      tier=tier_for_url(x.get("link", "")))
                            for x in r.json().get("organic", [])[:n]]
            except Exception:
                pass
        return []
