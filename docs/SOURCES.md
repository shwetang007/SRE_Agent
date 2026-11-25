# SOURCES.md — verified external API/service table

Verified against official docs on **2026-11-25**. Re-verify before pinning; log changes in DECISIONS.md.

## LLM providers (OpenAI-compatible unless noted)

| Provider | Base URL | Auth | Free tier (verified) | Notes |
|---|---|---|---|---|
| Ollama (local) | `http://localhost:11434/v1` | none | unlimited | OpenAI-compatible `/chat/completions` + native `/api/chat`. Default provider. |
| Google AI Studio (Gemini) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `Authorization: Bearer $GEMINI_API_KEY` (AI Studio key) | Free tier per model, e.g. Flash ~10 RPM / 250 RPD (varies by model); key via AI Studio | OpenAI-compat endpoint exists; native API uses `x-goog-api-key`. Content may be used to improve products on free tier. |
| Groq | `https://api.groq.com/openai/v1` | `Authorization: Bearer $GROQ_API_KEY` | gpt-oss-120b/20b, qwen3.8-27b: ~30 RPM, 1,000 RPD, 8K TPM, 200K TPD (org-level) | Fastest free inference. 429 + `retry-after` on limit. |
| OpenRouter | `https://openrouter.ai/api/v1` | `Authorization: Bearer $OPENROUTER_API_KEY` | `:free` model variants; ~20 RPM, daily cap varies by credit balance | Aggregator; model ids like `meta-llama/llama-3.3-70b-instruct:free`. |
| Mistral La Plateforme | `https://api.mistral.ai/v1` | `Authorization: Bearer $MISTRAL_API_KEY` | Free tier exists ("Experiment" plan); limits per docs | Verify current plan limits before relying on it. |
| GitHub Models | `https://models.github.ai/inference` | `Authorization: Bearer $GITHUB_TOKEN` (PAT) | Free for GitHub users; rate-limited per model | OpenAI-compatible chat endpoint. |
| HF Inference Providers | `https://router.huggingface.co/v1` | `Authorization: Bearer $HF_TOKEN` | Small free monthly credit; then paid | Last resort only. |
| Cerebras | `https://api.cerebras.ai/v1` | Bearer | $5 trial credit requires payment method → NOT truly free | Marked optional/metered in provider chain. |

## Search / knowledge

| Service | Endpoint | Auth | Limits | Notes |
|---|---|---|---|---|
| SearXNG (self-hosted) | `GET /search?q=...&format=json` | none (self) | self-imposed | Enable `json` in `search.formats` in settings.yml or 403. Primary search rung. |
| ddgs (PyPI) | library call `DDGS().text(...)` | none | unofficial, throttled on bursts | Aggregates DDG/Google/Bing/etc. Best-effort; metered rung. |
| Stack Exchange API | `https://api.stackexchange.com/2.3/search/advanced` | none (key optional, raises quota) | 300 req/day no key | T3 source; CC BY-SA attribution required. |
| HN Algolia | `https://hn.algolia.com/api/v1/search?query=...` | none | generous | T3 source. |
| OSV.dev | `https://api.osv.dev/v1/query` | none | generous | T2 vuln DB. POST JSON `{package, version}` or `{commit}`. |
| NVD | `https://services.nvd.nist.gov/rest/json/cves/2.0` | none (apiKey optional, higher rate) | ~5 req/30s no key | T2; use `keywordSearch`. |
| CISA KEV | `https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json` | none | static JSON feed | T2; refresh daily. |

## Status / vendor feeds

| Feed | Endpoint | Notes |
|---|---|---|
| Atlassian Statuspage | `https://{subdomain}.statuspage.io/api/v2/summary.json` | Generic Statuspage API; also `incidents.json`. |
| AWS Health / GCP status | RSS/JSON status pages | Best-effort scrapers; mark T2. |

## Fetching / parsing

| Lib | Use | Notes |
|---|---|---|
| httpx | async HTTP | Pin stable; used everywhere. |
| trafilatura | HTML→text extraction | Pin version; offline-capable. |
| sentence-transformers | local embeddings | Optional; downloads model at first use (BGE/E5-small pinned). numpy fallback for ranking if absent. |

## Not verified / pending

- Tavily, Serper, Brave Search APIs — metered optional rungs; verify keys/terms at integration time.
- Kubernetes client — use official `kubernetes` Python client w/ in-cluster or kubeconfig; RBAC read-only.
- Prometheus HTTP API — `/api/v1/query`, `/api/v1/query_range` (standard, stable).
- Loki — `/loki/api/v1/query_range` (LogQL), self-hosted in demo profile.
