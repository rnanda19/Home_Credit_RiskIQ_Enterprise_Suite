"""Security and production controls shared by all 15 scoring services (src/serving/platform_common.py and friends).

The model-backed services are exercised with synthetic fixture bundles (the real bundles are git-ignored notebook
outputs); the controls under test do not depend on which model is loaded.
"""

from __future__ import annotations

import importlib.util
import inspect
import json
import logging
import math
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from serving import auth_common
from serving.platform_common import dump_fingerprinted, write_sidecar
from serving.scoring_service_common import build_scoring_app, score_many, score_one
from serving.segment_assignment_common import build_segment_app

ROOT = Path(__file__).resolve().parents[1]
ROW = {"ci_fixture_feature_1": 1.0, "ci_fixture_feature_2": 2.0}


def _app(path, **kw):
    return build_scoring_app(path, title="Security Test", description="t", score_label="probability_of_default", **kw)


def test_verified_bundle_loads_and_is_ready(fixture_bundle, keyed_env):
    c = TestClient(_app(fixture_bundle))
    assert c.get("/ready").status_code == 200
    r = c.post("/score", json=ROW, headers=keyed_env)
    assert r.status_code == 200 and 0.0 <= r.json()["probability_of_default"] <= 1.0


def test_tampered_bundle_is_refused(fixture_bundle, keyed_env):
    with open(fixture_bundle, "ab") as f:
        f.write(b"tampered")
    c = TestClient(_app(fixture_bundle, service_name="tamper-test"))
    ready = c.get("/ready")
    assert ready.status_code == 503
    assert ready.json()["reason"] == "model fingerprint mismatch - file refused"
    assert c.get("/health").json()["status"] == "degraded"
    assert c.post("/score", json=ROW, headers=keyed_env).status_code == 503
    metrics = c.get("/metrics").text
    assert 'hc_model_integrity_failures_total{service="tamper-test"} 1.0' in metrics
    assert 'hc_model_loaded{service="tamper-test"} 0.0' in metrics


def test_bundle_without_fingerprint_is_refused_unless_overridden(fixture_bundle, keyed_env, monkeypatch):
    fixture_bundle.with_name(fixture_bundle.name + ".sha256").unlink()
    c = TestClient(_app(fixture_bundle))
    assert c.get("/ready").json()["reason"] == "no fingerprint for the model file - refused"
    monkeypatch.setenv("HC_ALLOW_UNVERIFIED_MODEL", "1")
    assert TestClient(_app(fixture_bundle)).get("/ready").status_code == 200


def test_missing_bundle_reason_is_public_and_leaks_no_path(tmp_path, keyed_env):
    c = TestClient(_app(tmp_path / "secret-folder" / "absent.joblib"))
    body = c.get("/ready").text + c.get("/health").text + c.post("/score", json=ROW, headers=keyed_env).text
    assert "model file not found" in body
    assert "secret-folder" not in body and str(tmp_path) not in body


def test_named_keys_and_rotation(fixture_bundle, keyed_env, monkeypatch):
    c = TestClient(_app(fixture_bundle))
    assert c.post("/score", json=ROW, headers={"X-API-Key": "pytest-key-alpha"}).status_code == 200
    assert c.post("/score", json=ROW, headers={"X-API-Key": "pytest-key-beta"}).status_code == 200
    assert c.post("/score", json=ROW, headers={"X-API-Key": "wrong"}).status_code == 401
    assert c.post("/score", json=ROW).status_code == 401
    monkeypatch.setenv("HC_API_KEYS", "batch-job:pytest-key-beta")  # rotate analyst-ui out
    assert c.post("/score", json=ROW, headers={"X-API-Key": "pytest-key-alpha"}).status_code == 401
    assert c.post("/score", json=ROW, headers={"X-API-Key": "pytest-key-beta"}).status_code == 200


