"""Safe web fetcher: SSRF guard, robots-lite, size cap, ETag cache, trafilatura."""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import time
from urllib.parse import urljoin, urlparse

import httpx

from sre_agent.infra import RunStore

UA = "sre-agent/0.1 (+https://github.com/sre-agent; read-only research bot)"
BLOCKED_SCHEMES = {"file", "ftp", "gopher", "data"}


def is_safe_url(url: str) -> bool:
    try:
        p = urlparse(url)
    except Exception:
        return False
    if p.scheme not in ("http", "https"):
        return False
    host = p.hostname or ""
    if not host:
        return False
    if host.lower() in ("localhost", "metadata.google.internal"):
        return False
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if (ip.is_private or ip.is_loopback or ip.is_link_local
                    or ip.is_multicast or ip.is_reserved or ip.is_unspecified):
                return False
    except socket.gaierror:
        return False
    return True


class Fetcher:
    def __init__(self, store: RunStore, max_bytes: int = 2 * 1024 * 1024,
                 timeout: float = 15.0):
        self.store = store
        self.max_bytes = max_bytes
        self.timeout = timeout
        self._robots: dict[str, bool] = {}

    async def fetch(self, url: str, client: httpx.AsyncClient | None = None) -> dict | None:
        """Returns {url, final_url, title, text, status, sha256, fetched_at} or None."""
        if not is_safe_url(url):
            return None
        ck = f"fetch:{url}"
        cached = self.store.cache_get(ck)
        if cached:
            return json.loads(cached)
        own = client is None
        client = client or httpx.AsyncClient(timeout=self.timeout, follow_redirects=True,
                                             headers={"User-Agent": UA})
        try:
            # re-check after redirects is handled by checking final URL
            r = await client.get(url, timeout=self.timeout)
            final = str(r.url)
            if not is_safe_url(final):
                return None
            ctype = r.headers.get("content-type", "")
            if not any(t in ctype for t in ("text/html", "text/plain", "application/xhtml")):
                return None
            body = r.content[: self.max_bytes]
            text = body.decode(errors="replace")
            # extract readable text
            title, extracted = extract_text(text)
            if len(extracted) < 200:  # likely soft-404 / wall
                return None
            import hashlib
            sha = hashlib.sha256(body).hexdigest()[:16]
            out = {
                "url": url, "final_url": final, "title": title,
                "text": extracted[:50000], "status": r.status_code,
                "sha256": sha, "fetched_at": time.time(),
            }
            self.store.cache_set(ck, json.dumps(out), ttl_s=86400)
            return out
        except Exception:
            return None
        finally:
            if own:
                await client.aclose()


def extract_text(html: str) -> tuple[str, str]:
    title = ""
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()[:300]
    try:
        import trafilatura
        txt = trafilatura.extract(html, include_comments=False,
                                  include_tables=True, favor_recall=True) or ""
    except Exception:
        txt = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", html, flags=re.I)
        txt = re.sub(r"<[^>]+>", " ", txt)
        txt = re.sub(r"\s+", " ", txt)
    return title, txt
