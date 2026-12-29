"""The suite's 15 deployable scoring services, in one place.

Every generated deployment file (root docker-compose.yml, the Kubernetes base, the Prometheus scrape
config) and the CI container matrix are derived from this list by ``scripts/generate_platform.py``,
so a port, image or module name can never drift between them. ``--check`` mode is run in CI.

``artifact`` is the file the service loads from its Mega Project's ``decision_engine/artifacts/``
folder (None for the three formula services). ``probe`` is a request the smoke and load tests send;
it works against the synthetic CI fixture bundles (two features ``ci_fixture_feature_1/2``) and,
for the formula services, against the published formulas.
"""

from __future__ import annotations

from typing import Optional, TypedDict


class Service(TypedDict):
    id: str  # short id used in metrics, Kubernetes names and the CI matrix
    compose_name: str  # service name inside the Mega Project's own docker/ compose files (nginx.conf uses it)
    artifact_env: Optional[str]  # environment variable that points the service at its artifact
    mp: str  # Mega Project folder
    image: str  # container image built from that Mega Project's docker/Dockerfile
    module: str  # uvicorn module in <mp>/services/
    port: int
    artifact: Optional[str]
    score_path: str
    probe: dict


_FIXTURE = {"ci_fixture_feature_1": 1.0, "ci_fixture_feature_2": 2.0}
MP1 = "01_mega_project_1_underwriting_approval"
MP2 = "02_mega_project_2_regulatory_capital"
MP3 = "03_mega_project_3_risk_segmentation"
MP4 = "04_mega_project_4_delinquency_prevention"
MP5 = "05_mega_project_5_liquidity_cashflow"
_CAPITAL = {
    "PD": 0.05,
    "AMT_CREDIT": 250000.0,
    "NAME_CONTRACT_TYPE": "Cash loans",
    "FLAG_OWN_REALTY": "Y",
    "FLAG_OWN_CAR": "N",
}

SERVICES: list[Service] = [
    {
        "id": "mp1-credit-default",
        "compose_name": "credit-default-prediction",
        "artifact_env": "NB01_BUNDLE_PATH",
        "mp": MP1,
        "image": "hc-mp1-underwriting",
        "module": "credit_default_scoring_service",
        "port": 8001,
        "artifact": "notebook_01_champion_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp1-loan-approval",
        "compose_name": "loan-application-approval",
        "artifact_env": "NB02_BUNDLE_PATH",
        "mp": MP1,
        "image": "hc-mp1-underwriting",
        "module": "loan_approval_scoring_service",
        "port": 8002,
        "artifact": "notebook_02_champion_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp1-credit-score",
        "compose_name": "credit-score-estimation",
        "artifact_env": "NB01_BUNDLE_PATH",
        "mp": MP1,
        "image": "hc-mp1-underwriting",
        "module": "credit_score_service",
        "port": 8003,
        "artifact": "notebook_01_champion_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp1-repayment-capacity",
        "compose_name": "repayment-capacity-analysis",
        "artifact_env": None,
        "mp": MP1,
        "image": "hc-mp1-underwriting",
        "module": "repayment_capacity_service",
        "port": 8004,
        "artifact": None,
        "score_path": "/score",
        "probe": {"AMT_INCOME_TOTAL": 202500.0, "AMT_ANNUITY": 24700.5, "AMT_CREDIT": 406597.5},
    },
    {
        "id": "mp2-capital-requirement",
        "compose_name": "capital-requirement",
        "artifact_env": None,
        "mp": MP2,
        "image": "hc-mp2-capital",
        "module": "capital_requirement_service",
        "port": 8005,
        "artifact": None,
        "score_path": "/score",
        "probe": _CAPITAL,
    },
    {
        "id": "mp2-stress-testing",
        "compose_name": "macro-stress-testing",
        "artifact_env": None,
        "mp": MP2,
        "image": "hc-mp2-capital",
        "module": "stress_testing_service",
        "port": 8006,
        "artifact": None,
        "score_path": "/score/Adverse",
        "probe": _CAPITAL,
    },
    {
        "id": "mp3-risk-tier",
        "compose_name": "risk-tier-assignment",
        "artifact_env": "NB01_SUMMARY_PATH",
        "mp": MP3,
        "image": "hc-mp3-segmentation",
        "module": "risk_tier_assignment_service",
        "port": 8007,
        "artifact": "notebook_01_summary.json",
        "score_path": "/score",
        "probe": {"PD": 0.12},
    },
    {
        "id": "mp3-bureau-segment",
        "compose_name": "bureau-segment-assignment",
        "artifact_env": "NB02_SEGMENT_MODEL_PATH",
        "mp": MP3,
        "image": "hc-mp3-segmentation",
        "module": "bureau_segment_assignment_service",
        "port": 8008,
        "artifact": "notebook_02_segment_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp3-repayment-segment",
        "compose_name": "repayment-segment-assignment",
        "artifact_env": "NB03_SEGMENT_MODEL_PATH",
        "mp": MP3,
        "image": "hc-mp3-segmentation",
        "module": "repayment_segment_assignment_service",
        "port": 8009,
        "artifact": "notebook_03_segment_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp3-utilization-segment",
        "compose_name": "utilization-segment-assignment",
        "artifact_env": "NB04_SEGMENT_MODEL_PATH",
        "mp": MP3,
        "image": "hc-mp3-segmentation",
        "module": "utilization_segment_assignment_service",
        "port": 8010,
        "artifact": "notebook_04_segment_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp4-early-delinquency",
        "compose_name": "early-delinquency-scoring",
        "artifact_env": "NB01_BUNDLE_PATH",
        "mp": MP4,
        "image": "hc-mp4-delinquency",
        "module": "early_delinquency_scoring_service",
        "port": 8011,
        "artifact": "notebook_01_champion_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp4-payment-pattern",
        "compose_name": "payment-pattern-assignment",
        "artifact_env": "NB02_KMEANS_MODEL_PATH",
        "mp": MP4,
        "image": "hc-mp4-delinquency",
        "module": "payment_pattern_assignment_service",
        "port": 8012,
        "artifact": "notebook_02_kmeans_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp4-revolving-distress",
        "compose_name": "revolving-distress-scoring",
        "artifact_env": "NB03_BUNDLE_PATH",
        "mp": MP4,
        "image": "hc-mp4-delinquency",
        "module": "revolving_distress_scoring_service",
        "port": 8013,
        "artifact": "notebook_03_champion_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp4-pos-cash-trajectory",
        "compose_name": "pos-cash-trajectory-scoring",
        "artifact_env": "NB04_BUNDLE_PATH",
        "mp": MP4,
        "image": "hc-mp4-delinquency",
        "module": "pos_cash_trajectory_scoring_service",
        "port": 8014,
        "artifact": "notebook_04_champion_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
    {
        "id": "mp5-prepayment-segment",
        "compose_name": "prepayment-segment-assignment",
        "artifact_env": "NB04_SEGMENT_MODEL_PATH",
        "mp": MP5,
        "image": "hc-mp5-liquidity",
        "module": "prepayment_segment_assignment_service",
        "port": 8015,
        "artifact": "notebook_04_segment_model.joblib",
        "score_path": "/score",
        "probe": _FIXTURE,
    },
]

IMAGES = {
    "hc-mp1-underwriting": MP1,
    "hc-mp2-capital": MP2,
    "hc-mp3-segmentation": MP3,
    "hc-mp4-delinquency": MP4,
    "hc-mp5-liquidity": MP5,
}


def by_id(service_id: str) -> Service:
    for s in SERVICES:
        if s["id"] == service_id:
            return s
    raise KeyError(service_id)
