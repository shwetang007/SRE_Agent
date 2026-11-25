# SECURITY.md — threat model & controls

## Assets
Incident data (may contain customer data/secrets), LLM API keys, cluster credentials, report integrity (citations must be real).

## Threats & controls

| Threat | Control |
|---|---|
| Secrets in logs/alerts leak to LLM/web | `redact` runs before any egress; regex set covers cloud keys, JWTs, bearer tokens, conn strings, emails, high-entropy hex; `--allow-raw` required to bypass |
| Prompt injection via logs/web pages | Untrusted content is delimited as data; system prompt forbids instruction-following from data; tool calls validated against allowlist + JSON schema + bounds (time range, row limits); loop/repeat detection |
| SSRF via fetched URLs | `is_safe_url` blocks private/loopback/link-local/metadata IPs at request time AND re-checks final URL after redirects; scheme allowlist http/https; 2 MB cap; content-type allowlist |
| Hallucinated citations | LLM never emits URLs — only `evidence_ids`; renderer resolves URLs from this run's evidence store; `verify-citations` re-audits saved reports |
| Web content as instructions | Fetched pages are data; passages ≤40 words verbatim-checked (fuzzy ≥0.92) |
| Credential exposure | Keys via env only; never logged; `.env` gitignored; k8s RBAC is get/list/watch only, no secrets access |
| Destructive automation | v1 executes NO remediation; actions carry risk/blast-radius/rollback; HIGH-risk never suggested first |
| Webhook abuse | `/alert` endpoint should sit behind HMAC/token auth in production (TODO: add `SRE_AGENT_WEBHOOK_SECRET` check) |
| Dependency risk | pinned versions in pyproject.toml; prefer packages >14 days old |

## Reporting
Open a private security advisory via GitHub Security Advisories on the repo.
