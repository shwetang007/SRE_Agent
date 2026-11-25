from sre_agent.redact import Redactor


def test_redacts_secrets():
    r = Redactor()
    text = ('key AKIAIOSFODNN7EXAMPLE token sk-abc123def456ghi789jkl012 '
            'jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U '
            'email admin@example.com pass=AKIAIOSFODNN7EXAMPLE')
    out = r.redact(text)
    assert "AKIAIOSFODNN7EXAMPLE" not in out
    assert "sk-abc123" not in out
    assert "eyJhbGciOiJIUzI1NiJ9" not in out
    assert "admin@example.com" not in out
    assert "«aws_key:" in out or "«openai_key:" in out or "«jwt:" in out


def test_redacts_conn_string():
    r = Redactor()
    out = r.redact("connect postgres://user:pass@db.internal:5432/app")
    assert "postgres://" not in out


def test_clean_text_untouched():
    r = Redactor()
    t = "ERROR connection timeout after 30s in payment-service"
    assert r.redact(t) == t
