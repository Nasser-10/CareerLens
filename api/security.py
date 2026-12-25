from __future__ import annotations

from collections import defaultdict, deque
import hmac
from pathlib import Path
import re
import threading
import time
import uuid

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from api.config import get_settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._\- ]+")


def sanitize_filename(filename: str | None) -> str:
    """Strip directory traversal components and unsafe characters from filenames."""
    raw = Path(filename or "cv.pdf").name
    cleaned = _SAFE_FILENAME_RE.sub("_", raw).strip(" ._")
    if not cleaned:
        cleaned = "uploaded_cv"
    return cleaned[:120]


def verify_internal_api_key(
    api_key: str | None = Security(_api_key_header),
) -> None:
    """Enforce timing-safe API key verification when INTERNAL_API_KEY is configured."""
    settings = get_settings()
    expected = (settings.internal_api_key or "").strip()
    if not expected:
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="API authentication is not configured for production.",
            )
        return

    if not api_key or not hmac.compare_digest(api_key.strip(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key.",
            headers={"WWW-Authenticate": "ApiKey"},
        )


class SlidingWindowRateLimiter:
    """Thread-safe per-IP sliding window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def _client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit_dependency(bucket: str, rpm_attr: str):
    """Create a FastAPI dependency that enforces per-IP rate limiting for a route bucket."""

    def _enforce(request: Request) -> None:
        settings = get_settings()
        limit = getattr(settings, rpm_attr, settings.rate_limit_default_rpm)
        key = f"{bucket}:{_client_ip(request)}"
        allowed, retry_after = rate_limiter.check(key, limit=limit, window_seconds=60)
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
                headers={"Retry-After": str(retry_after)},
            )

    return Depends(_enforce)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach hardened security headers and a request correlation ID to every response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        try:
            response = await call_next(request)
        except Exception:
            # Never leak stack traces in API responses
            response = JSONResponse(
                status_code=500,
                content={
                    "detail": "An internal server error occurred.",
                    "request_id": request_id,
                },
            )

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        return response
