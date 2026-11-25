"""Shared wiring: build Investigator from settings + env."""
from __future__ import annotations

from sre_agent.collectors.basic import FileCollector, StdinCollector
from sre_agent.collectors.github import GitHubCollector
from sre_agent.collectors.kubernetes import KubernetesCollector
from sre_agent.collectors.loki import LokiCollector
from sre_agent.collectors.prometheus import PrometheusCollector
from sre_agent.collectors.status import StatusFeedCollector
from sre_agent.config import get_settings, load_providers
from sre_agent.infra import QuotaManager, RunStore, Tracer
from sre_agent.knowledge.fetch import Fetcher
from sre_agent.knowledge.search import SearchLadder
from sre_agent.llm.router import LLMRouter
from sre_agent.reasoner.engine import Investigator
from sre_agent.redact import Redactor
from sre_agent.verifier import Verifier


def build_investigator(data_dir=None, extra_collectors=None,
                       prometheus_url=None, loki_url=None, github_repo=None,
                       k8s_namespace=None) -> Investigator:
    settings = get_settings()
    data_dir = data_dir or settings.data_dir
    store = RunStore(data_dir / "runs.db")
    quota = QuotaManager()
    tracer = Tracer()
    router = LLMRouter(load_providers(settings).providers)
    collectors = [StdinCollector()]
    if prometheus_url:
        collectors.append(PrometheusCollector(prometheus_url))
    if loki_url:
        collectors.append(LokiCollector(loki_url))
    collectors.append(KubernetesCollector(namespace=k8s_namespace))
    if github_repo:
        collectors.append(GitHubCollector(repo=github_repo))
    collectors.append(StatusFeedCollector())
    if extra_collectors:
        collectors.extend(extra_collectors)
    search = SearchLadder(store, quota, searxng_url=settings.searxng_url,
                          brave_key=settings.brave_api_key,
                          tavily_key=settings.tavily_api_key,
                          serper_key=settings.serper_api_key)
    fetcher = Fetcher(store, max_bytes=settings.fetch_max_bytes)
    verifier = Verifier(fetcher)
    return Investigator(store=store, quota=quota, tracer=tracer, router=router,
                        collectors=collectors, search=search, fetcher=fetcher,
                        verifier=verifier)
