"""
Problem 1 — Data-Driven Risk Tier Construction — real deployable FastAPI service.

Wraps Notebook 01's real, already-computed tier boundaries
(`decision_engine/artifacts/notebook_01_summary.json` ->
`tiering_config.tier_bin_edges`) -- the exact real CART-derived thresholds
Notebook 01's own `pd.cut(PD_ARRAY, bins=TIER_BIN_EDGES, ...)` call produces.
This service does NOT retrain the decision tree; it applies the SAME real,
already-fitted boundaries to a new real PD value, identically to how
Notebook 01 assigns a tier to its own scored population.

PD itself is a real input to this endpoint -- chain Mega Project 1's real
`credit_default_scoring_service` output into this service for a fully real,
end-to-end PD -> risk-tier pipeline.

Run locally:
    uvicorn risk_tier_assignment_service:app --host 0.0.0.0 --port 8007

Endpoints:
    GET  /health   -- liveness + how many real tiers are loaded
    GET  /schema   -- the real tier boundaries this service applies
    POST /score    -- {"PD": float} -> {"risk_tier": str, "tier_index": int}
"""

import json
import os
import sys
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

THIS_DIR = Path(__file__).resolve().parent
MP3_DIR = THIS_DIR.parent
SUITE_ROOT = MP3_DIR.parent
sys.path.insert(0, str(SUITE_ROOT / "src"))
from serving.auth_common import add_token_route, require_auth
from serving.platform_common import ModelState, install_platform  # noqa: E402
from serving.rate_limit_common import DEFAULT_RATE_LIMIT, install_rate_limiting

SUMMARY_PATH = Path(
    os.environ.get(
        "NB01_SUMMARY_PATH",
        str(MP3_DIR / "decision_engine" / "artifacts" / "notebook_01_summary.json"),
    )
)


def _load_tier_edges() -> list:
    """Notebook 01's saved CART tier boundaries (a JSON reference file, not executable code)."""
    with open(SUMMARY_PATH) as f:
        summary = json.load(f)
    raw = summary["tiering_config"]["tier_bin_edges"]
    return [
        (float("-inf") if i == 0 and e is None else (float("inf") if i == len(raw) - 1 and e is None else e))
        for i, e in enumerate(raw)
    ]


_state = ModelState(service="mp3-risk-tier")
TIER_BIN_EDGES = _state.load(_load_tier_edges) or [float("-inf"), float("inf")]
N_TIERS = len(TIER_BIN_EDGES) - 1
TIER_LABELS = [f"Tier {i + 1}" for i in range(N_TIERS)]


def _assign_tier(pd_value: float) -> tuple[str, int]:
    """Identical semantics to `pd.cut(..., bins=TIER_BIN_EDGES, include_lowest=True)`:
    right-closed intervals, i.e. tier i covers (edge[i], edge[i+1]], except the
    first interval also includes its left edge."""
    for i in range(N_TIERS):
        lo, hi = TIER_BIN_EDGES[i], TIER_BIN_EDGES[i + 1]
        if (i == 0 and lo <= pd_value <= hi) or (i > 0 and lo < pd_value <= hi):
            return TIER_LABELS[i], i
    raise ValueError(
        f"Real PD {pd_value} falls outside every real tier boundary "
        f"{TIER_BIN_EDGES} -- this should be unreachable for a PD in [0, 1]."
    )


class RiskTierRequest(BaseModel):
    PD: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Real probability of default (0-1) -- from " "Mega Project 1's real champion model.",
    )


app = FastAPI(
    title="Home Credit — Data-Driven Risk Tier Assignment (Problem 1)",
    description="Real tier assignment using Notebook 01's real, CART-derived tier boundaries.",
    version="1.1.0",
)
install_platform(app, _state)
limiter = install_rate_limiting(app)  # per-client rate limiting with Retry-After
add_token_route(app, limiter=limiter)  # real POST /token -- OAuth2/JWT (2026-09-08 hardening)


@app.get("/health")
def health():
    return {
        "status": "ok" if _state.loaded else "degraded",
        "model_loaded": _state.loaded,
        "model_load_error": _state.error,
        "n_real_tiers": N_TIERS if _state.loaded else 0,
    }


@app.get("/schema", dependencies=[Depends(require_auth)])
@limiter.limit(DEFAULT_RATE_LIMIT)
def schema(request: Request):
    if not _state.loaded:
        raise HTTPException(status_code=503, detail=f"Model not loaded: {_state.error}")
    return {
        "tier_labels": TIER_LABELS,
        "tier_bin_edges": [None if not (-1e300 < e < 1e300) else e for e in TIER_BIN_EDGES],
    }


@app.post("/score", dependencies=[Depends(require_auth)])
@limiter.limit(DEFAULT_RATE_LIMIT)
def score(request: Request, body: RiskTierRequest):
    if not _state.loaded:
        raise HTTPException(status_code=503, detail=f"Model not loaded: {_state.error}")
    try:
        tier, idx = _assign_tier(body.PD)
    except Exception:
        raise HTTPException(status_code=422, detail="Tier assignment failed: the record could not be assigned.")
    return {"risk_tier": tier, "tier_index": idx, "n_real_tiers": N_TIERS}
