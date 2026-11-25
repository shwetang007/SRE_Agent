"""Core domain models. Everything is Pydantic v2, JSON-serializable."""
from __future__ import annotations

import hashlib
import time
import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


def _now() -> float:
    return time.time()


def content_hash(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode()
    return hashlib.sha256(data).hexdigest()[:16]


class IncidentType(str, Enum):
    ALERT = "alert"
    LOGS = "logs"
    POD = "pod"
    TEXT = "text"


class Severity(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Incident(BaseModel):
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:12])
    title: str = ""
    service: str | None = None
    env: str | None = None
    namespace: str | None = None
    pod: str | None = None
    host: str | None = None
    versions: dict[str, str] = Field(default_factory=dict)
    severity: Severity = Severity.MEDIUM
    incident_type: IncidentType = IncidentType.TEXT
    alert: dict[str, Any] = Field(default_factory=dict)
    time_window: tuple[float, float] | None = None  # epoch start,end
    raw_text: str = ""
    created_at: float = Field(default_factory=_now)


class Evidence(BaseModel):
    """One collected artifact. `ref` is the citation handle used everywhere."""
    ref: str  # e.g. "ev-001"
    source: str  # collector name: prometheus, loki, k8s_events, stdin...
    kind: str  # metric | log | event | status | doc
    query: str = ""
    time_range: tuple[float, float] | None = None
    content: str = ""
    content_sha256: str = ""
    meta: dict[str, Any] = Field(default_factory=dict)
    collected_at: float = Field(default_factory=_now)

    @classmethod
    def make(cls, source: str, kind: str, query: str, content: str | bytes,
             time_range=None, meta=None, ref=None) -> "Evidence":
        if isinstance(content, str):
            raw = content.encode()
        else:
            raw = content
        n = meta.get("_seq") if meta else None
        return cls(
            ref=ref or f"ev-{source}-{content_hash(raw)}",
            source=source, kind=kind, query=query,
            content=content.decode(errors="replace") if isinstance(content, bytes) else content,
            content_sha256=content_hash(raw),
            time_range=time_range, meta=meta or {},
        )


class Signal(BaseModel):
    """Deterministic analyzer output — a suspicious, scored observation."""
    id: str
    kind: str  # oomkilled | crashloop | imagepull | probe_fail | latency_spike | error_burst | deploy_correlation | ...
    score: float  # 0..1
    summary: str
    evidence_refs: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class Hypothesis(BaseModel):
    id: str
    statement: str
    mechanism: str = ""
    supporting_evidence: list[str] = Field(default_factory=list)
    contradicting_evidence: list[str] = Field(default_factory=list)
    disconfirming_test: str = ""
    status: str = "possible"  # confirmed|likely|possible|refuted
    confidence: float = 0.0


class ClaimType(str, Enum):
    INTERNAL = "internal"
    EXTERNAL = "external"


class ExternalEvidence(BaseModel):
    url: str
    final_url: str | None = None
    title: str = ""
    publisher: str = ""
    tier: int = 4  # 1 official .. 4 blog
    retrieved_at: float = Field(default_factory=_now)
    http_status: int | None = None
    content_sha256: str = ""
    passage: str = ""  # verbatim <=40 words
    doc_version: str | None = None
    published_date: str | None = None


class Claim(BaseModel):
    id: str
    text: str
    type: ClaimType = ClaimType.INTERNAL
    evidence_ids: list[str] = Field(default_factory=list)
    external: ExternalEvidence | None = None
    verification: str = "UNVERIFIED"  # VERIFIED|PARTIAL|UNVERIFIED|REJECTED
    verification_notes: str = ""


class ActionItem(BaseModel):
    bucket: str  # immediate | verify | permanent
    command: str
    risk: str = "read-only"  # read-only|low|medium|high
    blast_radius: str = ""
    rollback: str = ""
    verify_with: str = ""
    rationale: str = ""
    citations: list[str] = Field(default_factory=list)


class Report(BaseModel):
    run_id: str
    incident: Incident
    summary: str = ""
    impact: str = ""
    timeline: list[dict[str, Any]] = Field(default_factory=list)
    root_causes: list[Hypothesis] = Field(default_factory=list)
    alternates: list[Hypothesis] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    signals: list[Signal] = Field(default_factory=list)
    claims: list[Claim] = Field(default_factory=list)
    actions: list[ActionItem] = Field(default_factory=list)
    unverified_leads: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)
    created_at: float = Field(default_factory=_now)


class State(str, Enum):
    INTAKE = "intake"
    REDACT = "redact"
    BASELINE_COLLECT = "baseline_collect"
    ANALYZE = "analyze"
    HYPOTHESIZE = "hypothesize"
    TEST = "test"
    RESEARCH = "research"
    VERIFY = "verify"
    SYNTHESIZE = "synthesize"
    SELF_CHECK = "self_check"
    REPORT = "report"
    DONE = "done"
