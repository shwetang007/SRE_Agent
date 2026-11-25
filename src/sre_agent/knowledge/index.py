"""Index + retrieve: FTS5 keyword search over evidence + fetched docs."n
Embeddings optional (sentence-transformers); numpy cosine fallback ranking."""
from __future__ import annotations

import hashlib
import math
import re

from sre_agent.infra import RunStore


class KnowledgeIndex:
    def __init__(self, store: RunStore):
        self.store = store
        self._embedder = None

    def _embed(self, texts: list[str]) -> list[list[float]] | None:
        try:
            if self._embedder is None:
                from sentence_transformers import SentenceTransformer  # type: ignore
                self._embedder = SentenceTransformer("BAAI/bge-small-en-v1.5")
            return self._embedder.encode(texts, normalize_embeddings=True).tolist()
        except Exception:
            return None

    @staticmethod
    def _tokens(text: str) -> set[str]:
        return set(re.findall(r"[a-zA-Z0-9_]{3,}", text.lower()))

    def retrieve(self, query: str, top_k: int = 10) -> list[dict]:
        """Hybrid: FTS5 hits + token-overlap rerank on stored evidence/docs."""
        results: dict[str, float] = {}
        for row in self.store.fts_search(query.replace(":", " "), limit=30):
            results[row["doc"]] = results.get(row["doc"], 0) + 2.0
        qtok = self._tokens(query)
        # also scan recent evidence contents
        for ev in self.store.get_evidence_all():
            hay = f"{ev.get('source','')} {ev.get('query','')} {ev.get('content','')[:4000]}"
            score = len(qtok & self._tokens(hay)) / max(len(qtok), 1)
            if score > 0.05:
                results[hay[:500]] = score
        ranked = sorted(results.items(), key=lambda x: -x[1])[:top_k]
        return [{"text": t, "score": s} for t, s in ranked]
