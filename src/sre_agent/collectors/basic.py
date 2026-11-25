"""Stdin and file collectors — the always-available baseline."""
from __future__ import annotations

from pathlib import Path

import httpx

from sre_agent.collectors.base import CollectResult, cap_text, next_ref
from sre_agent.models import Evidence, Incident


class StdinCollector:
    name = "stdin"

    async def collect(self, incident: Incident, client: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        text = incident.raw_text or ""
        if text.strip():
            res.evidence.append(Evidence.make(
                "stdin", "log", "raw input", cap_text(text),
                time_range=incident.time_window, meta={"_seq": seq[0]},
            ))
            seq[0] += 1
        return res


class FileCollector:
    name = "file"

    def __init__(self, paths: list[str]):
        self.paths = paths

    async def collect(self, incident: Incident, client: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        for p in self.paths:
            try:
                text = Path(p).read_text(encoding="utf-8", errors="replace")
            except OSError as e:
                res.errors.append(f"{p}: {e}")
                continue
            res.evidence.append(Evidence.make(
                "file", "log", p, cap_text(text),
                time_range=incident.time_window, meta={"_seq": seq[0], "path": p},
            ))
            seq[0] += 1
        return res
