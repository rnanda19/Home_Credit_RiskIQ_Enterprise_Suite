"""
src/serving/platform_common.py

Shared production controls for every scoring service in the suite (15 services across 5 Mega Projects).
Built once and installed by both service factories and by the five standalone services, so every
container behaves the same way:

  - Model file integrity: a joblib/pickle bundle can run code when it is opened, so its SHA-256 is
    compared with the recorded fingerprint (``<bundle>.sha256`` sidecar, written by
    ``scripts/fingerprint_bundles.py`` after the notebooks run) BEFORE it is deserialised. A missing
    or mismatching fingerprint refuses the file; the service then starts degraded and ``/ready``
    answers 503, so Kubernetes never routes traffic to it.
  - Request id: ``X-Request-ID`` is accepted (when well formed) or generated, and returned.
  - Security headers on every response, including Cross-Origin-Resource-Policy.
  - One JSON object per log line. Logs never contain feature values, API keys or anything derived
    from the key configuration (no client names either); per-client counts live in the metrics.
  - Prometheus ``/metrics``: requests, latency, per-client requests and rate-limit refusals, model
    loaded, integrity failures and the distribution of returned scores (for the drift alert).
  - ``/ready``: 200 only when the service's model (or reference file) is loaded and verified.

Public load-failure reasons are short fixed strings - never paths or exception text - so nothing
about the host leaks through ``/health``, ``/ready`` or a 503.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import json
import logging
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, Counter, Gauge, Histogram, generate_latest

ALLOW_UNVERIFIED_ENV = "HC_ALLOW_UNVERIFIED_MODEL"
OPEN_PATHS = {"/health", "/ready", "/metrics"}
_REQUEST_ID_OK = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


# --------------------------------------------------------------------------------------------- logging
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        entry.update(getattr(record, "fields", {}))
        if record.exc_info:
            entry["error"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


logger = logging.getLogger("hc_serving")
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(JsonFormatter())
    logger.addHandler(_handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


def log_event(level: int, message: str, **fields: Any) -> None:
    logger.log(level, message, extra={"fields": fields})


# --------------------------------------------------------------------------------------------- metrics
def _metric(cls, name, doc, labels, **kw):
    """Reuse a collector that is already registered (several apps in one test process, reloads)."""
    existing = REGISTRY._names_to_collectors.get(name)  # noqa: SLF001 - the public API has no lookup
    return existing if existing is not None else cls(name, doc, labels, **kw)


REQUESTS = _metric(Counter, "hc_requests_total", "Requests by route and HTTP status", ["service", "route", "status"])
LATENCY = _metric(
    Histogram,
    "hc_request_seconds",
    "Request latency in seconds",
    ["service", "route"],
    buckets=(0.002, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)
CLIENT_REQUESTS = _metric(
    Counter, "hc_client_requests_total", "Authenticated requests by client", ["service", "client"]
)
RATE_LIMITED = _metric(Counter, "hc_rate_limited_total", "Requests refused by the rate limit", ["service", "client"])
UNAUTHORISED = _metric(Counter, "hc_unauthorised_total", "Requests refused for missing or bad credentials", ["service"])
MODEL_LOADED = _metric(Gauge, "hc_model_loaded", "1 when the service's verified model is loaded", ["service"])
MODEL_INTEGRITY = _metric(
    Counter,
    "hc_model_integrity_failures_total",
    "Model files refused at startup (missing or mismatching SHA-256 fingerprint)",
    ["service"],
)
SCORES = _metric(
    Histogram,
    "hc_score_value",
    "Distribution of returned probability-style scores (0-1)",
    ["service"],
    buckets=(0.02, 0.04, 0.06, 0.08, 0.1, 0.15, 0.2, 0.3, 0.5, 0.7, 0.9, 1.0),
)


def observe_score(service: str, value: float) -> None:
    """Record a returned 0-1 score so Prometheus can compare the live mean with the validated rate."""
    if 0.0 <= value <= 1.0:
        SCORES.labels(service).observe(value)


# --------------------------------------------------------------------------------------------- integrity
class ModelIntegrityError(RuntimeError):
    """The model file has no recorded fingerprint, or its SHA-256 does not match it."""


def sidecar_path(path: Path) -> Path:
    return path.with_name(path.name + ".sha256")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_sidecar(path: Path) -> Path:
    """Write ``<path>.sha256`` in sha256sum format (``<hex>  <file name>``)."""
    path = Path(path)
    side = sidecar_path(path)
    side.write_text(f"{file_sha256(path)}  {path.name}\n", encoding="utf-8")
    return side


def expected_sha256(path: Path) -> Optional[str]:
    side = sidecar_path(Path(path))
    if side.exists():
        text = side.read_text(encoding="utf-8").split()
        return text[0].strip().lower() if text else None
    return None


def read_verified_bytes(path: Path, service: str = "unknown") -> bytes:
    """Return the file's bytes only if their SHA-256 matches the sidecar fingerprint.

    The bytes that were hashed are the bytes that get deserialised, so the file cannot change
    between the check and the load.
    """
    path = Path(path)
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    expected = expected_sha256(path)
    if expected is None:
        if os.environ.get(ALLOW_UNVERIFIED_ENV) != "1":
            MODEL_INTEGRITY.labels(service).inc()
            raise ModelIntegrityError("no fingerprint for the model file (run scripts/fingerprint_bundles.py)")
        log_event(logging.WARNING, "model loaded WITHOUT fingerprint check (development override)", service=service)
    elif not hmac.compare_digest(actual, expected):
        MODEL_INTEGRITY.labels(service).inc()
        raise ModelIntegrityError("model fingerprint mismatch")
    return data


def load_verified_joblib(path: Path, service: str = "unknown") -> Any:
    """Open a joblib bundle only after its fingerprint has been verified."""
    import joblib

    data = read_verified_bytes(path, service=service)
    return joblib.load(io.BytesIO(data))  # nosec B301 - SHA-256 verified above


def public_reason(exc: Exception) -> str:
    """What /health, /ready and a 503 may say about a load failure - never paths or stack details."""
    if isinstance(exc, FileNotFoundError):
        return "model file not found"
    if isinstance(exc, ModelIntegrityError):
        if "mismatch" in str(exc):
            return "model fingerprint mismatch - file refused"
        return "no fingerprint for the model file - refused"
    return "model could not be loaded"


@dataclass
class ModelState:
    """Load status of the one model (or reference file) a service depends on."""

    service: str
    requires_model: bool = True
    loaded: bool = False
    error: Optional[str] = None
    details: dict = field(default_factory=dict)

    def load(self, loader: Callable[[], Any]) -> Any:
        """Run ``loader``; on failure keep the public reason, log the detail, and return None."""
        try:
            obj = loader()
        except Exception as exc:  # noqa: BLE001 - startup must report, not crash
            self.loaded, self.error = False, public_reason(exc)
            MODEL_LOADED.labels(self.service).set(0)
            log_event(logging.ERROR, "MODEL NOT LOADED", service=self.service, reason=self.error)
            return None
        self.loaded, self.error = True, None
        MODEL_LOADED.labels(self.service).set(1)
        log_event(logging.INFO, "model loaded", service=self.service)
        return obj

    def mark_formula_service(self) -> None:
        """For services that compute a published formula and load no model at all."""
        self.requires_model, self.loaded, self.error = False, True, None
        MODEL_LOADED.labels(self.service).set(1)

    def unavailable(self) -> JSONResponse:
        return JSONResponse({"detail": f"Model not loaded: {self.error}"}, status_code=503)


# --------------------------------------------------------------------------------------------- headers
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
}
_DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
    "frame-ancestors 'none'"
)


def _finish(response: Response, request_id: str, path: str) -> Response:
    for k, v in SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if path in ("/docs", "/redoc"):
        response.headers["Content-Security-Policy"] = _DOCS_CSP
    response.headers["X-Request-ID"] = request_id
    return response


# --------------------------------------------------------------------------------------------- install
def install_platform(app: FastAPI, state: ModelState) -> None:
    """Add the gateway middleware plus ``/ready`` and ``/metrics`` to ``app``."""
    service = state.service
    app.state.model_state = state
    app.state.service_name = service

    @app.middleware("http")
    async def gateway(request: Request, call_next):
        start = time.perf_counter()
        path = request.url.path
        incoming = request.headers.get("X-Request-ID", "")
        request_id = incoming if _REQUEST_ID_OK.match(incoming) else uuid.uuid4().hex
        request.state.request_id = request_id
        response = await call_next(request)
        route = getattr(request.scope.get("route"), "path", "unmatched")
        elapsed = time.perf_counter() - start
        REQUESTS.labels(service, route, str(response.status_code)).inc()
        LATENCY.labels(service, route).observe(elapsed)
        if response.status_code == 401:
            UNAUTHORISED.labels(service).inc()
        if path not in OPEN_PATHS:
            log_event(
                logging.INFO,
                "request",
                service=service,
                request_id=request_id,
                route=route,
                status=response.status_code,
                ms=round(elapsed * 1000, 3),
            )
        return _finish(response, request_id, path)

    @app.get("/ready", include_in_schema=False)
    def ready() -> JSONResponse:
        """Readiness: 200 only with a verified model, so no traffic reaches a pod that would answer 503."""
        if not state.loaded:
            return JSONResponse({"ready": False, "service": service, "reason": state.error}, status_code=503)
        return JSONResponse({"ready": True, "service": service, **state.details})

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def max_batch() -> int:
    return int(os.environ.get("HC_MAX_BATCH", "1000"))


def dump_fingerprinted(obj: Any, path: Path) -> Path:
    """joblib.dump ``obj`` to ``path`` and write its ``.sha256`` sidecar (notebook/fixture helper)."""
    import joblib

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(obj, path)
    write_sidecar(path)
    return path
