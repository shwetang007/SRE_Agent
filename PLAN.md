# PLAN.md — sre-agent build plan

Goal: an open-source, install-in-15-minutes incident-investigation agent. Read-only diagnostics, hypothesis-tested root-cause report, programmatically verified citations, free-tier LLMs only.

## Phases (per spec)

- **P0 Foundations**: repo scaffold, uv project, config loading, `doctor` CLI, provider router with fake-provider unit tests, LLM client (OpenAI-compatible) with token bucket + failover + circuit breaker + budgets.
- **P1 Evidence plane**: Pydantic models (Incident, Evidence, Hypothesis, Claim, Report), redaction, collectors (stdin/files, Prometheus HTTP, Loki, k8s read-only, Docker socket optional, GitHub, status feeds), analyzers (Drain-lite clustering, RED metrics, k8s failure rules, changepoint-lite).
- **P2 Knowledge plane**: query builder, search ladder (SearXNG → ddgs → optional metered), trafilatura fetcher w/ SSRF guard + robots + cache, SQLite FTS5 index + local embeddings (optional numpy fallback), retrieval.
- **P3 Verification**: citation pipeline (provenance → liveness → quote match → NLI/LLM entailment → applicability → corroboration), `verify-citations` command, adversarial tests.
- **P4 Reasoner & reporter**: explicit state machine INTAKE→…→REPORT, hypothesis loop w/ refutation pass, confidence rubric, JSON + Markdown/HTML report.
- **P5 Interfaces**: Typer CLI (investigate/watch/serve/replay/verify-citations/quota/doctor), FastAPI + SSE, Jinja+HTMX UI, MCP server, OTel tracing, quota manager, run store.
- **P6 Evals/hardening/docs/Docker**: 15-20 eval scenarios, adversarial fixtures, docs set, docker-compose profiles, K8s RBAC manifests.

## Key decisions (log detail in docs/DECISIONS.md)

1. **Explicit state machine, no agent framework** — every step inspectable/replayable; framework coupling would hide control flow and make evals fragile.
2. **Citation-by-ID only** — LLM emits evidence_ids; renderer resolves URLs from store. Hallucinated URLs impossible by construction.
3. **LLM provider chain** — ordered YAML config; Ollama first (unlimited), then free-tier OpenAI-compatible providers; per-provider token buckets; automatic 429 failover.
4. **SQLite WAL + FTS5** for run store/cache/index; sqlite-vec optional, numpy fallback for embeddings ranking.
5. **Free-first knowledge** — SearXNG self-hosted + ddgs; metered search APIs optional & budget-tracked.

## Definition of done

`docker compose --profile demo up` → one command → full report w/ verified citations; `make eval` meets thresholds w/ 0 hallucinated URLs; `doctor` clear; works on Ollama+SearXNG alone; fresh clone < 15 min.
