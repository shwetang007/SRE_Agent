"""Eval runner (replay mode): runs fixtures through pipeline, scores signals."""
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
GROUND_TRUTH = {
    "pod_oomkilled.txt": {"expect_kinds": ["oomkilled", "restart_spike"]},
    "alert_crashloop.json": {"expect_kinds": ["crashloop"]},
    "logs_bad_deploy.txt": {"expect_any": ["error_template", "error_burst"]},
}


async def main() -> int:
    from sre_agent.intake import from_input
    from sre_agent.infra import QuotaManager, RunStore, Tracer
    from sre_agent.knowledge.fetch import Fetcher
    from sre_agent.knowledge.search import SearchLadder
    from sre_agent.models import Evidence
    from sre_agent.reasoner.engine import Investigator
    from sre_agent.verifier import Verifier
    import tempfile

    passed = failed = 0
    with tempfile.TemporaryDirectory() as td:
        store = RunStore(Path(td) / "r.db")
        for fx, truth in GROUND_TRUTH.items():
            p = FIXTURES / fx
            if not p.exists():
                continue
            src = "alert" if fx.endswith(".json") else ("pod" if "pod" in fx else "logs")
            inc = from_input(src, p.read_text(encoding="utf-8"))
            # inject fixture as stdin evidence directly (no external collectors)
            inv = Investigator(
                store=store, quota=QuotaManager(), tracer=Tracer(), router=None,
                collectors=[], search=SearchLadder(store, QuotaManager(), searxng_url="http://127.0.0.1:1"),
                fetcher=Fetcher(store), verifier=Verifier(Fetcher(store)))
            # pre-seed evidence so analyzers see it
            ev = Evidence.make("eval", "log" if src != "alert" else "event", fx, inc.raw_text)
            inv.evidence = [ev]
            rep = await inv.run(inc)
            kinds = {s.kind for s in rep.signals}
            ok = any(k in kinds for k in truth.get("expect_kinds", truth.get("expect_any", [])))
            print(f"{'PASS' if ok else 'FAIL'} {fx}: signals={sorted(kinds)[:6]}")
            passed += ok
            failed += (not ok)
    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
