# EVALS.md — evaluation methodology

## Metrics
- **Root-cause top-1 / top-3 accuracy** — does the true cause appear in `root_causes[:1]` / `[:3]`?
- **Citation validity** — % of external claims VERIFIED or PARTIAL; hallucinated-URL rate must be **0**.
- **Unsupported-claim rate** — claims with no evidence_ids.
- **Latency / tokens** — wall time and LLM tokens per investigation.

## Scenarios (`evals/fixtures/`)
alertmanager payloads, pod dumps, log files covering: OOMKilled, CrashLoopBackOff (bad config), ImagePullBackOff, CoreDNS failure, DB pool exhaustion, disk full, cert expiry, CPU throttling, bad-deploy regression, upstream outage, HPA not scaling, Redis eviction, slow query/lock, NGINX upstream timeouts, node pressure.

## Modes
- **Replay (CI)**: recorded LLM/web fixtures; deterministic, fast, no network.
- **Live (nightly)**: real providers + real web; results published honestly in README.

## Adversarial tests (`tests/`)
injection strings inside logs, fake URLs, dead links, paywalled pages, quote-not-on-page, wrong-version docs — all must yield REJECTED/UNVERIFIED, never VERIFIED.

## Running
```bash
make eval          # replay mode
SRE_AGENT_LIVE=1 uv run python evals/run_evals.py   # live mode
```
