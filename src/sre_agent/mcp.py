"""Minimal MCP server exposing investigate_incident + search_docs_verified (stdio JSON-RPC)."""
from __future__ import annotations

import asyncio
import json
import sys


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": "2024-11-05",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "sre-agent", "version": "0.1.0"}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": [
            {"name": "investigate_incident",
             "description": "Run read-only incident investigation; returns report with verified citations.",
             "inputSchema": {"type": "object", "properties": {
                 "source": {"type": "string", "enum": ["alert", "logs", "pod", "text"]},
                 "payload": {"type": "string"}}, "required": ["source", "payload"]}},
            {"name": "search_docs_verified",
             "description": "Search web docs and return only programmatically verified citations.",
             "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}},
                             "required": ["query"]}},
        ]}}
    if method == "tools/call":
        name = msg["params"]["name"]
        args = msg["params"].get("arguments", {})
        if name == "investigate_incident":
            from sre_agent.intake import from_input
            from sre_agent.pipeline import build_investigator
            from sre_agent.reporter import to_markdown
            inc = from_input(args.get("source", "text"), args.get("payload", ""))
            rep = asyncio.run(build_investigator().run(inc))
            text = to_markdown(rep)
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": text}],
                "isError": False}}
        if name == "search_docs_verified":
            from sre_agent.infra import QuotaManager, RunStore
            from sre_agent.knowledge.search import SearchLadder
            store = RunStore(__import__("pathlib").Path("data") / "runs.db")
            hits = asyncio.run(SearchLadder(store, QuotaManager()).search(args.get("query", "")))
            text = "\n".join(f"- {h.title} — {h.url} (tier {h.tier})" for h in hits[:10])
            return {"jsonrpc": "2.0", "id": mid, "result": {
                "content": [{"type": "text", "text": text or "no results"}], "isError": False}}
    if mid is not None:
        return {"jsonrpc": "2.0", "id": mid,
                "error": {"code": -32601, "message": f"method {method} not found"}}
    return None


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        resp = handle(msg)
        if resp:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
