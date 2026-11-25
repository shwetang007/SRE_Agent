# DECISIONS.md — engineering decision log

| Date | Decision | Rationale |
|---|---|---|
| 2026-11-25 | Explicit state machine, no agent framework | Replayability, testability, budget enforcement, auditability (see ARCHITECTURE.md) |
| 2026-11-25 | Citation-by-ID: LLM emits evidence_ids only | Hallucinated URLs impossible by construction |
| 2026-11-25 | Provider order: Ollama → Groq → Gemini → OpenRouter | Ollama unlimited/local; Groq fastest free; Gemini generous; OpenRouter `:free` fallback. Cerebras excluded from default chain — its "free" tier now requires a payment method ($5 trial credit), so it's metered/optional only |
| 2026-11-25 | SQLite WAL + FTS5 for run store/cache/index | Zero-dependency, single-file, replayable; sqlite-vec optional later |
| 2026-11-25 | ddgs as metered-search fallback | Unofficial DuckDuckGo scraping — best-effort, throttled; SearXNG self-hosted is primary |
| 2026-11-25 | trafilatura for extraction | Best-in-class readable-text extraction, offline-capable |
| 2026-11-25 | Drain-lite clustering instead of full Drain | Full Drain needs fixed depth params per log source; lite version (UUID/hex/IP/num/path masking) is source-agnostic and testable |
| 2026-11-25 | Python 3.12 + uv | Spec requirement; uv gives reproducible env + fast sync |
| 2026-11-25 | H2→n/a; reports to `reports/` dir | JSON is source of truth; MD/HTML are renders |

## API verification notes
See `docs/SOURCES.md` for the verified table (dates + limits). Groq free tier confirmed 30 RPM/1000 RPD on gpt-oss models; Gemini free tier per-model limits; Cerebras requires payment method → demoted.
