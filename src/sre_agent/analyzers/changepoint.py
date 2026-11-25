"""Changepoint-lite: correlate signals with deploy/config/scale events."""
from __future__ import annotations

import json
import re

from sre_agent.models import Evidence, Signal


def analyze_changes(evidence: list[Evidence]) -> list[Signal]:
    signals: list[Signal] = []
    deploys: list[str] = []
    for ev in evidence:
        if ev.source in ("github", "k8s") and ev.kind == "event":
            txt = ev.content
            if re.search(r'"kind":\s*"(commits|releases)"|deployment|rollout|revision', txt, re.I):
                # crude: count recent-change markers
                n = len(re.findall(r'"sha"|"tag_name"|"message"|change-cause', txt))
                if n:
                    deploys.append(f"{ev.ref}({n} markers)")
                    signals.append(Signal(
                        id=f"sig-change-{ev.ref}", kind="recent_change",
                        score=0.55,
                        summary=f"Recent change activity detected in {ev.source} ({n} markers)",
                        evidence_refs=[ev.ref],
                        details={"source": ev.source, "markers": n},
                    ))
    return signals
