"""FastAPI app: POST /v1/investigations, GET /v1/investigations/{id}, SSE stream, webhook."""
from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from sre_agent.intake import from_input
from sre_agent.pipeline import build_investigator


class InvestigateRequest(BaseModel):
    source: str = "text"  # alert|logs|pod|text
    payload: str | dict
    prometheus: str | None = None
    loki: str | None = None
    github_repo: str | None = None


def create_app() -> FastAPI:
    app = FastAPI(title="sre-agent", version="0.1.0")
    jobs: dict[str, dict] = {}

    @app.post("/v1/investigations")
    async def create_investigation(req: InvestigateRequest):
        incident = from_input(req.source, req.payload)
        inv = build_investigator(prometheus_url=req.prometheus, loki_url=req.loki,
                                 github_repo=req.github_repo)
        job = {"incident": incident, "inv": inv, "status": "queued", "report": None}
        jobs[incident.id] = job
        asyncio.create_task(_run(job, incident.id))
        return {"run_id": incident.id, "status": "queued"}

    async def _run(job, rid):
        job["status"] = "running"
        try:
            rep = await job["inv"].run(job["incident"])
            job["report"] = rep
            job["status"] = "done"
        except Exception as e:  # noqa: BLE001
            job["status"] = f"error: {e}"

    @app.get("/v1/investigations/{rid}")
    async def get_investigation(rid: str):
        job = jobs.get(rid)
        if not job:
            # try store
            from sre_agent.infra import RunStore
            store = RunStore(Path("data") / "runs.db")
            run = store.get_run(rid)
            if not run:
                raise HTTPException(404, "not found")
            return {"run_id": rid, "status": run["state"], "report": run["report"]}
        return {"run_id": rid, "status": job["status"],
                "report": job["report"].model_dump(mode="json") if job["report"] else None}

    @app.get("/v1/investigations/{rid}/stream")
    async def stream(rid: str):
        async def gen():
            while True:
                job = jobs.get(rid)
                if job:
                    yield f"data: {json.dumps({'status': job['status']})}\n\n"
                    if job["status"] == "done" or job["status"].startswith("error"):
                        break
                await asyncio.sleep(1)
        return StreamingResponse(gen(), media_type="text/event-stream")

    @app.post("/alert")
    async def alertmanager_webhook(request: Request):
        payload = await request.json()
        incident = from_input("alert", payload)
        inv = build_investigator()
        job = {"incident": incident, "inv": inv, "status": "queued", "report": None}
        jobs[incident.id] = job
        asyncio.create_task(_run(job, incident.id))
        return {"run_id": incident.id}

    @app.get("/", response_class=HTMLResponse)
    async def ui():
        return Path("src/sre_agent/templates/index.html").read_text(encoding="utf-8") \
            if Path("src/sre_agent/templates/index.html").exists() else "<h1>sre-agent</h1>"

    return app
