"""Secret/PII redaction. Reversible map kept locally; never leaves the box."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("aws_key", re.compile(r"\b(AKIA|ASIA|ABIA|ACCA)[0-9A-Z]{16}\b")),
    ("aws_secret", re.compile(r"(?i)aws[_-]?(secret|session)[-_ ]?key[\"'\s:=]+[A-Za-z0-9/+=]{30,}")),
    ("gcp_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")),
    ("github_token", re.compile(r"\b(ghp|gho|ghu|ghs|ghr)_[0-9A-Za-z]{36,}\b")),
    ("github_pat", re.compile(r"\bgithub_pat_[0-9A-Za-z_]{50,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("bearer", re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]{20,}")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[0-9A-Za-z-]{10,}\b")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("credit_card", re.compile(r"\b(?:\d[ -]*?){13,16}\b")),
    ("hex_secret", re.compile(r"\b[0-9a-fA-F]{32,}\b")),  # high-entropy hex
    ("conn_string", re.compile(r"(?i)(postgres|mysql|mongodb|redis|amqp)://[^\s'\"]+")),
]

HOSTNAME_RE = re.compile(r"\b(?:[a-z0-9-]+\.)+(?:internal|local|corp|lan|svc|cluster\.local)\b", re.I)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


@dataclass
class Redactor:
    """Scrubs secrets/PII. `mapping` allows local reversal for debugging only."""
    redact_ips: bool = False
    mapping: dict[str, str] = field(default_factory=dict)
    _n: int = 0

    def _sub(self, text: str, kind: str) -> str:
        self._n += 1
        token = f"«{kind}:{self._n}»"
        self.mapping[token] = kind  # store kind only; raw value never persisted to disk
        return token

    def redact(self, text: str) -> str:
        if not text:
            return text
        out = text
        for kind, pat in PATTERNS:
            out = pat.sub(lambda m: self._sub(m.group(0), kind), out)
        out = HOSTNAME_RE.sub(lambda m: self._sub(m.group(0), "hostname"), out)
        if self.redact_ips:
            out = IP_RE.sub(lambda m: self._sub(m.group(0), "ip"), out)
        return out

    def restore_local(self, text: str) -> str:
        """Debug-only: tokens -> kind labels (raw secrets are NOT retained)."""
        return re.sub(r"«(\w+):(\d+)»", lambda m: f"[{m.group(1)}]", text)
