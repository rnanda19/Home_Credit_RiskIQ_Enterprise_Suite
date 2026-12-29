"""
src/serving/scoring_service_common.py

HYPER shared component: builds a real, deployable FastAPI scoring service from
any of this suite's joblib model bundles that follow the shared contract
{"model", "ordinal_encoder", "imputer", "feature_cols", "numeric_features",
"categorical_features", "champion_name"} (Mega Project 1's Notebooks 01 and
02 both save this exact shape -- see pipeline_body.py / pipeline_nb02.py's
own final joblib.dump call). Built once, imported by every per-problem
scoring service in this suite -- not duplicated per problem.

GENERALIZATION (2026-09-02, added while hardening Mega Project 4): Mega
Project 4's Notebooks 01/03/04 save a simpler, real, all-numeric-feature
bundle -- {"model", "imputer", "feature_cols", "champion_name", "cv_results",
"holdout_metrics"} -- with no ordinal_encoder and no separate numeric/
categorical split, because those notebooks' own real feature space (real
installment-payment behavioral aggregates) has no categorical columns.
Rather than duplicate this whole module a second time for a bundle that
differs only in "has no categoricals," `load_bundle()` below fills in
`numeric_features = feature_cols`, `categorical_features = []`, and
`ordinal_encoder = None` when those keys are absent -- every existing bundle
that DOES carry them (Mega Project 1's) is completely unaffected, since the
fallback only triggers on a missing key.

Preprocessing here is DELIBERATELY IDENTICAL, field for field, to what each
notebook does at scoring time (categorical missing values filled with the
literal string "Missing" before ordinal-encoding, in the exact same order the
notebook trained on) -- any divergence here would silently score requests
differently than the notebook that produced the model, which is the one bug
class a serving layer must never introduce.

NOTE: deliberately NOT using `from __future__ import annotations` here. With
postponed evaluation, FastAPI resolves a route's parameter annotation by
looking the name up in the function's __globals__ at request time -- but
build_scoring_app()'s RequestModel is a class created dynamically INSIDE this
function (a local, not a module global), so that lookup fails silently and
FastAPI falls back to treating `request` as a query parameter instead of a
JSON body (reproduced and confirmed via a real 422 "field required: query.
request" error before this was found and fixed). Keeping real annotation
objects (not strings) here sidesteps that lookup entirely -- the same reason
AdverseActionRequest below (2026-09-08) is also a real, non-string annotation.

HARDENING (2026-09-02): every service built by this factory now requires a
real `X-API-Key` header on `/schema` and `/score` (never `/health`, so
liveness probes stay unauthenticated) via
`serving.auth_common.require_auth` (X-API-Key or OAuth2/JWT Bearer -- 2026-09-08 hardening),
and `/score` now returns a real, per-request `top_reasons` explanation via
`serving.explainability_common.top_reason_codes` -- the exact real change in
predicted probability from resetting each real feature that differs from its
own real baseline (None -- the same value this module's own preprocessing
already imputes/encodes as "missing", so no new baseline convention is
invented). See CHANGELOG.md for the real gap this closes.

ADVERSE ACTION (2026-09-08): every service built by this factory now also
exposes a real `POST /adverse-action-notice` endpoint that turns the same
real `top_reason_codes` explanation into an ECOA/Reg B-style "statement of
specific reasons," with sex/marital-status/age and known fair-lending-proxy
features (social-circle default history, coarse geography) structurally
excluded from the customer-facing reason list -- see
serving.adverse_action_common for the full real design and disclosed scope.
`adverse_direction` is derived once, generically, from `score_label` alone
(HYPER: no per-service hardcoding) so this works correctly whether the
underlying score is a default-probability-style risk score (rises with a bad
outcome) or an approval-probability-style score (falls with a bad outcome).
"""

import math
import re
from pathlib import Path
from typing import List, Optional

import numpy as np
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import Field, create_model

from serving.adverse_action_common import render_adverse_action_notice
from serving.auth_common import add_token_route, require_auth
from serving.explainability_common import top_reason_codes
from serving.platform_common import ModelState, install_platform, load_verified_joblib, max_batch, observe_score
from serving.rate_limit_common import DEFAULT_RATE_LIMIT, install_rate_limiting


def service_slug(title: str) -> str:
    """A metrics-friendly service name derived from a service title."""
    return re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:60] or "service"


