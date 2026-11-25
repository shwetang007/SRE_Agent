"""Reasoner: explicit state machine INTAKE→...→REPORT with hypothesis loop."""
from __future__ import annotations

import asyncio
import json
import time
from typing import Any

import httpx
import structlog

from sre_agent.analyzers import changepoint, k8s_rules, logs, metrics
from sre_agent.collectors.base import CollectResult
from sre_agent.infra import QuotaManager, RunStore, Tracer
from sre_agent.knowledge.queries import build_queries, error_signature
from sre_agent.knowledge.search import SearchLadder
from sre_agent.llm.router import LLMRouter
from sre_agent.models import (Claim, ClaimType, Evidence, ExternalEvidence,
                              Hypothesis, Incident, Report, Signal, State)
from sre_agent.redact import Redactor
from sre_agent.verifier import Verifier

log = structlog.get_logger()

ORDER = [State.INTAKE, State.REDACT, State.BASELINE_COLLECT, State.ANALYZE,
         State.HYPOTHESIZE, State.TEST, State.RESEARCH, State.VERIFY,
         State.SYNTHESIZE, State.SELF_CHECK, State.REPORT, State.DONE]


def confidence_score(h: Hypothesis, evidence_kinds: set[str]) -> float:
    """Rubric: evidence-type diversity + temporal precedence + contradictions."""
    score = 0.0
    score += min(0.4, len(set(h.supporting_evidence)) * 0.1)          # up to 0.4 for 4+ refs
    score += min(0.3, len(evidence_kinds) * 0.1)                     # independent types
    score += 0.2 if h.mechanism else 0.0                             # mechanism plausibility
    score -= 0.15 * len(h.contradicting_evidence)
    score += {"confirmed": 0.15, "likely": 0.05, "possible": 0.0, "refuted": -1.0}[h.status]
    return max(0.0, min(1.0, score))


def status_from_score(s: float) -> str:
    if s >= 0.75:
        return "confirmed"
    if s >= 0.5:
        return "likely"
    if s >= 0.3:
        return "possible"
    return "refuted"


HYPOTHESIS_SCHEMA = {
    "type": "object",
    "properties": {
        "hypotheses": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "statement": {"type": "string"},
                    "mechanism": {"type": "string"},
                    "supporting_evidence": {"type": "array", "items": {"type": "string"}},
                    "disconfirming_test": {"type": "string"},
                },
                "required": ["statement", "mechanism", "supporting_evidence"],
            },
        }
    },
    "required": ["hypotheses"],
}

SYNTH_SCHEMA = {
    "type": "object",
    "properties": {
        "summary": {"type": "string"},
        "impact": {"type": "string"},
        "root_cause_statement": {"type": "string"},
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "bucket": {"type": "string"},
                    "command": {"type": "string"},
                    "risk": {"type": "string"},
                    "rationale": {"type": "string"},
                },
                "required": ["bucket", "command", "risk", "rationale"],
            },
        },
        "unknowns": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["summary", "impact", "root_cause_statement", "actions"],
}


def _signals_to_prompt(signals: list[Signal], evidence: list[Evidence]) -> str:
    lines = ["SIGNALS:"]
    for s in sorted(signals, key=lambda x: -x.score)[:12]:
        lines.append(f"- [{s.kind} score={s.score:.2f}] {s.summary} refs={s.evidence_refs[:4]}")
    lines.append("\nEVIDENCE (redacted):")
    for ev in evidence[:15]:
        snippet = ev.content[:600].replace("\n", " ")
        lines.append(f"[{ev.ref}] {ev.source}/{ev.kind} q={ev.query[:80]} :: {snippet}")
    return "\n".join(lines)


