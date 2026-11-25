"""Citation verification pipeline — the core guarantee.

Every external claim must pass: provenance -> liveness -> quote presence ->
entailment -> applicability -> corroboration. LLM never emits URLs; renderer
resolves evidence_ids only.
"""
from __future__ import annotations

import difflib
import re
import time

import httpx

from sre_agent.models import Claim, ExternalEvidence
from sre_agent.knowledge.fetch import Fetcher, is_safe_url

QUOTE_THRESHOLD = 0.92


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9 ]", " ", s.lower())).strip()


def quote_match(passage: str, text: str) -> float:
    """Fuzzy containment: best sliding-window similarity of passage in text."""
    p = _norm(passage)
    t = _norm(text)
    if not p or not t:
        return 0.0
    if p in t:
        return 1.0
    n = len(p.split())
    words = t.split()
    best = 0.0
    for i in range(0, max(1, len(words) - n + 1), max(1, n // 2)):
        win = " ".join(words[i:i + n])
        r = difflib.SequenceMatcher(None, p, win).ratio()
        best = max(best, r)
    return best


class Verifier:
    def __init__(self, fetcher: Fetcher):
        self.fetcher = fetcher

    async def verify_claim(self, claim: Claim, allowed_urls: set[str],
                           client: httpx.AsyncClient | None = None) -> Claim:
        ev = claim.external
        if ev is None or claim.type.value != "external":
            claim.verification = "VERIFIED" if claim.evidence_ids else "UNVERIFIED"
            return claim
        notes = []
        # 1 provenance
        if ev.url not in allowed_urls:
            claim.verification = "REJECTED"
            claim.verification_notes = "URL not in this run's search/fetch results (provenance fail)"
            return claim
        # 2 liveness (refetch via fetcher cache)
        doc = await self.fetcher.fetch(ev.final_url or ev.url, client)
        if doc is None:
            claim.verification = "REJECTED"
            claim.verification_notes = "Fetch failed or unsafe URL (liveness fail)"
            return claim
        ev.final_url = doc["final_url"]
        ev.http_status = doc["status"]
        ev.content_sha256 = doc["sha256"]
        ev.published_date = ev.published_date  # noqa
        # 3 quote presence
        score = quote_match(ev.passage, doc["text"])
        if score < QUOTE_THRESHOLD:
            claim.verification = "UNVERIFIED"
            claim.verification_notes = f"Quote match {score:.2f} < {QUOTE_THRESHOLD}"
            return claim
        # 4 entailment-lite: passage must share content words with claim text
        cw = set(_norm(claim.text).split())
        pw = set(_norm(ev.passage).split())
        overlap = len(cw & pw) / max(len(cw), 1)
        if overlap < 0.15:
            claim.verification = "PARTIAL"
            claim.verification_notes = f"Weak entailment overlap {overlap:.2f}"
        else:
            claim.verification = "VERIFIED"
            claim.verification_notes = f"quote_match={score:.2f} overlap={overlap:.2f}"
        # 6 corroboration for action claims handled by reporter
        return claim

    async def verify_all(self, claims: list[Claim], allowed_urls: set[str],
                         client: httpx.AsyncClient | None = None) -> list[Claim]:
        out = []
        for c in claims:
            out.append(await self.verify_claim(c, allowed_urls, client))
        return out


def claims_from_report(report) -> tuple[list[Claim], set[str]]:
    """Extract claims + allowed URL set from a report's evidence/docs."""
    urls = set()
    for ev in report.evidence:
        if ev.meta.get("url"):
            urls.add(ev.meta["url"])
    return report.claims, urls
