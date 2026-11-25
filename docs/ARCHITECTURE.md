# ARCHITECTURE.md — sre-agent

## Why an explicit state machine (no agent framework)

We deliberately did **not** use LangChain/LlamaIndex/etc. Reasons:

1. **Replayability** — every step is a named state transition persisted to the run store. `sre-agent replay <id>` re-renders the exact trace. Framework "agent loops" hide control flow inside opaque middleware.
2. **Testability** — each state is a pure-ish function over `(Incident, Evidence[], Signals[])`; unit tests can drive any state without mocking an LLM.
3. **Budget control** — token/step/time budgets are enforced in the state machine itself, not hoped-for via framework callbacks.
4. **Auditability** — for a tool that touches production incidents, "the model decided to call X" must be inspectable. Our hypothesis loop emits structured `Hypothesis` objects with evidence refs *before* any synthesis.

Trade-off: we re-implement things frameworks give free (tool-call plumbing, retries). We accept that because the domain is narrow and the safety guarantees matter more.

## Pipeline

```
INTAKE ──> REDACT ──> BASELINE_COLLECT ──> ANALYZE ──> HYPOTHESIZE ──> TEST
   │                                                        │
   └──────────────> RESEARCH <── TEST (disconfirm) <─────────┘
                          │
                     VERIFY ──> SYNTHESIZE ──> SELF_CHECK ──> REPORT ──> DONE
```

- **intake** — normalize Alertmanager JSON, pod text, logs, free text → `Incident` (service/env/ns/pod/versions/time window; default alert time −60m/+15m).
- **redact** — regex scrub of tokens/JWTs/cloud keys/emails/high-entropy strings/hostnames *before* any LLM or web call. Reversible map is memory-only; raw secrets are never persisted.
- **collectors** — plugin `Collector` protocol, all read-only: stdin/files, Prometheus (`/api/v1/query`), Loki (`/loki/api/v1/query_range`), Kubernetes (pod status, previous logs, events, deployments, node conditions — get/list/watch RBAC only, no secrets), Docker, GitHub (commits/releases), Statuspage-style feeds. Each returns `Evidence` with exact query + time range + content SHA-256.
- **analyzers** — deterministic: Drain-lite log template clustering, error-burst/first-error, RED signals from Prometheus (p99, restarts, mem, cpu), k8s failure rules (OOMKilled, CrashLoopBackOff, ImagePullBackOff, Evicted, probes, Unschedulable, DNS, cert), changepoint-lite correlation with deploys.
- **reasoner** — hypothesis loop: deterministic hypotheses from top signals + optional LLM refinement (JSON-schema structured output, ≤2 repair retries). Confidence = rubric over evidence-type diversity, mechanism plausibility, contradictions — never "LLM vibes". Always attempts one refutation pass on the top hypothesis.
- **knowledge** — query builder (3–6 queries: exact error, product+version+symptom, troubleshooting, GitHub issues, StackExchange, OSV/NVD); search ladder SearXNG→ddgs→metered (budget-tracked); fetcher with SSRF guard, robots, 2 MB cap, ETag cache, trafilatura extraction; SQLite FTS5 index + optional local embeddings.
- **verifier** — citation pipeline: provenance (URL must come from *this run's* results) → liveness (2xx, not soft-404) → quote presence (fuzzy ≥0.92) → entailment (overlap + optional NLI/LLM judge) → applicability → corroboration. States VERIFIED/PARTIAL/UNVERIFIED/REJECTED.
- **reporter** — JSON + Markdown + HTML. LLM emits `evidence_ids`/`claim ids`, never URLs — the renderer resolves IDs to URLs from the evidence store, so hallucinated links are impossible by construction.
- **llm** — provider router: ordered YAML chain (Ollama default → Groq → Gemini → OpenRouter…), per-provider token buckets, 429/Retry-After handling, circuit breaker, failover, per-investigation budgets. Small model for extraction, stronger for synthesis.

## Security model (summary — see SECURITY.md)

Prompt-injection: untrusted content (logs, web pages) is delimited data, never instructions; tool calls validated against allowlist+schema+bounds. Egress: SSRF guard blocks private/metadata IPs and re-checks post-redirect. Secrets: redacted before egress; never logged. Read-only: v1 never executes remediation — it only *suggests* commands with risk/blast-radius/rollback.
