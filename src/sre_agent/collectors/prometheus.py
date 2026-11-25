"""Prometheus HTTP API collector (read-only instant + range queries)."""
from __future__ import annotations

import time

import httpx

from sre_agent.collectors.base import CollectResult, cap_text
from sre_agent.models import Evidence, Incident

DEFAULT_QUERIES = [
    ('rate(http_requests_total{job=~".+"}[5m])', "http_rps"),
    ('histogram_quantile(0.99, sum(rate(http_request_duration_seconds_bucket[5m])) by (le))', "p99_latency"),
    ('rate(container_cpu_usage_seconds_total[5m])', "cpu_rate"),
    ('container_memory_working_set_bytes', "mem_bytes"),
    ('kube_pod_container_status_restarts_total', "restarts"),
    ('up', "up"),
]


class PrometheusCollector:
    name = "prometheus"

    def __init__(self, base_url: str, queries: list[tuple[str, str]] | None = None,
                 timeout: float = 15.0):
        self.base = base_url.rstrip("/")
        self.queries = queries or DEFAULT_QUERIES
        self.timeout = timeout

    async def collect(self, incident: Incident, client: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        end = time.time()
        start = end - 3600
        for promql, label in self.queries:
            try:
                r = await client.get(
                    f"{self.base}/api/v1/query",
                    params={"query": promql},
                    timeout=self.timeout,
                )
                r.raise_for_status()
                body = cap_text(r.text)
                res.evidence.append(Evidence.make(
                    "prometheus", "metric", promql, body,
                    time_range=(start, end), meta={"_seq": seq[0], "label": label},
                ))
                seq[0] += 1
            except Exception as e:  # noqa: BLE001 - collector must not die
                res.errors.append(f"prometheus {label}: {e}")
        return res
