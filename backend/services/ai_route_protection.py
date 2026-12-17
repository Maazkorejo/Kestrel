# FIXES: main.py (line 62) — unauthenticated, unrate-limited AI routes
#        main.py (line 40) — request size check buffers full body before enforcing limit
#
# WIRE-IN:
#   1. Apply `Depends(get_current_session)` (from phase2-high/auth_dependencies.py)
#      to every AI route currently excluded from session checks: static/full scan,
#      streaming scan, remediation, AI Q&A, threat intel, threat modeling.
#   2. Add the rate limiter below (slowapi is a thin wrapper around a token
#      bucket / fixed window; swap for Redis-backed if you run multiple workers).
#   3. Replace your body-size-check middleware with BoundedBodyMiddleware,
#      which rejects oversized requests DURING the read, not after buffering.

from __future__ import annotations

from fastapi import FastAPI, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

MAX_BODY_BYTES = 600 * 1024  # 600 KiB, matching the existing documented limit


class BoundedBodyMiddleware(BaseHTTPMiddleware):
    """THE FIX for the body-size bypass: reads the body incrementally via the
    ASGI receive channel and aborts as soon as the cumulative size exceeds the
    limit — so a large chunked request can no longer be fully buffered before
    rejection. This replaces a check that ran only after `request.body()` had
    already materialized the whole payload.
    """

    async def dispatch(self, request: Request, call_next):
        content_length = request.headers.get("content-length")
        if content_length is not None and int(content_length) > MAX_BODY_BYTES:
            return JSONResponse({"error": "Request body too large"}, status_code=413)

        # For chunked / unknown-length requests, wrap the receive channel so
        # we can count bytes as they arrive and bail out early.
        received = 0
        original_receive = request.receive

        async def limited_receive():
            nonlocal received
            message = await original_receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received += len(body)
                if received > MAX_BODY_BYTES:
                    raise ValueError("Request body exceeded size limit during streaming read")
            return message

        request._receive = limited_receive  # type: ignore[attr-defined]

        try:
            return await call_next(request)
        except ValueError as e:
            if "size limit" in str(e):
                return JSONResponse({"error": "Request body too large"}, status_code=413)
            raise


def setup_rate_limiting(app: FastAPI) -> None:
    """THE FIX for unauthenticated+unlimited AI route abuse. Requires:
        pip install slowapi
    Apply the `@limiter.limit(...)` decorator to each AI route in addition
    to the auth dependency — auth alone doesn't stop a single authenticated
    user from hammering an expensive LLM-backed endpoint.
    """
    from slowapi import Limiter, _rate_limit_exceeded_handler
    from slowapi.util import get_remote_address
    from slowapi.errors import RateLimitExceeded

    limiter = Limiter(key_func=get_remote_address)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    return limiter


# Example usage in your router file:
#
#   from phase3_medium.ai_route_protection import setup_rate_limiting
#   from phase2_high.auth_dependencies import get_current_session
#
#   limiter = setup_rate_limiting(app)
#
#   @router.post("/ai/remediate")
#   @limiter.limit("10/minute")
#   def remediate(request: Request, payload: RemediationRequest,
#                 session: Session = Depends(get_current_session)):
#       ...
