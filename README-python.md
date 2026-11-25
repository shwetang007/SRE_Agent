# 🛠 sre-agent

**Open-source incident-investigation agent.** Give it an alert payload, logs, a failing pod, or free text — get back a root-cause report where diagnostics were collected read-only, hypotheses were tested against evidence, and **every external citation was programmatically verified**.

Built for SREs who want senior-level troubleshooting automation on **free-tier AI only** — no paid service required.

[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Free-tier AI](https://img.shields.io/badge/AI-free--tier%20only-brightgreen)](#llm-providers)

---

## ⚡ 5-minute quickstart

```bash
git clone <this-repo> && cd sre-agent
uv sync --extra dev
cp .env.example .env          # all keys optional — Ollama needs none
uv run sre-agent doctor       # verifies providers, search, DB

# investigate anything:
uv run sre-agent investigate --logs app.log
uv run sre-agent investigate --pod evals/fixtures/pod_oomkilled.txt
uv run sre-agent investigate --alert alert.json --prometheus http://localhost:9090
```

Reports land in `reports/<run_id>.{json,md,html}`.

**Web UI:** `uv run sre-agent serve` → http://localhost:8080
**Full demo stack:** `docker compose --profile demo up -d` (agent + SearXNG + Prometheus + Loki + sample app)

---

## 🧠 How it works

```mermaid
graph LR
    A[Incident signal] --> B[Intake]
    B --> C[Redact secrets/PII]
    C --> D[Read-only collectors<br/>Prometheus·Loki·K8s·GitHub·status feeds]
    D --> E[Deterministic analyzers<br/>k8s rules·log clustering·RED metrics]
    E --> F[Hypothesis loop<br/>LLM proposes, evidence disposes]
    F --> G[Knowledge search<br/>SearXNG→ddgs→metered]
    G --> H[Citation verifier<br/>provenance→liveness→quote→entailment]
    H --> I[Report: root cause +<br/>verified citations + safe actions]
```

**Hard guarantees:**
- 🛡️ **Read-only** — v1 never executes remediation; it *suggests* commands with risk level, blast radius, and rollback.
- 🔗 **Zero hallucinated URLs** — the LLM emits `evidence_ids` only; the renderer resolves URLs from this run's evidence store. `sre-agent verify-citations report.json` re-audits any saved report.
- 🆓 **Free to run** — Ollama local + SearXNG self-hosted + ddgs need no keys at all. Groq/Gemini/OpenRouter free tiers are optional accelerators.
- 💉 **Injection-proof** — logs/web pages are delimited *data*, never instructions; tool calls are schema-validated.

## 📂 Layout

```
src/sre_agent/
├── intake.py        # alert/logs/pod/text → Incident
├── redact.py        # secrets/PII scrub before any egress
├── collectors/      # read-only evidence plugins (prometheus, loki, k8s, github, status…)
├── analyzers/       # deterministic signals (k8s rules, Drain-lite, RED metrics)
├── reasoner/        # explicit state machine + hypothesis loop
├── knowledge/       # query builder, search ladder, safe fetcher, FTS5 index
├── verifier.py      # citation pipeline
├── reporter.py      # JSON + Markdown + HTML
├── llm/router.py    # provider chain, token buckets, failover, circuit breaker
├── infra.py         # SQLite run store (WAL+FTS5), quota, tracing
├── api.py           # FastAPI + SSE + Alertmanager webhook
├── cli.py           # investigate/watch/serve/replay/verify-citations/quota/doctor
└── mcp.py           # MCP server (investigate_incident, search_docs_verified)
tests/  evals/  docs/  deploy/  docker-compose.yml
```

## 🤖 LLM providers (all optional, ordered chain in `config.py`)

| Provider | Cost | Notes |
|---|---|---|
| **Ollama** (local) | free, unlimited | default; `ollama pull llama3.1:8b` |
| **Groq** | free tier ~30 RPM/1000 RPD | fastest; `GROQ_API_KEY` |
| **Gemini** (AI Studio) | free tier per-model | `GEMINI_API_KEY` |
| **OpenRouter** | `:free` models | `OPENROUTER_API_KEY` |
| Mistral / GitHub Models / HF | free tiers | optional |
| Cerebras | ⚠️ trial needs card | excluded from default chain |

Per-provider token buckets, 429/Retry-After handling, circuit breaker, automatic failover, per-investigation budgets. **No LLM reachable?** You still get deterministic findings + ranked verified links.

## 📄 Docs

[ARCHITECTURE.md](docs/ARCHITECTURE.md) · [RUNBOOK.md](docs/RUNBOOK.md) · [SECURITY.md](docs/SECURITY.md) · [SOURCES.md](docs/SOURCES.md) (verified APIs) · [EVALS.md](docs/EVALS.md) · [DECISIONS.md](docs/DECISIONS.md) · [CONTRIBUTING.md](docs/CONTRIBUTING.md)

## 🧪 Tests & evals

```bash
make test lint typecheck doctor eval
```
Adversarial coverage: prompt injection in logs, fake/dead/paywalled URLs, quote-not-on-page, wrong-version docs — all must come back REJECTED/UNVERIFIED.

## License

MIT — see [LICENSE](LICENSE).
