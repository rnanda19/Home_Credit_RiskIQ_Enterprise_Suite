"""Governance pack and platform config, built only from what the repository holds (Corporate Credit Risk IQ pattern).

    python scripts/build_governance.py           # writes governance/*.csv|json and config/*.json
    python scripts/build_governance.py --check   # exit 1 if a committed file is stale (CI)

Sources: the notebooks' saved workbooks (via scripts/results_feed.py and the per-notebook workbooks), the unit
feeds written by scripts/build_report_packs.py, scripts/service_registry.py, the scoring services' request
schemas, the monitoring configs, the notebooks' own file references, constraints.txt / requirements files and the
CHANGELOG. Where a file would need the raw Kaggle data (data-quality baselines), the generator script is named and
the file is marked "pending laptop run"; no row is invented.
"""

from __future__ import annotations

import argparse
import ast
import csv
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_report_packs import MP_INFO, problems  # noqa: E402
from check_report_consistency import kpis as consistency_kpis  # noqa: E402
from results_feed import MP_DIRS, SUITE_WB, results  # noqa: E402
from service_registry import SERVICES  # noqa: E402

GOV = ROOT / "governance"
CFG = ROOT / "config"
RAW_TABLES = [
    "application_train.csv",
    "application_test.csv",
    "bureau.csv",
    "bureau_balance.csv",
    "previous_application.csv",
    "installments_payments.csv",
    "POS_CASH_balance.csv",
    "credit_card_balance.csv",
]


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _csv(rows: list[dict], cols: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def _json(obj: object) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


def all_problems() -> list[dict]:
    return [p for mp in MP_DIRS for p in problems(mp)]


# --------------------------------------------------------------------------------------------- governance files
def model_inventory() -> dict:
    svc = {}
    for one in SERVICES:
        m = re.search(
            r"\(Problem (\d+)\)", (ROOT / one["mp"] / "services" / f"{one['module']}.py").read_text(encoding="utf-8")
        )
        mp = next(k for k, v in MP_DIRS.items() if v == one["mp"])
        if m:
            svc[f"{mp}-{int(m.group(1)):02d}"] = one
    out = []
    for p in all_problems():
        s = svc.get(p["problem_id"])
        mp_dir = ROOT / MP_DIRS[p["unit"]]
        card = sorted((mp_dir / "model_cards").glob(f"{p['problem_id'][-2:]}_*_MODEL_CARD.md"))
        out.append(
            {
                "problem_id": p["problem_id"],
                "problem": p["problem"],
                "method": p["method"],
                "verdict": p["verdict"],
                "recommended": p["verdict_group"] == "Recommended",
                "documented_checks": p["checks"],
                "service": s["id"] if s else None,
                "service_port": s["port"] if s else None,
                "model_artifact": (
                    f"{MP_DIRS[p['unit']]}/decision_engine/artifacts/{s['artifact']}" if s and s["artifact"] else None
                ),
                "artifact_in_repository": False if s and s["artifact"] else None,
                "model_card": _rel(card[0]) if card else None,
            }
        )
    return {
        "note": (
            "Real model bundles are notebook outputs and are git-ignored (DATA_PRIVACY.md); CI uses synthetic fixture "
            "bundles from scripts/generate_ci_fixture_bundles.py, never registered as models. Formula services "
            "(no artifact) implement published formulas."
        ),
        "models": out,
    }


def model_findings() -> list[dict]:
    rows = []
    n = 0

    def add(unit: str, severity: str, finding: str, status: str, source: str) -> None:
        nonlocal n
        n += 1
        rows.append(
            {
                "id": f"F{n:02d}",
                "unit": unit,
                "severity": severity,
                "finding": finding,
                "status": status,
                "source": source,
            }
        )

    for p in all_problems():
        if p["verdict_group"] != "Recommended":
            add(
                p["problem_id"],
                "High",
                f"Verdict is '{p['verdict']}' - not recommended for production",
                "Open",
                "suite workbook - Full Problem Detail (25)",
            )
        if "(REVIEW)" in p["headline"]:
            add(
                p["problem_id"], "Medium", f"Saved headline flags a review: {p['headline']}", "Open", p["checks_source"]
            )
        if p["checks_total"] == 0:
            add(
                p["problem_id"],
                "Low",
                "The notebook did not save named integrity checks; only cross-notebook checks are recorded",
                "Open - add an Integrity Checks sheet on the next laptop run",
                "notebook workbook",
            )
    add(
        "MP4",
        "Low",
        "Mega Project 4's executive workbook carries an earlier run's fourth-decimal headline figures",
        "Open - re-run notebook 06 on the laptop",
        "scripts/results_feed.py known_discrepancies",
    )
    add(
        "ALL",
        "Medium",
        "Real model bundles are not in the repository; service tests against real models skip in CI",
        "Accepted - bundles are notebook outputs (DATA_PRIVACY.md)",
        "decision_engine/artifacts/CI_FIXTURE_BUNDLES.txt",
    )
    add(
        "ALL",
        "Low",
        "The suite never pre-registered acceptance criteria; the scorecard uses documented checks",
        "Accepted - labelled 'documented checks' everywhere",
        "scripts/build_report_packs.py DOCUMENTED",
    )
    add(
        "MP4/SUITE",
        "Medium",
        "Two notebook-generated HTML dashboards showed an older run's figures",
        "Closed 2026-12-30 - forward to the one-feed reports (correction_register.csv C03, C04)",
        "docs/reports/consistency_report.md",
    )
    return rows


def evidence_ledger() -> list[dict]:
    rows = []
    for k in consistency_kpis():
        rows.append(
            {
                "unit": k.bp,
                "kpi": k.name,
                "saved_value": round(k.value * k.scale, k.decimals),
                "headline": k.headline,
                "source": (
                    _rel(SUITE_WB) if k.bp == "SUITE" else "per-notebook / roll-up workbook (scripts/results_feed.py)"
                ),
                "checked_by": "scripts/check_report_consistency.py",
            }
        )
    for u in ["MP1", "MP2", "MP3", "MP4", "MP5", "SUITE"]:
        d = ROOT / ("00_executive_rollup_report" if u == "SUITE" else MP_DIRS[u])
        feed = json.loads((d / "artifacts" / f"{u}_feed.json").read_text(encoding="utf-8"))
        for kp in feed["kpis"]:
            rows.append(
                {
                    "unit": u,
                    "kpi": f"report tile: {kp['label']}",
                    "saved_value": kp["value"],
                    "headline": True,
                    "source": f"{_rel(d / 'artifacts' / (u + '_feed.json'))} (built from {feed['data_source']['table']['rows'][2]['detail'].split(': ', 1)[1][:200]})",
                    "checked_by": "tests/test_report_packs.py (same-truth hash)",
                }
            )
    return rows


def data_dictionary() -> list[dict]:
    rows = []
    for svc in sorted(ROOT.glob("0*_mega_project_*/services/*_service.py")):
        tree = ast.parse(svc.read_text(encoding="utf-8"))
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            if not any(isinstance(b, ast.Name) and b.id == "BaseModel" for b in cls.bases):
                continue
            for st in cls.body:
                if not isinstance(st, ast.AnnAssign) or not isinstance(st.target, ast.Name):
                    continue
                rule, desc = [], ""
                if isinstance(st.value, ast.Call):
                    for kw in st.value.keywords:
                        if kw.arg in ("ge", "le", "gt", "lt", "max_length", "min_length"):
                            rule.append(f"{kw.arg}={ast.literal_eval(kw.value)}")
                        if kw.arg == "description":
                            desc = str(ast.literal_eval(kw.value))
                rows.append(
                    {
                        "field": st.target.id,
                        "type": ast.unparse(st.annotation),
                        "rule": " ".join(rule),
                        "description": desc,
                        "used_by": f"{_rel(svc)}::{cls.name}",
                    }
                )
    return rows


def data_provenance() -> list[dict]:
    rows = []
    for nb in sorted(ROOT.glob("0*_mega_project_*/notebooks/*.ipynb")) + [
        ROOT / "00_executive_rollup_report/00_suite_executive_rollup.ipynb"
    ]:
        text = nb.read_text(encoding="utf-8")
        used = [t for t in RAW_TABLES if t in text or t.lower() in text]
        rows.append(
            {
                "notebook": _rel(nb),
                "raw_kaggle_tables_referenced": ";".join(used) or "none (reads upstream saved results)",
                "source": "Home Credit Default Risk - Kaggle competition (not redistributed)",
                "saved_outputs": "decision_engine/reports/ workbooks and reports",
            }
        )
    return rows


def policy_changes() -> list[dict]:
    rows = []
    for m in re.finditer(
        r"^## \[(\d+\.\d+\.\d+)\] - (\d{4}-\d{2}-\d{2})\n\n### (.+)$",
        (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
        re.M,
    ):
        title = m.group(3)
        if re.search(r"threshold|verdict|criteria|policy|acceptance|monitoring|checks", title, re.I):
            rows.append({"version": m.group(1), "date": m.group(2), "change": title, "source": "CHANGELOG.md"})
    return rows


def corrections() -> list[dict]:
    return [
        {
            "id": "C01",
            "date": "2026-12-29",
            "unit": "MP4",
            "where": "README.md problems table (checks column)",
            "old": "6/6 PASS, 5/5 PASS, 6/6 PASS, 6/6 PASS, 5/5 PASS",
            "new": "blank (not recorded)",
            "why": "Mega Project 4's saved workbooks hold no integrity-check counts (suite Full Problem Detail: N/A)",
            "pr": "#34",
        },
        {
            "id": "C02",
            "date": "2026-12-29",
            "unit": "MP4",
            "where": "04_.../decision_engine/reports/mp4_executive_report.docx and .xlsx",
            "old": "silhouette 0.5190, ROC-AUC 0.6571, lift 2.06x (earlier run)",
            "new": "0.5181, 0.6570, 2.07x",
            "why": "Restored the consistent notebook output from sample_reports; notebook workbooks are the source of truth",
            "pr": "#34",
        },
        {
            "id": "C03",
            "date": "2026-12-30",
            "unit": "MP4",
            "where": "docs/dashboards/mp4_executive_dashboard.html",
            "old": "silhouette 0.5190, ROC-AUC 0.6571, lift 2.06x vs naive 1.04x",
            "new": "forwards to docs/reports/MP4 report: 0.5181, 0.6570, 2.07x vs 1.05x",
            "why": "Dashboard predated the saved results; replaced by the one-feed report built from the saved workbooks",
            "pr": "section 12",
        },
        {
            "id": "C04",
            "date": "2026-12-30",
            "unit": "SUITE",
            "where": "docs/dashboards/00_suite_executive_dashboard.html",
            "old": "22/25 recommended, $952,138,853 ($952.1M)",
            "new": "forwards to docs/reports/SUITE report: 24/25, $951,500,234 ($951.5M)",
            "why": "Dashboard predated the saved results; replaced by the one-feed report built from the saved workbooks",
            "pr": "section 12",
        },
    ]


def dq_results() -> tuple[list[dict], dict]:
    rows = [dict(problem_id=p["problem_id"], **c) for p in all_problems() for c in p["named_checks"]]
    score = {
        "status": "integrity checks the notebooks saved; data-quality baselines on raw data are pending a laptop run",
        "checks_saved": len(rows),
        "checks_pass": sum(r["result"] == "PASS" for r in rows),
        "problems_with_named_checks": sorted({r["problem_id"] for r in rows}),
        "monitoring_baselines": {
            "status": "pending laptop run",
            "generator": "scripts/generate_monitoring_baseline.py",
            "why": "baselines are derived from the raw Kaggle data and are git-ignored (DATA_PRIVACY.md, MONITORING.md)",
        },
    }
    return rows, score


def environment() -> list[dict]:
    rows = []
    for f in ["constraints.txt", "requirements.txt", "requirements-dev.txt", "requirements-ops.txt"]:
        for line in (ROOT / f).read_text(encoding="utf-8").splitlines():
            line = line.split("#")[0].strip()
            if not line or line.startswith("-"):
                continue
            m = re.match(r"([A-Za-z0-9_.\-\[\]]+)\s*(.*)", line)
            if m:
                rows.append({"file": f, "package": m.group(1), "specifier": m.group(2).strip()})
    return rows


# --------------------------------------------------------------------------------------------- platform config
def pipeline_config() -> dict:
    sys.path.insert(0, str(ROOT / "orchestration"))
    from pipeline_flow import plan  # type: ignore[import-not-found]

    order = [_rel(p) for p in plan()]
    return {
        "description": "Run order of the 31 notebooks (orchestration/pipeline_flow.py) and where their results are saved.",
        "notebook_order": order,
        "results": {mp: f"{d}/decision_engine/reports/" for mp, d in MP_DIRS.items()}
        | {"SUITE": "00_executive_rollup_report/decision_engine/reports/"},
        "report_packs": "python scripts/build_report_packs.py -> docs/reports/<unit>/",
        "consistency_check": "python scripts/check_report_consistency.py",
        "runtime": "src/runtime/nb_runtime.py (WARP limits: thread caps, 92% CPU/RAM, 10-minute / 20 s thermal hold at 50 C)",
        "mega_projects": {
            mp: {"folder": d, "name": MP_INFO[mp][0], "question": MP_INFO[mp][1]} for mp, d in MP_DIRS.items()
        },
    }


def data_contract() -> dict:
    fields = data_dictionary()
    return {
        "description": "Inputs the suite documents: the Kaggle tables the notebooks read and the request fields of the scoring services.",
        "dataset": "Home Credit Default Risk (Kaggle) - raw files are downloaded by each user into data/raw/ and never committed",
        "raw_tables": RAW_TABLES,
        "documented_rules": [
            {
                "column": "TARGET",
                "rule": "binary 0/1",
                "source": "integrity check target_is_binary (MP1 notebook 01 workbook)",
            },
            {
                "column": "AMT_CREDIT",
                "rule": "> 0; EAD proxy",
                "source": "MP2 notebook 01 workbook Assumptions; capital_requirement_service.py",
            },
            {
                "column": "PD",
                "rule": "0 <= PD <= 1",
                "source": "capital_requirement_service.py, stress_testing_service.py, risk_tier_assignment_service.py",
            },
            {
                "column": "DAYS_EMPLOYED",
                "rule": "365243 is a sentinel for 'not currently employed'",
                "source": "MP1 notebook 01 workbook Insights & SMART Actions",
            },
        ],
        "service_request_fields": fields,
    }


def dq_rules() -> dict:
    rules = {}
    for f in sorted(ROOT.glob("0*_mega_project_*/monitoring/*_config.json")):
        cfg = json.loads(f.read_text(encoding="utf-8"))
        rules[_rel(f)] = cfg.get("thresholds", {})
    names = sorted({c["check"] for p in all_problems() for c in p["named_checks"]})
    return {
        "description": "Data-quality and drift rules the repository documents (monitoring configs) and the integrity checks the notebooks evaluate.",
        "monitoring_thresholds": rules,
        "notebook_integrity_checks": names,
    }


def files() -> dict[Path, str]:
    dq_rows, dq_score = dq_results()
    return {
        GOV / "model_inventory.json": _json(model_inventory()),
        GOV / "model_findings.csv": _csv(model_findings(), ["id", "unit", "severity", "finding", "status", "source"]),
        GOV
        / "evidence_ledger.csv": _csv(
            evidence_ledger(), ["unit", "kpi", "saved_value", "headline", "source", "checked_by"]
        ),
        GOV / "data_dictionary.csv": _csv(data_dictionary(), ["field", "type", "rule", "description", "used_by"]),
        GOV
        / "data_provenance_log.csv": _csv(
            data_provenance(), ["notebook", "raw_kaggle_tables_referenced", "source", "saved_outputs"]
        ),
        GOV / "policy_change_log.csv": _csv(policy_changes(), ["version", "date", "change", "source"]),
        GOV
        / "correction_register.csv": _csv(corrections(), ["id", "date", "unit", "where", "old", "new", "why", "pr"]),
        GOV / "dq_rule_results.csv": _csv(dq_rows, ["problem_id", "check", "result", "source"]),
        GOV / "dq_scorecard.json": _json(dq_score),
        GOV / "environment_packages.csv": _csv(environment(), ["file", "package", "specifier"]),
        CFG / "pipeline_config.json": _json(pipeline_config()),
        CFG / "data_contract.json": _json(data_contract()),
        CFG / "dq_rules.json": _json(dq_rules()),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    results()  # fail early if a saved workbook is missing
    out = files()
    if a.check:
        stale = [p for p, t in out.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        for p in stale:
            print(f"stale: {_rel(p)} - run python scripts/build_governance.py")
        print(f"{len(out) - len(stale)} of {len(out)} governance/config files are current")
        return 1 if stale else 0
    for p, t in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")
    print(f"wrote {len(out)} governance/config files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
