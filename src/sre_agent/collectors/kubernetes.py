"""Kubernetes read-only collector: pod status, events, previous logs, rollout, nodes.

Uses the official `kubernetes` client when installed; falls back to kubectl JSON
subprocess-free path is NOT used — we require the client lib (optional extra `k8s`).
RBAC: get/list/watch only, no secrets.
"""
from __future__ import annotations

import json

import httpx

from sre_agent.collectors.base import CollectResult, cap_text
from sre_agent.models import Evidence, Incident

try:
    from kubernetes import client, config  # type: ignore
    _K8S = True
except Exception:  # noqa: BLE001
    _K8S = False


class KubernetesCollector:
    name = "k8s"

    def __init__(self, namespace: str | None = None, in_cluster: bool = False):
        self.namespace = namespace
        self.in_cluster = in_cluster
        self._core = None
        self._apps = None
        self._ev = None

    def _clients(self):
        if not _K8S:
            raise RuntimeError("kubernetes client not installed; `uv sync --extra k8s`")
        if self._core is None:
            try:
                config.load_incluster_config() if self.in_cluster else config.load_kube_config()
            except Exception:
                config.load_kube_config()
            self._core = client.CoreV1Api()
            self._apps = client.AppsV1Api()
            self._ev = client.CoreV1Api()
        return self._core, self._apps

    async def collect(self, incident: Incident, client_: httpx.AsyncClient, seq: list[int]) -> CollectResult:
        res = CollectResult()
        try:
            core, apps = self._clients()
        except Exception as e:
            res.errors.append(f"k8s init: {e}")
            return res
        ns = self.namespace or incident.namespace or "default"
        pod_name = incident.pod

        def _run(fn):
            # kubernetes client is sync; run in thread
            import asyncio
            return asyncio.to_thread(fn)

        # pod status
        if pod_name:
            try:
                pod = await _run(lambda: core.read_namespaced_pod(pod_name, ns))
                status = pod.status
                cs = [{
                    "name": c.name, "ready": c.ready, "restart_count": c.restart_count,
                    "state": c.state.model_dump() if c.state else None,
                    "last_state": c.last_state.model_dump() if c.last_state else None,
                } for c in (status.container_statuses or [])]
                res.evidence.append(Evidence.make(
                    "k8s", "event", f"pod/{pod_name}", json.dumps({
                        "phase": status.phase, "pod_ip": status.pod_ip,
                        "conditions": [c.model_dump() for c in (status.conditions or [])],
                        "container_statuses": cs,
                    }, default=str), meta={"_seq": seq[0], "namespace": ns, "pod": pod_name}))
                seq[0] += 1
                # previous container logs
                for c in cs:
                    try:
                        logs = await _run(lambda c=c['name']: core.read_namespaced_pod_log(
                            pod_name, ns, container=c, previous=True, tail_lines=500,
                            timestamps=True))
                        if logs:
                            res.evidence.append(Evidence.make(
                                "k8s", "log", f"pod/{pod_name}/{c['name']} previous",
                                cap_text(logs), meta={"_seq": seq[0], "previous": True}))
                            seq[0] += 1
                    except Exception as e:
                        res.errors.append(f"k8s prev logs {c['name']}: {e}")
            except Exception as e:
                res.errors.append(f"k8s pod {pod_name}: {e}")

        # events in namespace (and for pod)
        try:
            field = f"involvedObject.name={pod_name}" if pod_name else None
            evs = await _run(lambda: core.list_namespaced_event(
                ns, field_selector=field, limit=200))
            items = [{
                "reason": e.reason, "type": e.type, "message": e.message,
                "count": e.count, "first": str(e.first_timestamp), "last": str(e.last_timestamp),
                "involved": e.involved_object.name if e.involved_object else None,
            } for e in (evs.items or [])]
            res.evidence.append(Evidence.make(
                "k8s", "event", f"events ns={ns}", json.dumps(items, default=str),
                meta={"_seq": seq[0], "namespace": ns}))
            seq[0] += 1
        except Exception as e:
            res.errors.append(f"k8s events: {e}")

        # deployments rollout history
        try:
            deps = await _run(lambda: apps.list_namespaced_deployment(ns))
            out = [{
                "name": d.metadata.name,
                "replicas": d.spec.replicas, "ready": d.status.ready_replicas,
                "updated": d.status.updated_replicas,
                "conditions": [c.model_dump() for c in (d.status.conditions or [])],
                "annotations": {k: v for k, v in (d.metadata.annotations or {}).items()
                                if "revision" in k or "change-cause" in k},
            } for d in (deps.items or [])]
            res.evidence.append(Evidence.make(
                "k8s", "event", f"deployments ns={ns}", json.dumps(out, default=str),
                meta={"_seq": seq[0], "namespace": ns}))
            seq[0] += 1
        except Exception as e:
            res.errors.append(f"k8s deployments: {e}")

        # node conditions
        try:
            nodes = await _run(lambda: core.list_node())
            out = [{
                "name": n.metadata.name,
                "conditions": [{"type": c.type, "status": c.status, "reason": c.reason}
                               for c in (n.status.conditions or [])],
                "pressure": n.status.conditions and any(
                    c.type in ("MemoryPressure", "DiskPressure", "PIDPressure") and c.status == "True"
                    for c in n.status.conditions),
            } for n in (nodes.items or [])]
            res.evidence.append(Evidence.make(
                "k8s", "event", "nodes", json.dumps(out, default=str),
                meta={"_seq": seq[0]}))
            seq[0] += 1
        except Exception as e:
            res.errors.append(f"k8s nodes: {e}")

        return res
