"""One feed -> every format: each unit's report pack is complete, carries one content hash, and the roll-up equals
the units (Corporate Credit Risk IQ ADR 0002, scripts/build_report_packs.py)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

UNITS = ["MP1", "MP2", "MP3", "MP4", "MP5", "SUITE"]
FORMATS = {"word": "docx", "excel": "xlsx", "powerpoint": "pptx", "pdf": "pdf", "html": "html"}
HASH = re.compile(r"SHA-256\s+([0-9a-f]{16})")


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)


def _unit_dir(unit: str) -> Path:
    from build_report_packs import unit_dir

    return unit_dir(unit)


def _text(path: Path) -> str:
    """All text a reader sees in one report file (the same extractor the consistency check uses)."""
    import check_report_consistency as crc

    crc.text_of.cache_clear()
    text = crc.text_of(path)
    if path.suffix == ".xlsx":  # the printed footer of every sheet carries the hash too
        import openpyxl

        wb = openpyxl.load_workbook(path)
        text += "\n" + "\n".join(ws.oddFooter.left.text or "" for ws in wb.worksheets)
    if path.suffix == ".html":
        text += path.read_text(encoding="utf-8")
    return text


def _hashes(path: Path) -> set[str]:
    return set(HASH.findall(re.sub(r"\s+", " ", _text(path))))


def test_feeds_rollups_and_readmes_are_current():
    r = _run("scripts/build_report_packs.py", "--check")
    assert r.returncode == 0, r.stdout + r.stderr


def test_governance_pack_is_current():
    r = _run("scripts/build_governance.py", "--check")
    assert r.returncode == 0, r.stdout + r.stderr


@pytest.mark.parametrize("unit", UNITS)
def test_committed_pack_has_every_format_with_one_hash(unit):
    feed = json.loads((_unit_dir(unit) / "artifacts" / f"{unit}_feed.json").read_text(encoding="utf-8"))
    expected = feed["content_sha256"][:16]
    base = ROOT / "docs" / "reports" / unit
    for sub, ext in FORMATS.items():
        path = base / sub / f"{unit}_Executive_Report.{ext}"
        assert path.exists() and path.stat().st_size > 0, path
        assert _hashes(path) == {expected}, f"{path.name}: {_hashes(path)} != {expected}"
    pbi = base / "powerbi"
    assert (pbi / f"{unit}_Power_BI_Dashboard.pbix").exists()
    guide = (pbi / f"{unit}_PowerBI_build_guide.md").read_text(encoding="utf-8")
    assert "EMPTY PLACEHOLDER" in guide
    kpis = (pbi / "data" / f"{unit}_kpis.csv").read_text(encoding="utf-8")
    for k in feed["kpis"]:
        assert str(k["value"]) in kpis
    readme = (_unit_dir(unit) / "reports" / "README.md").read_text(encoding="utf-8")
    assert expected in readme


def test_generator_writes_every_format_with_identical_hash(tmp_path):
    r = _run("scripts/build_report_packs.py", "--unit", "MP2", "--out", str(tmp_path))
    assert r.returncode == 0, r.stdout + r.stderr
    committed = json.loads((_unit_dir("MP2") / "artifacts" / "MP2_feed.json").read_text(encoding="utf-8"))
    seen = set()
    for sub, ext in FORMATS.items():
        path = tmp_path / "MP2" / sub / f"MP2_Executive_Report.{ext}"
        assert path.exists() and path.stat().st_size > 0
        seen |= _hashes(path)
    assert seen == {committed["content_sha256"][:16]}  # same feed -> same hash in every format, every run
    assert len(list((tmp_path / "MP2" / "charts").glob("*.png"))) >= 3


def test_rollup_equals_units():
    art = ROOT / "00_executive_rollup_report" / "artifacts"
    summary = json.loads((art / "SUITE_rollup_summary.json").read_text(encoding="utf-8"))
    assert all(summary["rollup_equals_units"].values()), summary["rollup_equals_units"]
    units = [json.loads((art / f"{u}_rollup.json").read_text(encoding="utf-8")) for u in UNITS[:-1]]
    suite = summary["suite"]
    assert sum(u["n_problems"] for u in units) == suite["n_problems"] == 25
    assert sum(u["n_recommended"] for u in units) == suite["n_recommended"]
    assert abs(sum(u["annual_benefit_usd"] for u in units) - suite["annual_benefit_usd"]) < 0.01
    for u in units:  # each unit's roll-up feed equals that unit's own feed
        feed = json.loads((_unit_dir(u["unit"]) / "artifacts" / f"{u['unit']}_feed.json").read_text(encoding="utf-8"))
        assert u["content_sha256"] == feed["content_sha256"]
        assert [k["value"] for k in u["kpis"]] == [k["value"] for k in feed["kpis"]]
    from results_feed import results

    assert suite["n_recommended"] == results()["n_recommended"]


def test_html_report_is_offline_and_superseded_dashboards_forward():
    html = (ROOT / "docs/reports/MP1/html/MP1_Executive_Report.html").read_text(encoding="utf-8")
    assert not re.search(r"<script[^>]+src=", html), "the interactive report must embed ECharts (offline)"
    from build_report_packs import SUPERSEDED

    for rel, (unit, _) in SUPERSEDED.items():
        page = (ROOT / rel).read_text(encoding="utf-8")
        assert f"../reports/{unit}/html/{unit}_Executive_Report.html" in page
