"""Reporter: JSON + Markdown + HTML. Citations render from evidence store only."""
from __future__ import annotations

import html
import json

from sre_agent.models import Report


def _cite(ev_map: dict, ids: list[str]) -> str:
    parts = []
    for i in ids:
        ev = ev_map.get(i)
        if ev:
            parts.append(f"`{i}` ({ev.source}/{ev.kind})")
    return ", ".join(parts) if parts else "—"


def to_markdown(rep: Report) -> str:
    ev_map = {e.ref: e for e in rep.evidence}
    L = [f"# Incident Report — {rep.incident.title}", ""]
    L += ["## Summary", rep.summary or "_insufficient evidence_", "",
          "## Impact", rep.impact or "—", "", "## Timeline", ""]
    for t in rep.timeline[:30]:
        L.append(f"- {t}")
    L += ["", "## Root cause", ""]
    for i, h in enumerate(rep.root_causes + rep.alternates, 1):
        badge = {"confirmed": "🟢", "likely": "🟡", "possible": "⚪", "refuted": "🔴"}.get(h.status, "⚪")
        L.append(f"### {badge} {i}. {h.statement} (confidence {h.confidence:.2f}, {h.status})")
        L.append(f"- Mechanism: {h.mechanism or '—'}")
        L.append(f"- Evidence: {_cite(ev_map, h.supporting_evidence)}")
        if h.disconfirming_test:
            L.append(f"- Disconfirming test: {h.disconfirming_test}")
        L.append("")
    L += ["## Evidence", "", "| ref | source | kind | query | sha |", "|---|---|---|---|---|"]
    for e in rep.evidence:
        L.append(f"| `{e.ref}` | {e.source} | {e.kind} | {e.query[:60]} | {e.content_sha256} |")
    L += ["", "## Signals", ""]
    for s in sorted(rep.signals, key=lambda x: -x.score)[:15]:
        L.append(f"- **[{s.kind}]** score={s.score:.2f} — {s.summary} ({_cite(ev_map, s.evidence_refs)})")
    L += ["", "## Recommended actions", "",
          "| bucket | risk | command | rationale |", "|---|---|---|---|"]
    for a in rep.actions:
        cmd = a.command.replace("|", "\\|")[:120]
        L.append(f"| {a.bucket} | {a.risk} | `{cmd}` | {a.rationale[:80]} |")
    L += ["", "## Verified citations", ""]
    for c in rep.claims:
        if c.type.value == "external" and c.external:
            mark = {"VERIFIED": "🟢", "PARTIAL": "🟡", "UNVERIFIED": "🟠", "REJECTED": "🔴"}.get(c.verification, "🟠")
            L.append(f"- {mark} [{c.verification}] {c.external.title or c.external.url}")
            L.append(f"  - {c.external.url} (tier {c.external.tier})")
            if c.external.passage:
                L.append(f"  - \"{c.external.passage[:200]}\"")
    if rep.unverified_leads:
        L += ["", "## Unverified leads", ""]
        for u in rep.unverified_leads[:10]:
            L.append(f"- {u[:200]}")
    if rep.unknowns:
        L += ["", "## What I could not determine", ""]
        for u in rep.unknowns[:10]:
            L.append(f"- {u}")
    L += ["", "## Run metadata", "", "```json", json.dumps(rep.meta, indent=2)[:3000], "```"]
    return "\n".join(L)


def to_html(rep: Report) -> str:
    md = to_markdown(rep)
    # minimal md->html: escape + basic transforms
    body = html.escape(md)
    body = re_sub(body)
    return f"""<!doctype html><html><head><meta charset=utf-8><title>Report {rep.run_id}</title>
<style>body{{font-family:system-ui;max-width:960px;margin:2em auto;padding:0 1em;line-height:1.5}}
table{{border-collapse:collapse}}td,th{{border:1px solid #ccc;padding:4px 8px;font-size:13px}}
code{{background:#f4f4f4;padding:1px 4px}}pre{{background:#f4f4f4;padding:1em;overflow:auto}}</style>
</head><body>{body}</body></html>"""


def re_sub(s: str) -> str:
    import re
    s = re.sub(r"^# (.*)$", r"<h1>\1</h1>", s, flags=re.M)
    s = re.sub(r"^## (.*)$", r"<h2>\1</h2>", s, flags=re.M)
    s = re.sub(r"^### (.*)$", r"<h3>\1</h3>", s, flags=re.M)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"```(\w*)\n([\s\S]*?)```", r"<pre>\2</pre>", s)
    s = re.sub(r"\|([^\n]+)\|\n\|[-| ]+\|\n((?:\|[^\n]+\|\n)+)", _table, s)
    s = re.sub(r"^- (.*)$", r"<li>\1</li>", s, flags=re.M)
    s = re.sub(r"(<li>.*</li>\n?)+", lambda m: "<ul>" + m.group(0) + "</ul>", s)
    return s.replace("\n\n", "<br><br>").replace("\n", "<br>")


def _table(m: re.Match) -> str:
    import re as _re
    header = [c.strip() for c in m.group(1).split("|") if c.strip()]
    rows = [[c.strip() for c in r.split("|") if c.strip()] for r in m.group(2).strip().split("\n")]
    out = ["<table><tr>" + "".join(f"<th>{h}</th>" for h in header) + "</tr>"]
    for r in rows:
        out.append("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
    out.append("</table>")
    return "".join(out)


def save(rep: Report, out_dir: str) -> dict[str, str]:
    import os
    os.makedirs(out_dir, exist_ok=True)
    paths = {
        "json": os.path.join(out_dir, f"{rep.run_id}.json"),
        "md": os.path.join(out_dir, f"{rep.run_id}.md"),
        "html": os.path.join(out_dir, f"{rep.run_id}.html"),
    }
    with open(paths["json"], "w", encoding="utf-8") as f:
        json.dump(rep.model_dump(mode="json"), f, indent=2, default=str)
    with open(paths["md"], "w", encoding="utf-8") as f:
        f.write(to_markdown(rep))
    with open(paths["html"], "w", encoding="utf-8") as f:
        f.write(to_html(rep))
    return paths
