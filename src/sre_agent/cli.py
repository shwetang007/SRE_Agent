"""Typer CLI: investigate, watch, serve, replay, verify-citations, quota, doctor."""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import typer

app = typer.Typer(help="sre-agent: read-only incident investigation with verified citations")


def _load_input(source: str, target: str) -> tuple[str, str | dict]:
    if target == "-":
        return source, sys.stdin.read()
    p = Path(target)
    if p.exists():
        return source, p.read_text(encoding="utf-8", errors="replace")
    return source, target  # treat as literal text


@app.command()
def investigate(
    alert: str = typer.Option(None, "--alert", help="Alertmanager JSON file or '-' for stdin"),
    logs: str = typer.Option(None, "--logs", help="Log file or '-' for stdin"),
    pod: str = typer.Option(None, "--pod", help="Pod description text file or string"),
    text: str = typer.Option(None, "--text", help="Free-text incident description"),
    source: str = typer.Option("text", "--source", help="alert|logs|pod|text (auto if flag given)"),
    out: str = typer.Option("reports", "--out", help="Output dir"),
    prometheus: str = typer.Option(None, "--prometheus", help="Prometheus base URL"),
    loki: str = typer.Option(None, "--loki", help="Loki base URL"),
    github_repo: str = typer.Option(None, "--github-repo", help="owner/name for change correlation"),
    json_out: bool = typer.Option(False, "--json", help="Print JSON report to stdout"),
):
    """Run a full investigation and write JSON+Markdown+HTML report."""
    from sre_agent.intake import from_input
    from sre_agent.pipeline import build_investigator
    from sre_agent.reporter import save, to_markdown

    if alert:
        src, payload = _load_input("alert", alert)
    elif logs:
        src, payload = _load_input("logs", logs)
    elif pod:
        src, payload = _load_input("pod", pod)
    elif text:
        src, payload = "text", text
    else:
        typer.echo("Provide --alert/--logs/--pod/--text or pipe to stdin", err=True)
        raise typer.Exit(2)

    incident = from_input(src, payload)
    inv = build_investigator(prometheus_url=prometheus, loki_url=loki,
                             github_repo=github_repo)
    report = asyncio.run(inv.run(incident))
    paths = save(report, out)
    if json_out:
        typer.echo(json.dumps(report.model_dump(mode="json"), indent=2, default=str))
    else:
        typer.echo(to_markdown(report))
    typer.echo(f"\nWrote: {paths['md']}\n       {paths['html']}\n       {paths['json']}", err=True)


@app.command()
def doctor():
    """Check providers, search backends, DB, and quota status."""
    from sre_agent.config import get_settings, load_providers, provider_api_key
    from sre_agent.infra import QuotaManager, RunStore
    from sre_agent.llm.router import LLMRouter

    settings = get_settings()
    print("== sre-agent doctor ==")
    print(f"data_dir: {settings.data_dir}")
    # providers
    cfg = load_providers(settings)
    print("\nLLM providers:")
    for p in cfg.providers:
        key = provider_api_key(p)
        status = "OK" if (not p.key_env or key) else "NO KEY"
        enabled = "enabled" if p.enabled else "disabled"
        print(f"  [{status:7}] {p.name:12} model={p.model:45} {enabled} "
              f"rpm={p.rpm} rpd={p.rpd} tpm={p.tpm}")
    # quick reachability (non-blocking)
    async def _ping():
        router = LLMRouter(cfg.providers)
        try:
            content, meta = await router.chat(
                [{"role": "user", "content": "Reply with exactly: OK"}], max_tokens=8)
            print(f"\nLLM smoke test: provider={meta['provider']} model={meta['model']} -> {content[:40]!r}")
        except Exception as e:
            print(f"\nLLM smoke test: FAILED ({e}) — deterministic mode still works")
    asyncio.run(_ping())
    # search backends
    print("\nSearch backends:")
    print(f"  SearXNG: {settings.searxng_url} (self-hosted; start with docker compose --profile core)")
    print(f"  ddgs:    python lib fallback (no key)")
    print(f"  tavily:  {'key set' if settings.tavily_api_key else 'no key (optional)'}")
    print(f"  serper:  {'key set' if settings.serper_api_key else 'no key (optional)'}")
    # db
    try:
        store = RunStore(settings.data_dir / "runs.db")
        store.cache_set("doctor", "ok", ttl_s=60)
        print(f"\nDB: OK ({settings.data_dir / 'runs.db'})")
    except Exception as e:
        print(f"\nDB: FAIL {e}")
    print(f"\nQuota: {QuotaManager().snapshot() or '{}'}")


@app.command()
def verify_citations(report_path: str):
    """Re-audit citations in a saved report JSON."""
    from sre_agent.infra import RunStore
    from sre_agent.knowledge.fetch import Fetcher
    from sre_agent.models import Claim, ClaimType, Report
    from sre_agent.verifier import Verifier

    rep = Report.model_validate(json.loads(Path(report_path).read_text(encoding="utf-8")))
    store = RunStore(Path("data") / "runs.db")
    fetcher = Fetcher(store)
    verifier = Verifier(fetcher)
    allowed = set()
    for ev in rep.evidence:
        if ev.meta.get("url"):
            allowed.add(ev.meta["url"])
    out = asyncio.run(verifier.verify_all(rep.claims, allowed))
    for c in out:
        mark = {"VERIFIED": "PASS", "PARTIAL": "WARN", "UNVERIFIED": "FAIL", "REJECTED": "FAIL"}[c.verification]
        url = c.external.url if c.external else "(internal)"
        typer.echo(f"{mark:4} {c.verification:10} {url}  {c.verification_notes}")


@app.command()
def replay(run_id: str):
    """Show stored events for a past run."""
    from sre_agent.infra import RunStore
    store = RunStore(Path("data") / "runs.db")
    run = store.get_run(run_id)
    if not run:
        typer.echo(f"run {run_id} not found", err=True)
        raise typer.Exit(1)
    for e in run["events"]:
        typer.echo(f"{e.get('t',0):.0f} {e.get('state','')} {e.get('detail','')}")
    if run["report"]:
        from sre_agent.reporter import to_markdown
        typer.echo("\n" + to_markdown(__import__("sre_agent.models", fromlist=["Report"]).Report.model_validate(run["report"])))


@app.command()
def quota():
    """Show LLM/web quota usage (in-memory; resets on restart)."""
    from sre_agent.infra import QuotaManager
    typer.echo(json.dumps(QuotaManager().snapshot(), indent=2))


@app.command()
def watch(port: int = typer.Option(8090, "--port")):
    """Run Alertmanager webhook receiver (POST /alert)."""
    import uvicorn
    from sre_agent.api import create_app
    uvicorn.run(create_app(), host="0.0.0.0", port=port)


@app.command()
def serve(port: int = typer.Option(8080, "--port")):
    """Run the FastAPI investigation API + minimal web UI."""
    import uvicorn
    from sre_agent.api import create_app
    uvicorn.run(create_app(), host="0.0.0.0", port=port)


def main():
    app()


if __name__ == "__main__":
    main()
