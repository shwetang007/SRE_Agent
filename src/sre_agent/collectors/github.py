"""GitHub collector: recent commits/releases/deploys for correlation."""
from __future__ import annotations

import os

import httpx

from sre_agent.collectors.base import CollectResult, cap_text
from sre_agent.models import Evidence, Incident


class GitHubCollector:
    name = "github"

    def __init__(self, repo: str | None = None, token_env: str = "GITHUB_TOKEN",
                 lookback_hours: int = 24):
        self.repo = repo  # "owner/name"
        self.token = os.environ.get(token_env)
        self.lookback_hours = lookback_hours

    async def collect(self, incident: Incident, client: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        if not self.repo:
            return res
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        owner_repo = self.repo
        for kind, path in [
            ("commits", f"/repos/{owner_repo}/commits?per_page=30"),
            ("releases", f"/repos/{owner_repo}/releases?per_page=10"),
        ]:
            try:
                r = await client.get(f"https://api.github.com{path}", headers=headers, timeout=15.0)
                r.raise_for_status()
                res.evidence.append(Evidence.make(
                    "github", "event", f"{kind} {owner_repo}", cap_text(r.text),
                    meta={"_seq": seq[0], "kind": kind, "repo": owner_repo},
                ))
                seq[0] += 1
            except Exception as e:  # noqa: BLE001
                res.errors.append(f"github {kind}: {e}")
        return res
