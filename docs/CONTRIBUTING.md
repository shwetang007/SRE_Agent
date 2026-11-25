# CONTRIBUTING.md

## Setup
```bash
uv sync --extra dev
uv run pytest -q && uv run ruff check src tests && uv run mypy src/sre_agent
```

## Adding a collector
1. Create `src/sre_agent/collectors/<name>.py` implementing the `Collector` protocol:
   ```python
   class MyCollector:
       name = "my"
       async def collect(self, incident, client, seq) -> CollectResult: ...
   ```
2. Return `Evidence.make(source, kind, query, content, time_range, meta)` items — always include the exact query and time range.
3. Register in `pipeline.build_investigator`.
4. Add a fixture in `evals/fixtures/` + a test in `tests/`.

Rules: read-only verbs only, timeouts, size caps, jittered retries, never log secrets.

## Adding a knowledge source
1. Add domain→tier mapping in `knowledge/search.py::TIER_BY_DOMAIN`.
2. If it's a search engine, add a rung to `SearchLadder` before metered APIs.
3. Document endpoint/auth/limits/date in `docs/SOURCES.md`.

## Adding an analyzer
Deterministic only (no LLM). Emit `Signal` objects with score 0–1 and `evidence_refs` pointing at real `Evidence.ref`s. Add fixture-based tests.

## PR checklist
- tests + lint + mypy pass
- no new paid dependency without DECISIONS.md entry
- docs updated (README/SOURCES/DECISIONS as relevant)
