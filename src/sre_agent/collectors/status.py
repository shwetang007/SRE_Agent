"""Cloud/vendor status feed collector (Statuspage-style JSON)."""
from __future__ import annotations

import httpx

from sre_agent.collectors.base import CollectResult, cap_text
from sre_agent.models import Evidence, Incident

DEFAULT_FEEDS = {
    "aws": "https://health.aws.amazon.com/public/currentevents",
    "gcp": "https://status.cloud.google.com/incidents.json",
    "azure": "https://status.azure.com/api/v2/incidents/active.json",
    "github": "https://www.githubstatus.com/api/v2/status.json",
    "cloudflare": "https://www.cloudflarestatus.com/api/v2/status.json",
}


class StatusFeedCollector:
    name = "status_feed"

    def __init__(self, feeds: dict[str, str] | None = None):
        self.feeds = feeds or DEFAULT_FEEDS

    async def collect(self, incident: Incident, client: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        for name, url in self.feeds.items():
            try:
                r = await client.get(url, timeout=15.0,
                                     headers={"User-Agent": "sre-agent/0.1 (+https://github.com)"})
                r.raise_for_status()
                res.evidence.append(Evidence.make(
                    "status_feed", "status", f"{name} status", cap_text(r.text),
                    meta={"_seq": seq[0], "provider": name, "url": url},
                ))
                seq[0] += 1
            except Exception as e:  # noqa: BLE001
                res.errors.append(f"status {name}: {e}")
        return res
