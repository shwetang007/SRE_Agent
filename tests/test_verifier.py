import pytest

from sre_agent.models import Claim, ClaimType, ExternalEvidence
from sre_agent.verifier import quote_match


def test_quote_match_exact():
    assert quote_match("hello world this is a test", "prefix hello world this is a test suffix") == 1.0


def test_quote_match_partial():
    s = quote_match("the quick brown fox jumps", "the quick brown fix jumps over")
    assert 0.5 < s < 1.0


def test_quote_match_no():
    assert quote_match("completely different words here", "nothing alike at all") < 0.92


@pytest.mark.asyncio
async def test_verifier_rejects_non_provenance():
    from sre_agent.infra import RunStore
    from sre_agent.knowledge.fetch import Fetcher
    from sre_agent.verifier import Verifier
    import tempfile, pathlib

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        store = RunStore(pathlib.Path(td) / "t.db")
        v = Verifier(Fetcher(store))
        claim = Claim(id="c1", text="x", type=ClaimType.EXTERNAL,
                      external=ExternalEvidence(url="https://evil.example.com/x",
                                                 passage="some quote"))
        out = await v.verify_claim(claim, allowed_urls=set())
        assert out.verification == "REJECTED"