def load_bundle(bundle_path: Path, service: str = "unknown") -> dict:
    """Load a scoring bundle after verifying its SHA-256 fingerprint (see serving.platform_common)."""
    bundle_path = Path(bundle_path)
    if not bundle_path.exists():
        raise FileNotFoundError(
            "Model bundle not found. Run the notebook that trains and saves this bundle, then "
            "scripts/fingerprint_bundles.py, before starting this service."
        )
    bundle = load_verified_joblib(bundle_path, service=service)
    # Real backward-compatible default for bundles with no categorical
    # features at all (Mega Project 4's Notebooks 01/03/04) -- see module
    # docstring's 2026-09-02 GENERALIZATION note. A bundle that already
    # carries these real keys (Mega Project 1's) is never touched here.
    bundle.setdefault("numeric_features", list(bundle["feature_cols"]))
    bundle.setdefault("categorical_features", [])
    bundle.setdefault("ordinal_encoder", None)
    return bundle


def build_request_model(model_name: str, numeric_features: list[str], categorical_features: list[str]):
    """Dynamic Pydantic model, one Optional field per real feature the trained model
    actually consumes (mirrors the AMEX platform's severity_scoring_service.py pattern
    for a large, model-specific feature set) -- so validation errors name the exact
    real field that's wrong, rather than accepting an untyped blob."""
    fields = {f: (Optional[float], Field(default=None)) for f in numeric_features}
    fields.update({f: (Optional[str], Field(default=None)) for f in categorical_features})
    return create_model(f"{model_name}ScoringRequest", **fields)


def score_many(bundle: dict, payloads: list) -> np.ndarray:
    """Score several records in ONE DataFrame and ONE predict_proba call (WARP: vectorised).

    Preprocessing is identical, row for row, to the notebook that trained this bundle (categorical
    missing values -> "Missing", numeric -> float32, then the saved encoder and imputer), so each
    row's probability equals what scoring it alone gives. Returns probabilities clipped to [0, 1]."""
    numeric_features = bundle["numeric_features"]
    categorical_features = bundle["categorical_features"]
    feature_cols = bundle["feature_cols"]
    ord_enc = bundle["ordinal_encoder"]
    imputer = bundle["imputer"]
    model = bundle["model"]

    import pandas as pd

    pdf = pd.DataFrame([{c: p.get(c) for c in feature_cols} for p in payloads], columns=feature_cols)
    if categorical_features:
        pdf[categorical_features] = pdf[categorical_features].astype(object).fillna("Missing").astype(str)
    if numeric_features:
        pdf[numeric_features] = pdf[numeric_features].astype("float32")

    X = pdf[feature_cols].copy()
    if categorical_features:
        X[categorical_features] = ord_enc.transform(pdf[categorical_features].astype(str))
    X[numeric_features] = imputer.transform(pdf[numeric_features])

    proba = model.predict_proba(X)[:, 1]
    return np.clip(np.asarray(proba, dtype=float), 0.0, 1.0)


def score_one(bundle: dict, payload: dict) -> float:
    """Real scoring of one record: identical preprocessing to the notebook that trained this bundle
    (see score_many). Raises on a malformed payload rather than silently returning a default score."""
    return float(score_many(bundle, [payload])[0])


def check_finite(payload: dict) -> None:
    """Reject NaN/inf numeric inputs (JSON allows NaN and Infinity tokens)."""
    bad = [k for k, v in payload.items() if isinstance(v, float) and not math.isfinite(v)]
    if bad:
        raise HTTPException(status_code=422, detail=f"non-finite values for: {bad}")


