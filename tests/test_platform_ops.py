"""Generated deployment files, site, registry, pipeline and agent tools stay consistent with the saved results."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

from results_feed import results  # noqa: E402
from service_registry import IMAGES, SERVICES  # noqa: E402


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)


def test_generated_platform_files_are_current():
    r = _run("scripts/generate_platform.py", "--check")
    assert r.returncode == 0, r.stdout + r.stderr


def test_site_and_readme_match_saved_results():
    r = _run("scripts/build_site.py", "--check")
    assert r.returncode == 0, r.stdout + r.stderr
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    res = results()
    assert f"**{res['n_recommended']} / {res['n_problems']}**" in readme
    assert f"**{res['mp1_credit_default_auc']:.4f}**" in readme


def test_saved_results_have_the_expected_shape():
    res = results()
    assert res["n_problems"] == len(res["problems"]) == 25
    assert sum(p["recommended"] for p in res["problems"]) == res["n_recommended"]
    assert [p["title"] for p in res["problems"] if not p["recommended"]] == [
        "Problem 3 - Repayment Behavior Segmentation"
    ]
    assert sum(m["annual_benefit_usd"] for m in res["mega_projects"]) == pytest.approx(res["annual_benefit_usd"])


def test_registry_is_consistent():
    assert len(SERVICES) == 15
    assert len({s["id"] for s in SERVICES}) == len({s["port"] for s in SERVICES}) == 15
    for s in SERVICES:
        assert (ROOT / s["mp"] / "services" / f"{s['module']}.py").exists()
        assert s["image"] in IMAGES and IMAGES[s["image"]] == s["mp"]
        assert bool(s["artifact"]) == bool(s["artifact_env"])
        if s["artifact_env"]:
            dockerfile = (ROOT / s["mp"] / "docker" / "Dockerfile").read_text()
            assert f"{s['artifact_env']}=/app/{s['mp']}/decision_engine/artifacts/{s['artifact']}" in dockerfile


def test_ci_matrices_cover_every_service():
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    sec = yaml.safe_load((ROOT / ".github/workflows/security.yml").read_text())
    rel = yaml.safe_load((ROOT / ".github/workflows/release.yml").read_text())
    ids = {s["id"] for s in SERVICES}
    assert {m["svc"] for m in ci["jobs"]["container"]["strategy"]["matrix"]["include"]} == ids
    assert {m["svc"] for m in sec["jobs"]["dast"]["strategy"]["matrix"]["include"]} == ids
    assert {m["image"] for m in rel["jobs"]["images"]["strategy"]["matrix"]["include"]} == set(IMAGES)


def test_drift_alert_is_grounded_in_the_validated_default_rate():
    rate = results()["mp1_holdout_default_rate"]
    rules = (ROOT / "deploy/observability/alerts.yml").read_text()
    assert f"> {2 * rate:.4f}" in rules and f"< {0.5 * rate:.4f}" in rules
    assert f"{rate:.2%}" in rules


def test_kubernetes_base_hardening():
    docs = list(yaml.safe_load_all((ROOT / "deploy/k8s/base/services.yaml").read_text()))
    deps = [d for d in docs if d and d["kind"] == "Deployment"]
    assert len(deps) == 15
    for d in deps:
        assert d["metadata"]["namespace"] == "home-credit-risk"
        pod = d["spec"]["template"]["spec"]
        assert pod["securityContext"]["runAsUser"] == 10001 and pod["securityContext"]["runAsGroup"] == 10001
        c = pod["containers"][0]
        assert c["readinessProbe"]["httpGet"]["path"] == "/ready"
        assert c["securityContext"]["readOnlyRootFilesystem"] is True
        assert "--workers" in c["command"] and c["command"][c["command"].index("--workers") + 1] == "1"


def test_pipeline_plan_covers_all_31_notebooks():
    r = _run("orchestration/pipeline_flow.py", "--plan")
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    assert r.returncode == 0 and len(lines) == 31
    assert lines[-1].endswith("00_suite_executive_rollup.ipynb")


def test_registry_alias_follows_the_verdict():
    sys.path.insert(0, str(ROOT / "mlops"))
    import register_model

    ents = {e["name"]: e for e in register_model.entries()}
    assert ents["home-credit-mp3-nb03"]["alias"] == "conditional"
    for e in ents.values():
        if e["alias"] == "champion":
            assert e["bundle_present"] and not e["synthetic_fixture_in_folder"]


def _local_links(page: Path) -> list[str]:
    html = page.read_text(encoding="utf-8")
    links = re.findall(r'(?:href|src)="([^"#]+)"', html)
    return [ln for ln in links if not urlparse(ln).scheme and not ln.startswith("/")]


@pytest.mark.parametrize("page", ["index.html", "architecture.html", "reports/index.html"])
def test_every_site_link_resolves_case_sensitively(page):
    base = (DOCS / page).parent
    for link in _local_links(DOCS / page):
        target = (base / link).resolve()
        if link.endswith("/"):
            target = target / "index.html"
        assert target.exists(), f"{page}: {link}"
        rel = target.relative_to(DOCS.resolve())
        parts = DOCS.resolve()
        for part in rel.parts:  # GitHub Pages is case-sensitive
            assert part in {p.name for p in parts.iterdir()}, f"{page}: case mismatch in {link}"
            parts = parts / part


def test_download_links_point_at_committed_files():
    html = (DOCS / "index.html").read_text() + (DOCS / "reports/index.html").read_text()
    for rel in re.findall(r"Home_Credit_RiskIQ_Enterprise_Suite/raw/main/([^\"]+)", html):
        assert (ROOT / rel).exists(), rel


def test_agent_tools_are_read_only_and_serve_saved_results():
    pytest.importorskip("mcp")
    sys.path.insert(0, str(ROOT / "agents"))
    import mcp_server

    assert [p["notebook"] for p in mcp_server.problems_needing_review()] == ["03"]
    assert mcp_server.problem_result("mp1", "1")["checks"] == "13/13 PASS"
    assert "unreachable" in mcp_server.service_health("mp1-credit-default").get("error", "unreachable")
    assert "unknown service" in mcp_server.score("nope", {})["error"]


def test_reports_agree_with_saved_results_across_formats():
    """Every headline KPI matches the saved results in every format; only listed pending regenerations may differ."""
    r = _run("scripts/check_report_consistency.py", "--no-write", "--quiet")
    assert r.returncode == 0, r.stdout + r.stderr
    sys.path.insert(0, str(ROOT / "scripts"))
    import check_report_consistency as crc

    rows = crc.run()
    assert len({row.bp for row in rows}) == 26
    for row in rows:
        for status, _ in row.status.values():
            if status == "CONFLICT":
                assert row.path in crc.REGENERATE_ON_LAPTOP
