import pytest

from sre_agent.intake import from_input
from sre_agent.models import IncidentType


def test_intake_alert():
    payload = {"commonLabels": {"alertname": "HighLatency", "service": "api",
                                "namespace": "prod", "severity": "critical"},
               "commonAnnotations": {"summary": "p99 > 2s"},
               "alerts": [{"startsAt": "2026-11-25T10:00:00Z"}]}
    inc = from_input("alert", payload)
    assert inc.title == "p99 > 2s"
    assert inc.service == "api"
    assert inc.severity.value == "critical"


def test_intake_logs_detects_service():
    inc = from_input("logs", '{"service":"payment-svc","msg":"ERROR timeout"}')
    assert inc.service == "payment-svc"
    assert inc.incident_type == IncidentType.LOGS


def test_intake_pod():
    inc = from_input("pod", "pod payment-api-7d9f in namespace prod is CrashLoopBackOff")
    assert inc.pod == "payment-api-7d9f"
    assert inc.namespace == "prod"


@pytest.mark.asyncio
async def test_pipeline_end_to_end_no_llm():
    """Deterministic pipeline produces a Report object end-to-end, no LLM needed."""
    from sre_agent.infra import QuotaManager, RunStore, Tracer
    from sre_agent.knowledge.fetch import Fetcher
    from sre_agent.knowledge.search import SearchLadder
    from sre_agent.models import Evidence, Incident, Report, Severity
    from sre_agent.reasoner.engine import Investigator
    from sre_agent.verifier import Verifier
    import tempfile, pathlib

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        store = RunStore(pathlib.Path(td) / "r.db")
        inv = Investigator(
            store=store, quota=QuotaManager(), tracer=Tracer(), router=None,
            collectors=[], search=SearchLadder(store, QuotaManager(), searxng_url="http://127.0.0.1:1"),
            fetcher=Fetcher(store), verifier=Verifier(Fetcher(store)))
        inc = Incident(title="OOMKilled payment pod", service="payment",
                       severity=Severity.HIGH, incident_type=IncidentType.POD,
                       raw_text='{"reason":"OOMKilled","restart_count":8}')
        inv.evidence = [Evidence.make("eval", "log", "fixture", inc.raw_text)]
        rep = await inv.run(inc)
        assert isinstance(rep, Report)
        assert rep.run_id