def build_scoring_app(
    bundle_path: Path,
    title: str,
    description: str,
    score_label: str = "probability",
    service_name: Optional[str] = None,
) -> FastAPI:
    """Returns a real, runnable FastAPI app. The model bundle is verified (SHA-256) and loaded once
    at startup. If it is missing or refused, the app still starts but reports itself degraded:
    /ready answers 503 and every scoring endpoint answers 503 with a short public reason."""
    service = service_name or service_slug(title)
    state = ModelState(service=service)
    bundle = state.load(lambda: load_bundle(Path(bundle_path), service=service)) or {}
    numeric_features = bundle.get("numeric_features", [])
    categorical_features = bundle.get("categorical_features", [])
    champion_name = bundle.get("champion_name", "unknown") if bundle else "not loaded"
    state.details = {"champion_model": champion_name}

    RequestModel = build_request_model(title.replace(" ", ""), numeric_features, categorical_features)
    BatchRequest = create_model(
        f"{title.replace(' ', '')}BatchRequest",
        records=(List[RequestModel], Field(..., min_length=1)),  # type: ignore[valid-type]
    )
    # Same real feature fields as RequestModel, plus a caller-supplied
    # decision threshold -- this factory makes no accept/reject decision of
    # its own (see loan_approval_scoring_service.py's docstring), so the
    # threshold that defines "adverse" has to come from the caller.
    AdverseActionRequest = create_model(
        f"{title.replace(' ', '')}AdverseActionRequest",
        threshold=(
            float,
            Field(
                ...,
                description="Caller-supplied decision threshold on the model's score.",
            ),
        ),
        __base__=RequestModel,
    )
    # HYPER: derived from score_label alone so every factory-built service
    # gets a correct adverse-direction without per-service hardcoding. A
    # default-probability/risk/capital-requirement style score rises with a
    # worse outcome ("positive"); an approval-probability style score falls
    # with a worse outcome ("negative"). See adverse_action_common.py.
    adverse_direction = "negative" if "approval" in score_label.lower() else "positive"

    app = FastAPI(title=title, description=description, version="1.1.0")
    install_platform(app, state)
    limiter = install_rate_limiting(app)  # per-client rate limiting with Retry-After
    add_token_route(app, limiter=limiter)  # POST /token -- OAuth2/JWT

    def _score(payload: dict) -> float:
        if not state.loaded:
            raise HTTPException(status_code=503, detail=f"Model not loaded: {state.error}")
        check_finite(payload)
        try:
            proba = score_one(bundle, payload)
        except Exception:
            raise HTTPException(status_code=422, detail="Scoring failed: the record could not be scored.")
        observe_score(service, proba)
        return proba

    @app.get("/health")
    def health():
        return {
            "status": "ok" if state.loaded else "degraded",
            "model_loaded": state.loaded,
            "model_load_error": state.error,
            "champion_model": champion_name,
            "n_numeric_features": len(numeric_features),
            "n_categorical_features": len(categorical_features),
        }

    @app.get("/schema", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def schema(request: Request):
        if not state.loaded:
            raise HTTPException(status_code=503, detail=f"Model not loaded: {state.error}")
        return {
            "numeric_features": numeric_features,
            "categorical_features": categorical_features,
            "champion_model": champion_name,
            "max_batch": max_batch(),
        }

    @app.post("/score", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def score(request: Request, body: RequestModel):  # type: ignore[valid-type]
        payload = body.model_dump()
        proba = _score(payload)
        baseline_payload = {f: None for f in numeric_features + categorical_features}
        top_reasons = top_reason_codes(
            predict_fn=lambda p: score_one(bundle, p),
            raw_payload=payload,
            baseline_payload=baseline_payload,
            predict_many=lambda ps: score_many(bundle, ps),
        )
        return {
            score_label: proba,
            "champion_model": champion_name,
            "top_reasons": top_reasons,
            "request_id": request.state.request_id,
        }

    @app.post("/score/batch", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def score_batch(request: Request, body: BatchRequest):  # type: ignore[valid-type]
        records = body.records
        if len(records) > max_batch():
            raise HTTPException(status_code=413, detail=f"batch larger than {max_batch()} records")
        if not state.loaded:
            raise HTTPException(status_code=503, detail=f"Model not loaded: {state.error}")
        payloads = [r.model_dump() for r in records]
        for pl in payloads:
            check_finite(pl)
        try:
            probas = score_many(bundle, payloads)
        except Exception:
            raise HTTPException(status_code=422, detail="Scoring failed: the batch could not be scored.")
        for v in probas:
            observe_score(service, float(v))
        out = [{score_label: float(v)} for v in probas]
        return {"champion_model": champion_name, "n_records": len(out), "results": out}

    @app.post("/adverse-action-notice", dependencies=[Depends(require_auth)])
    @limiter.limit(DEFAULT_RATE_LIMIT)
    def adverse_action_notice(request: Request, body: AdverseActionRequest):  # type: ignore[valid-type]
        payload = body.model_dump(exclude={"threshold"})
        proba = _score(payload)
        baseline_payload = {f: None for f in numeric_features + categorical_features}
        # A wider candidate pool than /score's default (n=3) -- some of the
        # highest-magnitude real factors may be structurally suppressed
        # (protected-basis/fair-lending-proxy) before max_reasons is applied.
        top_reasons = top_reason_codes(
            predict_fn=lambda p: score_one(bundle, p),
            raw_payload=payload,
            baseline_payload=baseline_payload,
            n=max(12, len(payload)),
            predict_many=lambda ps: score_many(bundle, ps),
        )
        notice = render_adverse_action_notice(
            top_reasons,
            score=proba,
            threshold=body.threshold,
            adverse_direction=adverse_direction,
        )
        return {"champion_model": champion_name, **notice}

    return app
