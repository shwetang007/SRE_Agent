"""RED/USE metric signals: latency spikes, error ratio, saturation, changepoints."""
from __future__ import annotations

import json

from sre_agent.models import Evidence, Signal


def _parse_prom(data: dict):
    """Extract (labels, value) pairs from Prometheus instant-query JSON."""
    out = []
    try:
        for r in data.get("data", {}).get("result", []):
            val = r.get("value", [None, None])[1]
            out.append((r.get("metric", {}), val))
    except Exception:
        pass
    return out


def analyze_metrics(evidence: list[Evidence]) -> list[Signal]:
    signals: list[Signal] = []
    for ev in evidence:
        if ev.source != "prometheus":
            continue
        label = ev.meta.get("label", "")
        try:
            data = json.loads(ev.content)
        except Exception:
            continue
        pairs = _parse_prom(data)
        if not pairs:
            continue
        vals = []
        for _, v in pairs:
            try:
                vals.append(float(v))
            except (TypeError, ValueError):
                pass
        if not vals:
            continue
        mx, avg = max(vals), sum(vals) / len(vals)
        if label == "p99_latency" and mx > 1.0:
            signals.append(Signal(
                id=f"sig-p99-{ev.ref}", kind="latency_spike",
                score=min(0.95, 0.4 + mx / 10),
                summary=f"p99 latency max={mx:.3f}s across {len(vals)} series",
                evidence_refs=[ev.ref], details={"max": mx, "avg": avg, "series": len(vals)},
            ))
        elif label == "restarts":
            hot = [(m, v) for m, v in pairs if v and float(v) > 0]
            if hot:
                signals.append(Signal(
                    id=f"sig-restarts-{ev.ref}", kind="restart_spike",
                    score=min(0.9, 0.5 + len(hot) * 0.1),
                    summary=f"{len(hot)} series with restarts>0 (max={max(float(v) for _, v in hot)})",
                    evidence_refs=[ev.ref], details={"hot": len(hot)},
                ))
        elif label == "mem_bytes":
            # flag any container >85% of a plausible limit is unknowable; use absolute heuristics
            big = [v for _, v in pairs if v and float(v) > 4e9]
            if big:
                signals.append(Signal(
                    id=f"sig-mem-{ev.ref}", kind="memory_high",
                    score=0.6,
                    summary=f"{len(big)} series with working set >4GiB (max={max(float(v) for v in big)/1e9:.1f}GiB)",
                    evidence_refs=[ev.ref], details={"count": len(big)},
                ))
        elif label == "cpu_rate":
            hot = [float(v) for _, v in pairs if v and float(v) > 0.5]
            if hot:
                signals.append(Signal(
                    id=f"sig-cpu-{ev.ref}", kind="cpu_high",
                    score=min(0.85, 0.4 + len(hot) * 0.05),
                    summary=f"{len(hot)} series with CPU rate >0.5 cores",
                    evidence_refs=[ev.ref], details={"count": len(hot)},
                ))
    return signals
