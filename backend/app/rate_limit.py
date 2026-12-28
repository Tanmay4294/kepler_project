"""Minimal in-memory sliding-window rate limiter for public FormGuard deployments."""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response


@dataclass(frozen=True)
class RateRule:
    method: str
    path_suffix: str
    max_requests: int
    window_seconds: float
    bucket: str


DEFAULT_RULES: tuple[RateRule, ...] = (
    RateRule("POST", "/sessions", 10, 60.0, "create_session"),
    RateRule("POST", "/documents", 20, 60.0, "upload_document"),
    RateRule("POST", "/check", 30, 60.0, "run_check"),
    RateRule("POST", "/report.pdf", 20, 60.0, "report_pdf"),
)


def _match_rule(method: str, path: str, rules: tuple[RateRule, ...]) -> RateRule | None:
    if method != "POST":
        return None
    for rule in rules:
        if rule.path_suffix == "/sessions" and path == "/sessions":
            return rule
        if rule.path_suffix != "/sessions" and path.startswith("/sessions/") and path.endswith(rule.path_suffix):
            return rule
    return None


def _client_key(request: Request, trust_proxy_headers: bool) -> str:
    if trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            first = forwarded.split(",", 1)[0].strip()
            if first:
                return first
    return request.client.host if request.client else "unknown"


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Per-IP sliding-window limiter with bounded memory via opportunistic pruning."""

    def __init__(
        self,
        app: object,
        *,
        enabled: bool = True,
        trust_proxy_headers: bool = False,
        rules: tuple[RateRule, ...] = DEFAULT_RULES,
    ) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self.enabled = enabled
        self.trust_proxy_headers = trust_proxy_headers
        self.rules = rules
        self._lock = threading.Lock()
        self._hits: dict[tuple[str, str], deque[float]] = {}

    def _allow(self, key: tuple[str, str], rule: RateRule) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - rule.window_seconds
        with self._lock:
            bucket = self._hits.get(key)
            if bucket is None:
                bucket = deque()
                self._hits[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= rule.max_requests:
                retry_after = max(1, int(bucket[0] + rule.window_seconds - now + 0.999))
                return False, retry_after
            bucket.append(now)
            # Opportunistically drop empty buckets to keep memory bounded.
            if len(self._hits) > 2048:
                stale = [k for k, q in self._hits.items() if not q or q[-1] <= cutoff]
                for k in stale:
                    del self._hits[k]
            return True, 0

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not self.enabled:
            return await call_next(request)
        rule = _match_rule(request.method, request.url.path, self.rules)
        if rule is None:
            return await call_next(request)
        ip = _client_key(request, self.trust_proxy_headers)
        allowed, retry_after = self._allow((rule.bucket, ip), rule)
        if not allowed:
            return JSONResponse(
                {"detail": "Too many requests. Try again shortly.", "code": "rate_limited"},
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )
        return await call_next(request)
