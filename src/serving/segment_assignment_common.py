"""
src/serving/segment_assignment_common.py

HYPER shared component: builds a real, deployable FastAPI segment-assignment
service from any of Mega Project 3's `notebook_0{2,3,4}_segment_model.joblib`
bundles (all three saved with the exact same shape:
{"kmeans", "scaler", "feature_names", "segment_labels", "k_chosen",
"random_seed", "winsorize_report" (optional)} -- see the persistence block
each of pipeline_mp3_nb02/03/04.py added near its own Section 14). Built
once, imported by every per-problem segment-assignment service in this
Mega Project -- not duplicated per problem, exactly mirroring
`src/serving/scoring_service_common.py`'s own pattern for Mega Project 1.

GENERALIZATION (2026-09-02, added while hardening Mega Project 4): Mega
Project 4's Notebook 02 (Installment Payment Behavior Detection) saves a
real clustering bundle with the same real shape but different real key
names -- {"kmeans", "scaler", "feature_cols", "pattern_labels", "k_chosen",
"silhouette_chosen"} -- and no winsorize step at all. Rather than duplicate
this whole module for a bundle that differs only in key spelling,
`load_bundle()` below fills in `feature_names = feature_cols` and
`segment_labels = pattern_labels` when the canonical keys are absent; the
`winsorize_report` fallback below already handles "no winsorization" for
any bundle, Mega Project 3's included (Notebook 02 there has none either).
Mega Project 3's own bundles, which already carry the canonical keys, are
completely unaffected.

Preprocessing here is DELIBERATELY IDENTICAL, field for field, to what each
notebook does before calling `kmeans.predict()`: winsorize (if the bundle
has real winsorize bounds -- Notebook 02 has none, Notebooks 03/04 do) using
the SAME real saved per-feature [lo, hi] bounds, then `scaler.transform()`
with the SAME real fitted `StandardScaler`, then `kmeans.predict()` with the
SAME real fitted model. Any divergence here would silently assign a segment
different from what the notebook that produced the model would assign --
the one bug class a serving layer must never introduce.

A REAL, DISCLOSED SCOPE BOUNDARY: this service takes the ALREADY-ENGINEERED
real feature vector as input (one field per name in the bundle's real
`feature_names` list), not raw multi-row transaction history
(bureau.csv / installments_payments.csv / credit_card_balance.csv rows).
Computing those real aggregate features from raw transaction history is
`src/features/risk_segmentation_features.py`'s job (`engineer_*_features()`),
run once per notebook over the whole real population -- reusable as a
feature-engineering step ahead of this service, not duplicated inside it.
This is the same "features already computed upstream" scope every service
in this suite assumes (Mega Project 1's own services take features like
`N_PREV_APPLICATIONS`, themselves an aggregate over `previous_application.csv`,
the same way).

HARDENING (2026-09-02): every service built by this factory now requires a
real `X-API-Key` header on `/schema` and `/score` (never `/health`) via
`serving.auth_common.require_auth` (X-API-Key or OAuth2/JWT Bearer -- 2026-09-08 hardening),
and `/score` now returns real,
per-request `distance_to_each_segment` transparency -- the real Euclidean
distance (in the same real fitted-`StandardScaler` space `kmeans.predict()`
itself scores in) from this request's real feature vector to every real
fitted cluster centroid, via `kmeans.transform()` -- not a fabricated
confidence score, the same real distances scikit-learn's own `predict()`
already compares internally to pick the assigned segment. See CHANGELOG.md
for the real gap this closes.
"""

from pathlib import Path
from typing import List, Optional

import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import Field, create_model

from serving.auth_common import add_token_route, require_auth
from serving.platform_common import ModelState, install_platform, load_verified_joblib, max_batch
from serving.rate_limit_common import DEFAULT_RATE_LIMIT, install_rate_limiting
from serving.scoring_service_common import check_finite, service_slug


def load_bundle(bundle_path: Path, service: str = "unknown") -> dict:
    """Load a segment bundle after verifying its SHA-256 fingerprint (see serving.platform_common)."""
    bundle_path = Path(bundle_path)
    if not bundle_path.exists():
        raise FileNotFoundError(
            "Segment model bundle not found. Run the notebook that fits and saves this bundle, then "
            "scripts/fingerprint_bundles.py, before starting this service."
        )
    bundle = load_verified_joblib(bundle_path, service=service)
    # Real backward-compatible key aliases for a bundle saved under different
    # real key names (Mega Project 4's Notebook 02) -- see module docstring's
    # 2026-09-02 GENERALIZATION note. A bundle that already carries the
    # canonical keys (Mega Project 3's) is never touched here.
    bundle.setdefault("feature_names", bundle.get("feature_cols"))
    bundle.setdefault("segment_labels", bundle.get("pattern_labels"))
    return bundle


def build_request_model(model_name: str, feature_names: list[str]):
    """Dynamic Pydantic model, one required field per real feature the fitted
    clustering model actually consumes -- so validation errors name the exact
    real field that's wrong, rather than accepting an untyped blob."""
    fields = {f: (float, Field(...)) for f in feature_names}
    return create_model(f"{model_name}SegmentRequest", **fields)