def test_key_comparison_is_constant_time_without_early_exit():
    src = inspect.getsource(auth_common.match_client)
    assert "compare_digest" in src
    assert "return name" not in src and "break" not in src


def test_rate_limit_is_per_client_with_retry_after(fixture_bundle, keyed_env, monkeypatch):
    import serving.rate_limit_common as rl

    monkeypatch.setattr(rl, "DEFAULT_RATE_LIMIT", "3/minute")
    import serving.scoring_service_common as ssc

    monkeypatch.setattr(ssc, "DEFAULT_RATE_LIMIT", "3/minute")
    c = TestClient(_app(fixture_bundle, service_name="rl-test"))
    codes = [c.post("/score", json=ROW, headers=keyed_env).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = c.post("/score", json=ROW, headers=keyed_env)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    # a different client has its own bucket
    assert c.post("/score", json=ROW, headers={"X-API-Key": "pytest-key-beta"}).status_code == 200
    assert 'hc_rate_limited_total{client="analyst-ui",service="rl-test"}' in c.get("/metrics").text


def test_request_id_and_security_headers(fixture_bundle, keyed_env):
    c = TestClient(_app(fixture_bundle))
    r = c.post("/score", json=ROW, headers={**keyed_env, "X-Request-ID": "abc-123"})
    assert r.headers["X-Request-ID"] == "abc-123" and r.json()["request_id"] == "abc-123"
    bad = c.get("/health", headers={"X-Request-ID": "<script>"})
    assert bad.headers["X-Request-ID"] != "<script>" and len(bad.headers["X-Request-ID"]) == 32
    for h, v in {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Cross-Origin-Resource-Policy": "same-origin",
        "Cache-Control": "no-store",
        "Referrer-Policy": "no-referrer",
    }.items():
        assert r.headers[h] == v


def test_logs_are_json_and_carry_no_features_keys_or_client(fixture_bundle, keyed_env, capsys):
    from serving.platform_common import logger

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(logger.handlers[0].formatter)
    logger.addHandler(stream)
    try:
        c = TestClient(_app(fixture_bundle))
        c.post("/score", json={"ci_fixture_feature_1": 98765.4321, "ci_fixture_feature_2": 2.0}, headers=keyed_env)
        c.post("/score", json=ROW, headers={"X-API-Key": "wrong-key-xyz"})
    finally:
        logger.removeHandler(stream)
    out = capsys.readouterr().out
    lines = [json.loads(ln) for ln in out.splitlines() if ln.startswith("{")]
    assert any(ln.get("message") == "request" for ln in lines)
    for forbidden in ("98765.4321", "pytest-key-alpha", "wrong-key-xyz", "analyst-ui"):
        assert forbidden not in out


def test_input_validation_and_batch_limit(fixture_bundle, keyed_env, monkeypatch):
    c = TestClient(_app(fixture_bundle))
    nan = c.post(
        "/score",
        content='{"ci_fixture_feature_1": NaN, "ci_fixture_feature_2": 1}',
        headers={**keyed_env, "Content-Type": "application/json"},
    )
    assert nan.status_code == 422
    assert c.post("/score", json={"ci_fixture_feature_1": "text"}, headers=keyed_env).status_code == 422
    monkeypatch.setenv("HC_MAX_BATCH", "2")
    assert c.post("/score/batch", json={"records": [ROW] * 3}, headers=keyed_env).status_code == 413
    ok = c.post("/score/batch", json={"records": [ROW, {"ci_fixture_feature_1": 5.0}]}, headers=keyed_env)
    assert ok.status_code == 200 and ok.json()["n_records"] == 2


def test_batch_and_vectorised_scoring_equal_single_scoring(fixture_bundle):
    from generate_ci_fixture_bundles import scoring_bundle
    from serving.explainability_common import top_reason_codes
    from serving.scoring_service_common import load_bundle

    bundle = load_bundle(fixture_bundle)
    rows = [ROW, {"ci_fixture_feature_1": None, "ci_fixture_feature_2": 7.5}, {"ci_fixture_feature_1": -3.0}]
    many = score_many(bundle, rows)
    assert [float(v) for v in many] == [score_one(bundle, r) for r in rows]  # bit-identical
    base = {f: None for f in bundle["numeric_features"]}
    loop = top_reason_codes(predict_fn=lambda p: score_one(bundle, p), raw_payload=ROW, baseline_payload=base)
    vec = top_reason_codes(
        predict_fn=lambda p: score_one(bundle, p),
        raw_payload=ROW,
        baseline_payload=base,
        predict_many=lambda ps: score_many(bundle, ps),
    )
    assert loop == vec
    assert scoring_bundle()["champion_name"].endswith("not a real trained model)")


def test_segment_factory_has_the_same_controls(tmp_path, keyed_env):
    from generate_ci_fixture_bundles import segment_bundle

    p = dump_fingerprinted(segment_bundle(), tmp_path / "seg.joblib")
    c = TestClient(
        build_segment_app(
            p,
            title="Seg",
            description="t",
            segment_field_name="segment",
            history_flag_note="n",
            service_name="seg-test",
        )
    )
    assert c.get("/ready").status_code == 200
    assert c.post("/score", json=ROW).status_code == 401
    r = c.post("/score", json=ROW, headers=keyed_env)
    assert r.status_code == 200 and r.headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert c.post("/score/batch", json={"records": [ROW, ROW]}, headers=keyed_env).json()["n_records"] == 2
    with open(p, "ab") as f:
        f.write(b"x")
    c2 = TestClient(
        build_segment_app(p, title="Seg2", description="t", segment_field_name="segment", history_flag_note="n")
    )
    assert c2.get("/ready").status_code == 503


def _load_service(svc, tmp_path, monkeypatch):
    """Import one real service module with its artifact pointed at a synthetic fixture."""
    from generate_ci_fixture_bundles import scoring_bundle, segment_bundle

    if svc["artifact"]:
        target = tmp_path / svc["artifact"]
        if svc["artifact"].endswith(".json"):
            target.write_text(json.dumps({"tiering_config": {"tier_bin_edges": [None, 0.3, 0.6, None]}}))
        else:
            seg = "segment" in svc["artifact"] or "kmeans" in svc["artifact"]
            dump_fingerprinted(segment_bundle() if seg else scoring_bundle(), target)
        monkeypatch.setenv(svc["artifact_env"], str(target))
    folder = ROOT / svc["mp"] / "services"
    monkeypatch.syspath_prepend(str(folder))
    spec = importlib.util.spec_from_file_location(f"svc_{svc['id'].replace('-', '_')}", folder / f"{svc['module']}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.app


from service_registry import SERVICES  # noqa: E402


@pytest.mark.parametrize("svc", SERVICES, ids=[s["id"] for s in SERVICES])
def test_every_service_enforces_the_controls(svc, tmp_path, keyed_env, monkeypatch):
    c = TestClient(_load_service(svc, tmp_path, monkeypatch))
    assert c.get("/health").status_code == 200
    ready = c.get("/ready")
    assert ready.status_code == 200 and ready.json()["service"] == svc["id"]
    assert c.post(svc["score_path"], json=svc["probe"]).status_code == 401
    r = c.post(svc["score_path"], json=svc["probe"], headers={**keyed_env, "X-Request-ID": "svc-test"})
    assert r.status_code == 200, r.text
    assert r.headers["X-Request-ID"] == "svc-test"
    assert r.headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert f'service="{svc["id"]}"' in c.get("/metrics").text
    for v in r.json().values():
        if isinstance(v, float):
            assert math.isfinite(v)


def test_sidecar_format_matches_sha256sum(tmp_path):
    p = tmp_path / "x.joblib"
    p.write_bytes(b"abc")
    side = write_sidecar(p)
    assert side.read_text() == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad  x.joblib\n"
