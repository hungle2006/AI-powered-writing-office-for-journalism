"""Bounded warm-instance HTTPS transport for the Cloudflare Worker only.

Owns sockets, not cookies, auth, or retries. An ambiguous POST is never
reissued here. The gateway decides the existing pre-dispatch OIDC fallback.
"""
from collections import deque
from dataclasses import dataclass
from http.client import HTTPException, HTTPSConnection
import re
from threading import Lock
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.request import Request

_RESPONSE_LIMIT = 2_000_000
_ERROR_LIMIT = 16_000
_TIMEOUT = 20
_WORKER = re.compile(r"https://([a-z0-9-]+\.[a-z0-9-]+\.workers\.dev)")


@dataclass(frozen=True)
class WorkerResponse:
    status: int
    content_type: str
    body: bytes


class WorkerUnavailable(Exception):
    """A transport failure without an authoritative response."""


def legacy_post(opener, origin, body, headers):
    # Never follow redirects: the gateway passes its existing no-redirect opener.
    try:
        with opener.open(Request(origin + "/internal", data=body, headers=headers, method="POST"),
                         timeout=_TIMEOUT) as response:
            return WorkerResponse(200, response.headers.get_content_type(), response.read(_RESPONSE_LIMIT+1))
    except HTTPError as response:
        with response:
            return WorkerResponse(response.code, response.headers.get_content_type(), response.read(_ERROR_LIMIT))
    except (URLError, OSError, HTTPException) as error:
        raise WorkerUnavailable() from error


class WorkerConnectionPool:
    def __init__(self, *, factory=HTTPSConnection, clock=monotonic, max_idle=4, idle_seconds=8):
        self._factory = factory
        self._clock = clock
        self._max_idle = max_idle
        self._idle_seconds = idle_seconds
        self._idle = deque()
        self._lock = Lock()

    def _lease(self, host):
        now = self._clock()
        chosen = None
        expired = []
        with self._lock:
            for _ in range(len(self._idle)):
                name, conn, released = self._idle.pop()
                if now - released >= self._idle_seconds:
                    expired.append(conn)
                elif name == host and chosen is None:
                    chosen = conn
                else:
                    self._idle.appendleft((name, conn, released))
        for conn in expired:
            conn.close()
        return chosen if chosen is not None else self._factory(host, timeout=_TIMEOUT)

    def _release(self, host, conn):
        if self._max_idle == 0:
            conn.close()
            return
        with self._lock:
            expired = self._idle.popleft()[1] if len(self._idle) >= self._max_idle else None
            self._idle.append((host, conn, self._clock()))
        if expired is not None:
            expired.close()

    def post(self, origin, body, headers):
        match = _WORKER.fullmatch(origin)
        if not match:
            raise WorkerUnavailable()
        host = match[1]
        conn = None
        reusable = False
        try:
            conn = self._lease(host)
            conn.request("POST", "/internal", body=body, headers=headers)
            with conn.getresponse() as response:
                status = response.status
                limit = _RESPONSE_LIMIT if 200 <= status < 300 else _ERROR_LIMIT
                expected = response.length
                raw = response.read(limit+1)
                if expected is not None and expected <= limit and len(raw) != expected:
                    raise WorkerUnavailable()
                complete = response.length == 0 or (response.chunked and response.isclosed())
                reusable = (complete and not response.will_close and response.isclosed() and
                            len(raw) <= limit and conn.sock is not None)
                # Preserve the legacy response boundary on error replies.
                return WorkerResponse(status, response.headers.get_content_type(),
                                      raw if 200 <= status < 300 else raw[:limit])
        except (OSError, HTTPException) as error:
            raise WorkerUnavailable() from error
        finally:
            if conn is not None:
                if reusable:
                    self._release(host, conn)
                else:
                    conn.close()


WORKER_POOL = WorkerConnectionPool()
