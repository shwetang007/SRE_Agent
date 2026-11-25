# RUNBOOK.md — operate sre-agent

## Install (<15 min)
```bash
git clone <repo> && cd sre-agent
uv sync --extra dev          # creates .venv, installs pinned deps
cp .env.example .env         # fill any free-tier keys you have (all optional)
uv run sre-agent doctor      # verifies providers/search/db
```

## First investigation
```bash
# with demo stack (SearXNG + Prometheus + Loki + sample app)
docker compose --profile demo up -d
ollama pull llama3.1:8b      # if using local LLM (optional but recommended)

uv run sre-agent investigate \
  --pod evals/fixtures/pod_oomkilled.txt \
  --prometheus http://localhost:9090 \
  --loki http://localhost:3100 \
  --github-repo owner/repo
```
Outputs `reports/<run_id>.{json,md,html}`.

## Web UI / API
```bash
uv run sre-agent serve --port 8080
# UI: http://localhost:8080  API: POST /v1/investigations {"source":"logs","payload":"..."}
```

## Alertmanager webhook
```bash
uv run sre-agent watch --port 8090
# point Alertmanager webhook at http://host:8090/alert
```

## Re-audit a report
```bash
uv run sre-agent verify-citations reports/<run_id>.json
uv run sre-agent replay <run_id>
uv run sre-agent quota
```

## Troubleshooting
- `doctor` shows NO KEY → set env var or rely on Ollama (no key needed)
- SearXNG 403 → ensure `json` in `search.formats` in `deploy/searxng/settings.yml`
- All LLM providers fail → pipeline still emits deterministic findings + ranked links
- `kubernetes` extra missing → `uv sync --extra k8s` for cluster collectors
