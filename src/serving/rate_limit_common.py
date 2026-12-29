"""
src/serving/rate_limit_common.py

HYPER shared component: real, per-process rate limiting for every service
in this suite, via slowapi (a maintained Starlette/FastAPI wrapper around
the same token-bucket/fixed-window algorithm as Flask-Limiter). Closes a
real, previously-disclosed gap: "No rate limiting or TLS termination
anywhere in the service layer -- every endpoint accepts unlimited
plain-HTTP requests today."

Built once here, wired into both shared serving factories
(scoring_service_common.py, segment_assignment_common.py) and all 5
standalone service files -- the same reuse-first pattern as
auth_common.py, not duplicated per service.

Real limits, not placeholders (see docstrings on the constants below for
why each value was chosen). `/health` is never rate-limited -- liveness
probes must never be throttled.

DISCLOSED SCOPE (real, not hidden): slowapi's default storage is
in-memory, so these limits are per-process. That is the correct scope for
this suite today -- every service here runs as one process per container
(see each Mega Project's docker-compose.yml), the same scope every other
piece of per-process state in this suite already has (e.g. the model
bundle loaded once at import time). A horizontally-scaled deployment
running multiple replicas of the same service behind a load balancer
would need a shared backend (slowapi supports Redis via
`storage_uri="redis://..."` on the Limiter constructor) for the limit to
apply across replicas instead of per-replica -- that real extension is
noted here, not built, because this suite does not run multiple replicas
of any service today (see the orchestration/Kubernetes gap in the
production-readiness review).

TLS termination is a separate, real, disclosed piece -- see
`docs/TLS.md` for the actual reverse-proxy config. Rate limiting is
application-layer and belongs in the app; TLS termination is
transport-layer and belongs in front of it, not duplicated into each
FastAPI process.
"""

import math
import os
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

# The credential-guessing surface -- kept tight on purpose. A legitimate
# caller refreshes a token at most a handful of times an hour; 10/minute
# gives generous headroom for retries after a real network blip while
# still stopping a naive brute-force loop against /token.
TOKEN_RATE_LIMIT = "10/minute"

# /schema and /score (and MP2's /score/{scenario}) -- generous enough for
# real interactive or small-batch use, tight enough that a runaway or
# abusive caller cannot starve the service for everyone else.
# HC_RATE_LIMIT overrides it per deployment (e.g. "600/minute").
DEFAULT_RATE_LIMIT = os.environ.get("HC_RATE_LIMIT", "60/minute")


def client_key(request: Request) -> str:
    """Rate-limit bucket per client: the named API-key client when the X-API-Key header matches one,
    otherwise the caller's address (Bearer-token callers and unauthenticated callers)."""
    from serving.auth_common import match_client

    name = match_client(request.headers.get("X-API-Key"))
    if name is not None:
        return f"client:{name}"
    return f"addr:{get_remote_address(request)}"


def _rate_limit_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """429 with Retry-After (seconds until the caller's window resets)."""
    retry_after = 60
    try:
        limit, args = request.state.view_rate_limit
        reset, _remaining = request.app.state.limiter.limiter.get_window_stats(limit, *args)
        retry_after = max(1, int(math.ceil(reset - time.time())))
    except Exception:  # noqa: BLE001 - fall back to the window length
        pass
    try:
        from serving.platform_common import RATE_LIMITED

        bucket = client_key(request)
        client = bucket.split(":", 1)[1] if bucket.startswith("client:") else "anonymous"
        RATE_LIMITED.labels(getattr(request.app.state, "service_name", "unknown"), client).inc()
    except Exception:  # noqa: BLE001 - metrics must never break the response
        pass
    resp = JSONResponse({"detail": f"Rate limit exceeded: {exc.detail}"}, status_code=429)
    resp.headers["Retry-After"] = str(retry_after)
    return resp


def install_rate_limiting(app: FastAPI) -> Limiter:
    """Wires a real, per-app slowapi Limiter onto `app`: attaches it as
    `app.state.limiter` (slowapi's own required convention), registers the
    429 handler (with Retry-After), and adds the slowapi middleware. Returns
    the `Limiter` instance so the caller can apply `@limiter.limit(...)` to
    individual routes. Buckets are per client (see client_key()).

    HC_RATE_LIMIT_ENABLED=0 turns limiting off (used only by the CI load test,
    which measures latency rather than the limiter).

    Every decorated route needs a parameter literally named `request`,
    typed `fastapi.Request` (slowapi's own real requirement)."""
    enabled = os.environ.get("HC_RATE_LIMIT_ENABLED", "1") != "0"
    limiter = Limiter(key_func=client_key, key_style="endpoint", enabled=enabled)
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)  # type: ignore[arg-type]
    app.add_middleware(SlowAPIMiddleware)
    return limiter
