"""Search query builder: error signature -> 3-6 targeted queries."""
from __future__ import annotations

import re

from sre_agent.models import Incident, Signal

STOP = {"the", "a", "an", "is", "are", "was", "were", "in", "on", "at", "to", "of", "for", "and", "or"}


def error_signature(incident: Incident, signals: list[Signal]) -> str:
    """Best error string for search: top signal detail or incident title."""
    for s in sorted(signals, key=lambda x: -x.score):
        d = s.details
        for key in ("template", "sample", "matches"):
            v = d.get(key)
            if isinstance(v, str) and len(v) > 8:
                return v[:160]
            if isinstance(v, list) and v and isinstance(v[0], str):
                return v[0][:160]
        if s.summary:
            return s.summary[:160]
    return incident.title or incident.raw_text[:120]


def build_queries(incident: Incident, signals: list[Signal]) -> list[dict]:
    sig = error_signature(incident, signals)
    product = incident.service or incident.versions.get("app") or "kubernetes"
    version = next(iter(incident.versions.values()), "") if incident.versions else ""
    queries = []
    # Q1 exact error string (truncated, no hostnames)
    queries.append({"q": sig[:140], "tier_hint": "exact", "engine": "web"})
    # Q2 product + version + symptom
    if version:
        queries.append({"q": f"{product} {version} error {sig[:60]}", "tier_hint": "kb", "engine": "web"})
    # Q3 troubleshooting
    queries.append({"q": f"{product} troubleshooting {sig[:60]}", "tier_hint": "kb", "engine": "web"})
    # Q4 github issues
    queries.append({"q": f"{product} {sig[:60]}", "tier_hint": "github", "engine": "github"})
    # Q5 stackexchange
    queries.append({"q": f"{product} {sig[:50]} site:serverfault.com OR site:stackoverflow.com OR site:dba.stackexchange.com",
                    "tier_hint": "stackexchange", "engine": "web"})
    # Q6 OSV/NVD if version known
    if version:
        queries.append({"q": f"{product} {version} vulnerability OR CVE", "tier_hint": "vuln", "engine": "osv"})
    return queries[:6]
