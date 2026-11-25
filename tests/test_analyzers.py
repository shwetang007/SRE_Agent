from sre_agent.analyzers.k8s_rules import analyze_k8s_evidence
from sre_agent.analyzers.logs import analyze_logs
from sre_agent.models import Evidence


def test_oomkilled_signal():
    ev = Evidence.make("k8s", "event", "pod/x", '{"reason":"OOMKilled","restart_count":5}')
    sigs = analyze_k8s_evidence([ev])
    kinds = {s.kind for s in sigs}
    assert "oomkilled" in kinds


def test_crashloop_signal():
    ev = Evidence.make("k8s", "event", "events", "Back-off restarting failed container CrashLoopBackOff")
    sigs = analyze_k8s_evidence([ev])
    assert any(s.kind == "crashloop" for s in sigs)


def test_log_error_burst():
    content = "\n".join(["2024-01-01T00:00:00 ERROR NullPointerException in OrderService"] * 10 +
                        ["2024-01-01T00:00:01 INFO ok"] * 90)
    ev = Evidence.make("stdin", "log", "raw", content)
    sigs, info = analyze_logs([ev])
    assert any(s.kind == "error_burst" for s in sigs)
    assert info["first_error"]