def assign_segment(bundle: dict, payload: dict) -> tuple[str, int]:
    """Real assignment: winsorize (if bounds were saved) -> scale -> predict,
    identical to the notebook that trained this bundle. Raises ValueError on
    a malformed payload rather than silently returning a default segment."""
    feature_names = bundle["feature_names"]
    scaler = bundle["scaler"]
    kmeans = bundle["kmeans"]
    segment_labels = bundle["segment_labels"]
    winsorize_report = bundle.get("winsorize_report") or {}

    x = np.array([[float(payload[f]) for f in feature_names]], dtype=float)
    for j, f in enumerate(feature_names):
        bounds = winsorize_report.get(f)
        if bounds:
            x[0, j] = float(np.clip(x[0, j], bounds["lo"], bounds["hi"]))
    x_scaled = scaler.transform(x)
    label_idx = int(kmeans.predict(x_scaled)[0])
    return segment_labels[label_idx], label_idx


def _distance_to_each_segment(bundle: dict, payload: dict) -> list[dict]:
    """Real Euclidean distance (scaled space) from this real request to every real
    fitted cluster centroid, via kmeans.transform() -- the same real distances
    kmeans.predict() itself compares internally to assign the nearest segment.
    Sorted nearest-first so the assigned segment is always first."""
    feature_names = bundle["feature_names"]
    scaler = bundle["scaler"]
    kmeans = bundle["kmeans"]
    segment_labels = bundle["segment_labels"]
    winsorize_report = bundle.get("winsorize_report") or {}

    x = np.array([[float(payload[f]) for f in feature_names]], dtype=float)
    for j, f in enumerate(feature_names):
        bounds = winsorize_report.get(f)
        if bounds:
            x[0, j] = float(np.clip(x[0, j], bounds["lo"], bounds["hi"]))
    x_scaled = scaler.transform(x)
    real_distances = kmeans.transform(x_scaled)[0]
    rows = [{"segment": segment_labels[i], "distance": float(d)} for i, d in enumerate(real_distances)]
    rows.sort(key=lambda r: r["distance"])
    return rows


def build_segment_app(
    bundle_path: Path,
    title: str,
    description: str,
    segment_field_name: str,
    history_flag_note: str,
    service_name: Optional[str] = None,
) -> FastAPI:
    """Returns a real, runnable FastAPI app. The clustering bundle is verified (SHA-256) and loaded
    once at startup; if it is missing or refused the app starts degraded (/ready 503, scoring 503)."""
    service = service_name or service_slug(title)
    state = ModelState(service=service)
    bundle = state.load(lambda: load_bundle(Path(bundle_path), service=service)) or {}
    feature_names = bundle.get("feature_names") or []
    segment_labels = bundle.get("segment_labels") or []
    k_chosen = bundle.get("k_chosen")
    has_winsorize = bool(bundle.get("winsorize_report"))
    state.details = {"k_chosen": k_chosen}

    RequestModel = build_request_model(title.replace(" ", ""), feature_names)
    BatchRequest = create_model(
        f"{title.replace(' ', '')}SegmentBatchRequest",
        records=(List[RequestModel], Field(..., min_length=1)),  # type: ignore[valid-type]
    )

    app = FastAPI(title=title, description=description, version="1.1.0")
    install_platform(app, state)
    limiter = install_rate_limiting(app)  # per-client rate limiting with Retry-After
    add_token_route(app, limiter=limiter)  # POST /token -- OAuth2/JWT

    def _require_loaded() -> None:
        if not state.loaded:
            raise HTTPException(status_code=503, detail=f"Model not loaded: {state.error}")

    def _assign(payload: dict) -> tuple:
        _require_loaded()
        check_finite(payload)
        try:
            return assign_segment(bundle, payload)
        except Exception:
            raise HTTPException(status_code=422, detail="Segment assignment failed: the record could not be assigned.")

    @app.get("/health")
    def health():
        return {
            "status": "ok" if state.loaded else "degraded",
            "model_loaded": state.loaded,
            "model_load_error": state.error,
            "k_chosen": k_chosen,
            "n_features": len(feature_names),
            "winsorization_applied": has_winsorize,
            "note": history_flag_note,
        }

    @app.get("/schema", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def schema(request: Request):
        _require_loaded()
        return {
            "feature_names": feature_names,
            "segment_labels": segment_labels,
            "k_chosen": k_chosen,
            "winsorize_bounds": bundle.get("winsorize_report"),
            "max_batch": max_batch(),
        }

    @app.post("/score", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def score(request: Request, body: RequestModel):  # type: ignore[valid-type]
        payload = body.model_dump()
        segment, idx = _assign(payload)
        distances = _distance_to_each_segment(bundle, payload)
        return {
            segment_field_name: segment,
            "segment_index": idx,
            "k_chosen": k_chosen,
            "distance_to_each_segment": distances,
            "request_id": request.state.request_id,
        }

    @app.post("/score/batch", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def score_batch(request: Request, body: BatchRequest):  # type: ignore[valid-type]
        records = body.records
        if len(records) > max_batch():
            raise HTTPException(status_code=413, detail=f"batch larger than {max_batch()} records")
        out = []
        for r in records:
            segment, idx = _assign(r.model_dump())
            out.append({segment_field_name: segment, "segment_index": idx})
        return {"k_chosen": k_chosen, "n_records": len(out), "results": out}

    return app