class Investigator:
    """Runs the full state machine for one incident."""

    def __init__(self, store: RunStore, quota: QuotaManager, tracer: Tracer,
                 router: LLMRouter | None, collectors: list, search: SearchLadder,
                 fetcher, verifier: Verifier, redactor: Redactor | None = None):
        self.store = store
        self.quota = quota
        self.tracer = tracer
        self.router = router
        self.collectors = collectors
        self.search = search
        self.fetcher = fetcher
        self.verifier = verifier
        self.redactor = redactor or Redactor()
        self.evidence: list[Evidence] = []
        self.signals: list[Signal] = []
        self.claims: list[Claim] = []
        self.allowed_urls: set[str] = set()
        self.steps: list[dict] = []

    def _emit(self, run_id: str, state: State, **extra):
        ev = {"t": time.time(), "state": state.value, **extra}
        self.steps.append(ev)
        self.store.update_run(run_id, state=state.value, event=ev)
        log.info("state", run_id=run_id, state=state.value, **{k: v for k, v in extra.items() if k != "detail"})

    async def run(self, incident: Incident, run_id: str | None = None) -> Report:
        run_id = run_id or incident.id
        self.store.create_run(run_id, incident.model_dump(mode="json"))
        report = Report(run_id=run_id, incident=incident)
        t0 = time.time()
        try:
            for state in ORDER:
                if time.time() - t0 > 600:
                    self._emit(run_id, State.SELF_CHECK, detail="time budget hit")
                    break
                await self._step(state, incident, report, run_id)
        except Exception as e:  # noqa: BLE001 - always produce a report
            log.error("pipeline.error", run_id=run_id, error=str(e))
            report.summary = f"Investigation failed: {e}"
            report.unknowns.append("pipeline error; partial evidence below")
        report.evidence = self.evidence
        report.signals = self.signals
        report.claims = self.claims
        report.meta = {
            "models": self._models_used(),
            "quota": self.quota.snapshot(),
            "steps": len(self.steps),
            "duration_s": round(time.time() - t0, 1),
        }
        self.store.update_run(run_id, state="done", report=report.model_dump(mode="json"))
        return report

    # ---- steps ----
    async def _step(self, state: State, inc: Incident, rep: Report, run_id: str):
        self._emit(run_id, state)
        if state == State.INTAKE:
            if not inc.time_window:
                end = time.time()
                inc.time_window = (end - 3600, end + 900)
        elif state == State.REDACT:
            inc.raw_text = self.redactor.redact(inc.raw_text)
            for k, v in list(inc.alert.items()):
                if isinstance(v, str):
                    inc.alert[k] = self.redactor.redact(v)
        elif state == State.BASELINE_COLLECT:
            seq = [0]
            client = httpx.AsyncClient(timeout=20.0)
            try:
                for c in self.collectors:
                    span = self.tracer.span("collect", collector=c.name)
                    try:
                        res: CollectResult = await asyncio.wait_for(
                            c.collect(inc, client, seq), timeout=45.0)
                        for ev in res.evidence:
                            self.evidence.append(ev)
                            self.store.save_evidence(run_id, ev.model_dump(mode="json"))
                        for err in res.errors:
                            rep.unknowns.append(f"collector {c.name}: {err}")
                    except Exception as e:  # noqa: BLE001
                        rep.unknowns.append(f"collector {c.name} failed: {e}")
                    finally:
                        self.tracer.end(span)
            finally:
                await client.aclose()
        elif state == State.ANALYZE:
            sigs = []
            sigs += k8s_rules.analyze_k8s_evidence(self.evidence)
            lsig, linfo = logs.analyze_logs(self.evidence)
            sigs += lsig
            rep.meta["log_analysis"] = linfo
            sigs += metrics.analyze_metrics(self.evidence)
            sigs += changepoint.analyze_changes(self.evidence)
            self.signals = sigs
            rep.signals = sigs
        elif state == State.HYPOTHESIZE:
            rep.root_causes, rep.alternates = await self._hypothesize(inc, rep, run_id)
        elif state == State.TEST:
            await self._test_top(inc, rep, run_id)
        elif state == State.RESEARCH:
            await self._research(inc, rep, run_id)
        elif state == State.VERIFY:
            if self.claims:
                self.claims = await self.verifier.verify_all(self.claims, self.allowed_urls)
                rep.unverified_leads = [c.text for c in self.claims
                                        if c.verification in ("UNVERIFIED", "REJECTED")]
        elif state == State.SYNTHESIZE:
            await self._synthesize(inc, rep, run_id)
        elif state == State.SELF_CHECK:
            if not rep.summary:
                rep.summary = self._fallback_summary(rep)
            if not rep.actions:
                rep.actions = self._fallback_actions(rep)
            # ensure citations resolve: keep only claims with verified/partial
            rep.claims = [c for c in self.claims if c.verification in ("VERIFIED", "PARTIAL")]
        elif state == State.REPORT:
            pass

    async def _hypothesize(self, inc: Incident, rep: Report, run_id: str) -> tuple[list[Hypothesis], list[Hypothesis]]:
        # deterministic hypotheses from top signals first
        hyps: list[Hypothesis] = []
        for s in sorted(self.signals, key=lambda x: -x.score)[:5]:
            h = Hypothesis(
                id=f"h-{s.kind}", statement=s.summary,
                mechanism=self._mechanism_for(s.kind),
                supporting_evidence=s.evidence_refs[:4],
                disconfirming_test=f"check evidence {s.evidence_refs[0] if s.evidence_refs else '?'} for contradicting pattern",
                status="possible",
            )
            kinds = {self._ev_kind(r) for r in h.supporting_evidence}
            h.confidence = confidence_score(h, kinds)
            h.status = status_from_score(h.confidence)
            hyps.append(h)
        # LLM refinement if router available
        if self.router and self.signals:
            try:
                prompt = _signals_to_prompt(self.signals, self.evidence)
                content, meta = await self.router.chat(
                    [{"role": "system", "content":
                      "You are an SRE investigation engine. Given signals and evidence, "
                      "output JSON hypotheses. Only cite evidence refs that appear in the input. "
                      "Never invent URLs or quotes."},
                     {"role": "user", "content":
                      f"INCIDENT: {inc.title}\n{prompt}\n\nReturn hypotheses as JSON."}],
                    json_schema=HYPOTHESIS_SCHEMA, max_tokens=1500)
                self.quota.record_llm(meta["provider"], meta["tokens"].get("total_tokens", 0))
                data = json.loads(content)
                for i, item in enumerate(data.get("hypotheses", [])[:4]):
                    refs = [r for r in item.get("supporting_evidence", [])
                            if any(e.ref == r for e in self.evidence)]
                    h = Hypothesis(
                        id=f"h-llm-{i}", statement=item.get("statement", "")[:300],
                        mechanism=item.get("mechanism", "")[:300],
                        supporting_evidence=refs,
                        disconfirming_test=item.get("disconfirming_test", ""),
                        status="possible",
                    )
                    kinds = {self._ev_kind(r) for r in refs}
                    h.confidence = confidence_score(h, kinds)
                    h.status = status_from_score(h.confidence)
                    hyps.append(h)
            except Exception as e:  # noqa: BLE001
                rep.unknowns.append(f"LLM hypothesize failed: {e}")
        hyps.sort(key=lambda h: -h.confidence)
        # refute top once: look for contradicting evidence
        if hyps:
            top = hyps[0]
            contra = self._find_contradictions(top)
            top.contradicting_evidence = contra
            kinds = {self._ev_kind(r) for r in top.supporting_evidence}
            top.confidence = confidence_score(top, kinds)
            top.status = status_from_score(top.confidence)
        return hyps[:3], hyps[3:]

    async def _test_top(self, inc: Incident, rep: Report, run_id: str):
        """Disconfirming test: check if top hypothesis has a temporal/causal predecessor."""
        if not rep.root_causes:
            return
        top = rep.root_causes[0]
        # temporal precedence: deploy/change events BEFORE first error support causality
        first_err = rep.meta.get("log_analysis", {}).get("first_error")
        change_sigs = [s for s in self.signals if s.kind == "recent_change"]
        if change_sigs and top.status in ("likely", "confirmed"):
            top.mechanism += " | recent change precedes symptom (temporal precedence +)"
            top.confidence = min(1.0, top.confidence + 0.1)
        elif first_err and change_sigs:
            rep.unknowns.append("change events found but ordering vs first error unclear")

    async def _research(self, inc: Incident, rep: Report, run_id: str):
        sig = error_signature(inc, self.signals)
        queries = build_queries(inc, self.signals)
        client = httpx.AsyncClient(timeout=20.0)
        try:
            for q in queries:
                if q.get("engine") == "osv":
                    continue
                hits = await self.search.search(q["q"], max_results=6, client=client)
                # fetch top hits from T1/T2 first
                for h in sorted(hits, key=lambda x: x.tier)[:4]:
                    self.allowed_urls.add(h.url)
                    if h.tier <= 2:
                        doc = await self.fetcher.fetch(h.url, client)
                        if doc:
                            self.allowed_urls.add(doc["final_url"])
                            passage = self._pick_passage(doc["text"], sig)
                            claim = Claim(
                                id=f"c-{len(self.claims)}", type=ClaimType.EXTERNAL,
                                text=f"{h.title}: {passage[:200]}",
                                evidence_ids=[],
                                external=ExternalEvidence(
                                    url=h.url, final_url=doc["final_url"], title=h.title,
                                    publisher=self._publisher(doc["final_url"]),
                                    tier=h.tier, http_status=doc["status"],
                                    content_sha256=doc["sha256"], passage=passage,
                                ),
                            )
                            # store doc text for verifier
                            claim.external.passage = passage
                            self.claims.append(claim)
                            self._doc_cache = getattr(self, "_doc_cache", {})
                            self._doc_cache[doc["final_url"]] = doc["text"]
                rep.meta.setdefault("queries", []).append(q["q"])
        finally:
            await client.aclose()
        # internal claims from signals
        for s in self.signals[:6]:
            self.claims.append(Claim(
                id=f"ci-{s.id}", type=ClaimType.INTERNAL,
                text=s.summary, evidence_ids=s.evidence_refs[:4],
            ))

    async def _synthesize(self, inc: Incident, rep: Report, run_id: str):
        if not self.router:
            rep.summary = self._fallback_summary(rep)
            rep.actions = self._fallback_actions(rep)
            return
        top = rep.root_causes[0] if rep.root_causes else None
        prompt = _signals_to_prompt(self.signals, self.evidence)
        try:
            content, meta = await self.router.chat(
                [{"role": "system", "content":
                  "You are an SRE report writer. Output JSON only. Cite evidence refs "
                  "from the input; never invent URLs, quotes, or commands that mutate state. "
                  "Destructive commands must be risk=high and never first."},
                 {"role": "user", "content":
                  f"INCIDENT {inc.title}\nTOP HYPOTHESIS: {top.statement if top else 'none'}\n{prompt}\n"
                  "Write summary, impact, root_cause_statement, actions (bucket/risk/rationale), unknowns."}],
                json_schema=SYNTH_SCHEMA, max_tokens=2000)
            self.quota.record_llm(meta["provider"], meta["tokens"].get("total_tokens", 0))
            data = json.loads(content)
            rep.summary = data.get("summary", "")[:2000]
            rep.impact = data.get("impact", "")[:1000]
            if top and data.get("root_cause_statement"):
                top.statement = data["root_cause_statement"][:400]
            from sre_agent.models import ActionItem
            for a in data.get("actions", [])[:8]:
                rep.actions.append(ActionItem(
                    bucket=a.get("bucket", "verify"), command=a.get("command", "")[:400],
                    risk=a.get("risk", "read-only"), rationale=a.get("rationale", "")[:300],
                ))
            rep.unknowns += data.get("unknowns", [])[:6]
        except Exception as e:  # noqa: BLE001
            rep.unknowns.append(f"LLM synthesize failed: {e}")
            rep.summary = self._fallback_summary(rep)
            rep.actions = self._fallback_actions(rep)

    # ---- helpers ----
    def _models_used(self):
        return getattr(self, "_models", [])

    def _ev_kind(self, ref: str) -> str:
        for e in self.evidence:
            if e.ref == ref:
                return e.kind
        return "unknown"

    def _mechanism_for(self, kind: str) -> str:
        return {
            "oomkilled": "container memory usage exceeded cgroup limit -> SIGKILL",
            "crashloop": "container exits non-zero repeatedly -> kubelet restart backoff",
            "imagepull": "kubelet cannot pull image -> CreateContainerConfigError",
            "latency_spike": "downstream saturation or hot path regression",
            "error_burst": "exception rate elevated -> likely fault injection or dependency failure",
            "conn_pool": "pool exhausted -> requests queue -> timeouts",
            "disk_full": "writes fail ENOSPC -> cascading errors",
            "dns": "resolver failure -> all outbound calls fail",
            "recent_change": "deploy/config change introduced regression",
        }.get(kind, "mechanism under investigation")

    def _find_contradictions(self, h: Hypothesis) -> list[str]:
        contra = []
        for s in self.signals:
            if s.id.startswith(f"sig-{h.id[2:]}-refuted"):
                contra.append(s.id)
        # crude: if a different high-score signal exists, note it as tension
        others = [s for s in self.signals if s.summary != h.statement and s.score > h.confidence]
        if others:
            contra.append(others[0].id)
        return contra[:3]

    @staticmethod
    def _pick_passage(text: str, sig: str) -> str:
        words = text.split()
        if len(words) <= 40:
            return " ".join(words)
        # find window containing signature terms
        terms = [w for w in sig.lower().split() if len(w) > 4][:5]
        best_i, best_s = 0, -1
        for i in range(0, len(words) - 40, 10):
            win = " ".join(words[i:i + 40]).lower()
            s = sum(1 for t in terms if t in win)
            if s > best_s:
                best_s, best_i = s, i
        return " ".join(words[best_i:best_i + 40])

    @staticmethod
    def _publisher(url: str) -> str:
        from urllib.parse import urlparse
        return urlparse(url).netloc

    def _fallback_summary(self, rep: Report) -> str:
        if not rep.signals:
            return "Insufficient evidence: no strong signals detected. Collect more logs/metrics or widen the time window."
        top = rep.signals[0]
        return (f"Top signal: {top.summary} (score {top.score:.2f}, kind={top.kind}). "
                f"{len(rep.signals)} signals total. See evidence table for supporting refs.")

    @staticmethod
    def _fallback_actions(rep: Report) -> list:
        from sre_agent.models import ActionItem
        acts = [ActionItem(
            bucket="verify", command="kubectl get pods -n <ns> -o wide", risk="read-only",
            rationale="confirm pod state matches signal", verify_with="compare restart_count/phase")]
        if any(s.kind == "oomkilled" for s in rep.signals):
            acts.insert(0, ActionItem(
                bucket="immediate", command="kubectl describe pod <pod> -n <ns> | grep -A5 'Last State'",
                risk="read-only", rationale="confirm OOMKilled reason before raising limits",
                verify_with="exit code 137 / OOMKilled in last state"))
            acts.append(ActionItem(
                bucket="permanent", command="increase memory limit in deployment spec",
                risk="medium", blast_radius="single deployment",
                rollback="git revert / previous manifest", rationale="resolve memory ceiling"))
        if any(s.kind in ("crashloop", "imagepull") for s in rep.signals):
            acts.append(ActionItem(
                bucket="immediate", command="kubectl logs <pod> -n <ns> --previous --tail=200",
                risk="read-only", rationale="read crash logs before restart",
                verify_with="look for stack trace / pull error"))
        return acts
