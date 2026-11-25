"""Loki LogQL collector (read-only query_range)."""
from __future__ import annotations

import time
from urllib.parse import quote

import httpx

from sre_agent.collectors.base import CollectResult, cap_text
from sre_agent.models import Evidence, Incident


class LokiCollector:
    name = "loki"

    def __init__(self, base_url: str, logql: str | None = None,
                 limit: int = 500, lookback_s: int = 3600, timeout: float = 20.0):
        self.base = base_url.rstrip("/")
        self.logql = logql or '{job=~".+"} |~ "(?i)(error|exception|fatal|panic|oom|crash)"'
        self.limit = limit
        self.lookback_s = lookback_s
        self.timeout = timeout

    async def collect(self, incident: Incident, client: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        end_ns = int(time.time() * 1e9)
        start_ns = end_ns - self.lookback_s * int(1e9)
        try:
            r = await client.get(
                f"{self.base}/loki/api/v1/query_range",
                params={
                    "query": self.logql,
                    "start": start_ns, "end": end_ns,
                    "limit": self.limit, "direction": "backward",
                },
                timeout=self.timeout,
            )
            r.raise_for_status()
            res.evidence.append(Evidence.make(
                "loki", "log", self.logql, cap_text(r.text),
                time_range=(start_ns / 1e9, end_ns / 1e9),
                meta={"_seq": seq[0], "limit": self.limit},
            ))
            seq[0] += 1
        except Exception as e:  # noqa: BLE001
            res.errors.append(f"loki: {e}")
        return res
