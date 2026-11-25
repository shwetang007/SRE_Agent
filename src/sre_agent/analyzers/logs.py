"""Log template clustering (Drain-lite) + first-error + error-burst signals."""
from __future__ import annotations

import re
from collections import Counter

from sre_agent.models import Evidence, Signal

# crude Drain: replace digits/hex/uuids/paths with placeholders
def template(line: str) -> str:
    line = re.sub(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b", "<UUID>", line)
    line = re.sub(r"\b0x[0-9a-fA-F]+\b", "<HEX>", line)
    line = re.sub(r"\b\d+\.\d+\.\d+\.\d+\b", "<IP>", line)
    line = re.sub(r"/[\w./-]+", "<PATH>", line)
    line = re.sub(r"\d+", "<N>", line)
    return line.strip()[:200]


ERROR_RE = re.compile(r"(?i)\b(ERROR|FATAL|Exception|panic|traceback|oomkilled|crashloopbackoff|failed)\b")
WARN_RE = re.compile(r"(?i)\b(WARN|WARNING)\b")
TS_RE = re.compile(r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2})")


def analyze_logs(evidence: list[Evidence]) -> tuple[list[Signal], dict]:
    signals: list[Signal] = []
    templates: Counter = Counter()
    err_lines: list[tuple[str, str]] = []  # (ts, line)
    first_err: str | None = None
    total = 0
    err_count = 0

    for ev in evidence:
        if ev.kind != "log":
            continue
        for line in ev.content.splitlines():
            total += 1
            if ERROR_RE.search(line):
                err_count += 1
                err_lines.append((line, ev.ref))
                t = template(line)
                templates[t] += 1
                m = TS_RE.match(line)
                ts = m.group(1) if m else None
                if first_err is None or (ts and ts < (first_err or "")):
                    first_err = ts or line[:80]
            elif WARN_RE.search(line):
                templates[template(line)] += 1

    # top error templates as signals
    for tmpl, cnt in templates.most_common(8):
        if cnt < 2:
            continue
        score = min(0.9, 0.3 + cnt / max(total, 1) * 10)
        signals.append(Signal(
            id=f"sig-tmpl-{abs(hash(tmpl)) % 99999}", kind="error_template",
            score=score, summary=f"Recurring pattern x{cnt}: {tmpl[:120]}",
            evidence_refs=sorted({r for _, r in err_lines})[:5],
            details={"template": tmpl, "count": cnt},
        ))

    if err_count:
        burst = min(0.95, err_count / max(total, 1) * 20)
        signals.append(Signal(
            id="sig-error-burst", kind="error_burst", score=burst,
            summary=f"{err_count} error lines in {total} total log lines",
            evidence_refs=[ev.ref for ev in evidence if ev.kind == "log"][:5],
            details={"errors": err_count, "total": total, "first_error": first_err},
        ))

    return signals, {"first_error": first_err, "templates": dict(templates.most_common(20))}
