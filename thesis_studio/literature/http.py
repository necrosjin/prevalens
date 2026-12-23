"""The one way literature sources reach the network: timeout, retry with backoff, a polite gap between
requests to the same host (NCBI allows 3 per second without a key), and a disk cache keyed by the request,
so repeating a search during one research session costs nothing.

Certificates are checked with the operating system's own verifier (truststore), because some services
(Europe PMC) send an incomplete certificate chain that Python's bundled store rejects. Checking is never
switched off.
"""
from __future__ import annotations

import hashlib
import json
import os
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .. import __version__
from ..config import APP_TOKEN

TIMEOUT_S = 20
RETRIES = 3                       # attempts after the first
BACKOFF_S = 1.0                   # 1 s, 2 s, 4 s
CACHE_TTL_S = 24 * 3600
MIN_INTERVAL_S = {"eutils.ncbi.nlm.nih.gov": 0.34, "api.crossref.org": 0.2, "www.ebi.ac.uk": 0.1,
                  "api.openalex.org": 0.1}


class SourceError(RuntimeError):
    """A source could not be reached or answered badly; the message names the source."""

    def __init__(self, source: str, message: str):
        super().__init__(f"{source}: {message}")
        self.source = source


def _context() -> ssl.SSLContext:
    try:
        import truststore
        return truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except ImportError:                       # pragma: no cover - truststore ships with the app's packages
        return ssl.create_default_context()


class Http:
    def __init__(self, cache_dir: str | Path | None = None, *, timeout: float = TIMEOUT_S, retries: int = RETRIES,
                 backoff: float = BACKOFF_S, ttl: float = CACHE_TTL_S, sleep=time.sleep):
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.timeout, self.retries, self.backoff, self.ttl, self.sleep = timeout, retries, backoff, ttl, sleep
        self._ctx = _context()
        self._lock = threading.Lock()
        self._last: dict[str, float] = {}

    # ------------------------------------------------------------------ cache
    def _key(self, url: str, params: dict) -> str:
        blob = url + "?" + urllib.parse.urlencode(sorted((k, str(v)) for k, v in params.items()))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def _cached(self, key: str) -> Any | None:
        if not self.cache_dir:
            return None
        f = self.cache_dir / f"{key}.json"
        try:
            if time.time() - f.stat().st_mtime > self.ttl:
                return None
            return json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _store(self, key: str, data: Any) -> None:
        if not self.cache_dir:
            return
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            (self.cache_dir / f"{key}.json").write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass                                # the cache is a convenience, never a reason to fail

    # ------------------------------------------------------------------ requests
    def _wait_turn(self, host: str) -> None:
        gap = MIN_INTERVAL_S.get(host, 0.1)
        with self._lock:
            now = time.monotonic()
            wait = self._last.get(host, 0) + gap - now
            self._last[host] = max(now, self._last.get(host, 0) + gap)
        if wait > 0:
            self.sleep(wait)

    def get_json(self, source: str, url: str, params: dict, *, cache: bool = True) -> Any:
        key = self._key(url, params)
        if cache:
            hit = self._cached(key)
            if hit is not None:
                return hit
        full = url + "?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(full, headers={"User-Agent": f"{APP_TOKEN}/{__version__} (thesis topic research)",
                                                    "Accept": "application/json"})
        host = urllib.parse.urlsplit(url).hostname or ""
        last_error = "no answer"
        for attempt in range(self.retries + 1):
            self._wait_turn(host)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout, context=self._ctx) as r:
                    data = json.loads(r.read())
                if cache:
                    self._store(key, data)
                return data
            except urllib.error.HTTPError as e:
                last_error = f"answered HTTP {e.code}"
                if e.code not in (429, 500, 502, 503, 504):
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                reason = getattr(e, "reason", e)
                last_error = "timed out" if isinstance(reason, TimeoutError) or "timed out" in str(reason) else \
                    f"could not be reached ({reason})"
            except ValueError:
                last_error = "sent an answer that is not JSON"
                break
            if attempt < self.retries:
                self.sleep(self.backoff * (2 ** attempt))
        raise SourceError(source, last_error)


def default_cache_dir() -> Path:
    from .. import config
    return Path(os.environ.get("THESIS_STUDIO_LIT_CACHE", config.DATA_DIR / "cache" / "literature"))
