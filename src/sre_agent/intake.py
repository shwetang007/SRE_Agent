"""Intake: normalize alert JSON / logs / pod / free text into Incident."""
from __future__ import annotations

import json
import re
import time

from sre_agent.models import Incident, IncidentType, Severity


def _sev(s: str | None) -> Severity:
    return {"critical": Severity.CRITICAL, "warning": Severity.HIGH,
            "info": Severity.LOW, "high": Severity.HIGH, "medium": Severity.MEDIUM,
            "low": Severity.LOW}.get((s or "").lower(), Severity.MEDIUM)


def parse_alertmanager(payload: dict) -> Incident:
    labels = payload.get("commonLabels", {}) or payload.get("groupLabels", {})
    ann = payload.get("commonAnnotations", {})
    alerts = payload.get("alerts", [])
    title = ann.get("summary") or labels.get("alertname") or "alertmanager alert"
    inc = Incident(
        title=title[:300],
        service=labels.get("service") or labels.get("app") or labels.get("job"),
        namespace=labels.get("namespace"),
        pod=labels.get("pod"),
        host=labels.get("instance") or labels.get("host"),
        severity=_sev(labels.get("severity") or ann.get("severity")),
        incident_type=IncidentType.ALERT,
        alert=payload,
        versions={k: v for k, v in labels.items() if k in ("version", "app_version", "release")},
    )
    # time window: alert startsAt -60m .. endsAt/+15m
    starts = [a.get("startsAt") for a in alerts if a.get("startsAt")]
    ends = [a.get("endsAt") for a in alerts if a.get("endsAt")]
    if starts:
        try:
            t0 = min(time.mktime(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")) for s in starts) - 3600
            t1 = time.time() + 900
            if ends:
                t1 = max(t1, max(time.mktime(time.strptime(e[:19], "%Y-%m-%dT%H:%M:%S")) for e in ends) + 900)
            inc.time_window = (t0, t1)
        except Exception:
            pass
    inc.raw_text = json.dumps(payload)[:20000]
    return inc


def parse_pod_text(text: str) -> Incident:
    pod = None
    m = re.search(r"pod[s]?[/\s]+([a-z0-9][a-z0-9.-]+)", text, re.I)
    if m:
        pod = m.group(1)
    ns = None
    m = re.search(r"namespace[s]?[/\s]+([a-z0-9-]+)", text, re.I)
    if m:
        ns = m.group(1)
    return Incident(
        title=f"pod issue: {pod or 'unknown'}",
        pod=pod, namespace=ns, incident_type=IncidentType.POD,
        raw_text=text[:50000],
    )


def parse_logs(text: str) -> Incident:
    # guess service from common log fields
    svc = None
    for pat in (r'"service"\s*:\s*"([^"]+)"', r'"app"\s*:\s*"([^"]+)"',
                r'\b([a-z][a-z0-9-]+)-[0-9a-f]{6,}\b'):
        m = re.search(pat, text)
        if m:
            svc = m.group(1)
            break
    sev = Severity.HIGH if re.search(r"(?i)fatal|panic|outofmemory", text) else Severity.MEDIUM
    return Incident(
        title=f"log analysis: {svc or 'unknown service'}",
        service=svc, severity=sev, incident_type=IncidentType.LOGS,
        raw_text=text[:100000],
    )


def from_input(source: str, payload: str | dict) -> Incident:
    """source: alert|logs|pod|text"""
    if source == "alert":
        data = payload if isinstance(payload, dict) else json.loads(payload)
        return parse_alertmanager(data)
    if source == "pod":
        return parse_pod_text(payload if isinstance(payload, str) else json.dumps(payload))
    if source == "logs":
        return parse_logs(payload if isinstance(payload, str) else json.dumps(payload))
    return Incident(title="free-text incident", raw_text=str(payload)[:100000],
                    incident_type=IncidentType.TEXT)
