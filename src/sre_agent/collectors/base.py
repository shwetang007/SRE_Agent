"""Collector plugin interface. All collectors are read-only, timed, capped."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Protocol

import httpx

from sre_agent.models import Evidence, Incident


@dataclass
class CollectResult:
    evidence: list[Evidence] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Collector(Protocol):
    name: str

    async def collect(self, incident: Incident, client: httpx.AsyncClient,
                      seq: list[int]) -> CollectResult: ...


async def with_timeout(coro, timeout_s: float = 20.0):
    return await asyncio.wait_for(coro, timeout=timeout_s)


def cap_text(text: str, max_bytes: int = 512 * 1024) -> str:
    b = text.encode(errors="replace")
    return b[:max_bytes].decode(errors="replace")


def next_ref(seq: list[int], source: str, content: str) -> str:
    seq[0] += 1
    return f"ev-{seq[0]:03d}-{source}"
