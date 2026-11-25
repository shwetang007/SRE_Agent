"""Kubernetes failure-pattern rules — deterministic, no LLM."""
from __future__ import annotations

import json
import re

from sre_agent.models import Evidence, Signal

RULES = [
    ("oomkilled", 0.95, re.compile(r'"reason":\s*"OOMKilled"|OOMKilled|reason.{0,20}OOM', re.I),
     "Container was OOMKilled — memory limit too low or leak."),
    ("crashloop", 0.9, re.compile(r'CrashLoopBackOff', re.I),
     "Pod is in CrashLoopBackOff — repeated container crashes."),
    ("imagepull", 0.9, re.compile(r'ImagePullBackOff|ErrImagePull|imagePull', re.I),
     "Image pull failing — bad tag, missing registry creds, or rate limit."),
    ("evicted", 0.85, re.compile(r'Evicted', re.I),
     "Pod evicted — usually node disk/memory pressure."),
    ("probe_fail", 0.8, re.compile(r'(liveness|readiness|startup)[Pp]robe.{0,40}(fail|unhealthy)|probe failed', re.I),
     "Health probe failing — app unhealthy or probe misconfigured."),
    ("unschedulable", 0.85, re.compile(r'Unschedulable|Insufficient (cpu|memory)', re.I),
     "Pod cannot be scheduled — insufficient cluster resources."),
    ("dns", 0.75, re.compile(r'NXDOMAIN|DNS resolution|i/o timeout.{0,30}dns|CoreDNS', re.I),
     "DNS resolution failures."),
    ("throttling", 0.7, re.compile(r'cpu.{0,20}throttl|CFS throttl', re.I),
     "CPU throttling detected — quota too low for burst."),
    ("cert_expiry", 0.8, re.compile(r'certificate.{0,30}(expired|not yet valid)|x509:', re.I),
     "TLS certificate problem."),
    ("conn_pool", 0.75, re.compile(r'connection.{0,20}(pool|timeout|refused)|too many connections|HikariPool', re.I),
     "Database/connection pool exhaustion pattern."),
    ("disk_full", 0.85, re.compile(r'no space left on device|disk.{0,10}full|DiskPressure', re.I),
     "Disk full or disk pressure."),
]


def analyze_k8s_evidence(evidence: list[Evidence]) -> list[Signal]:
    signals: list[Signal] = []
    for ev in evidence:
        if ev.source != "k8s":
            continue
        for kind, score, pat, summary in RULES:
            matches = pat.findall(ev.content)
            if matches:
                signals.append(Signal(
                    id=f"sig-{kind}-{ev.ref}", kind=kind, score=score,
                    summary=f"{summary} ({len(matches)} match(es))",
                    evidence_refs=[ev.ref],
                    details={"matches": len(matches), "sample": matches[:3]},
                ))
        # restart count spike
        try:
            data = json.loads(ev.content)
            cs = data.get("container_statuses") if isinstance(data, dict) else None
            if cs:
                for c in cs:
                    rc = c.get("restart_count") or 0
                    if rc >= 3:
                        signals.append(Signal(
                            id=f"sig-restarts-{ev.ref}-{c['name']}", kind="restart_spike",
                            score=min(0.95, 0.5 + rc * 0.05),
                            summary=f"Container {c['name']} restart_count={rc}",
                            evidence_refs=[ev.ref], details={"container": c["name"], "restarts": rc},
                        ))
        except Exception:
            pass
    return signals
