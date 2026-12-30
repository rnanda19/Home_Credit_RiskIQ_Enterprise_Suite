"""Read the suite's saved results - the Excel workbooks the notebooks wrote - into one dictionary.

Every figure shown by the website, the README results block, the MCP agent tools and the MLflow registration
comes from here, so none of them can disagree with the committed reports. Nothing is recomputed except simple
aggregations that are named as such (for example the holdout default rate, a weighted mean of the calibration
table). The workbooks live in each Mega Project's decision_engine/reports/ folder.

Source of truth when two saved files disagree: the per-notebook workbook (notebook_NN_workbook.xlsx) wins over a
rollup workbook, because the rollups consolidate the notebook outputs. Mega Project 4's own executive workbook
(mp4_executive_report.xlsx) carries headline figures from an earlier run that differ in the fourth decimal from
its notebook workbooks and from the suite rollup; it is listed in ``known_discrepancies``.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SUITE_WB = ROOT / "00_executive_rollup_report/decision_engine/reports/00_suite_executive_workbook.xlsx"
MP_DIRS = {
    "MP1": "01_mega_project_1_underwriting_approval",
    "MP2": "02_mega_project_2_regulatory_capital",
    "MP3": "03_mega_project_3_risk_segmentation",
    "MP4": "04_mega_project_4_delinquency_prevention",
    "MP5": "05_mega_project_5_liquidity_cashflow",
}
MP_ROLLUPS = {
    "MP1": ("mp1_executive_report.xlsx", "Problem Rollup"),
    "MP2": ("mp2_executive_report.xlsx", "Problem Rollup"),
    "MP3": ("mp3_executive_report.xlsx", "Problem Rollup"),
    "MP4": ("mp4_executive_report.xlsx", "Problem Rollup"),
    "MP5": ("notebook_06_workbook.xlsx", "Problem Rollup"),
}


def _rows(path: Path, sheet: str) -> list[dict]:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet]
    it = ws.iter_rows(values_only=True)
    header = [str(h) if h is not None else "" for h in next(it)]
    out = []
    for r in it:
        if r is None or all(v is None for v in r):
            continue
        out.append({h: v for h, v in zip(header, r) if h})
    wb.close()
    return out


def _kv(path: Path, sheet: str) -> dict:
    return {str(r[k0]): r[k1] for r in _rows(path, sheet) for k0, k1 in [tuple(list(r.keys())[:2])]}


def _reports(mp: str) -> Path:
    return ROOT / MP_DIRS[mp] / "decision_engine" / "reports"


def money(v: float, sym: str = "$") -> str:
    """Shorthand money: $951.5M, $9.76B, $339.6K."""
    for div, suf in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= div:
            return f"{sym}{v / div:.2f}{suf}" if div == 1e9 else f"{sym}{v / div:.1f}{suf}"
    return f"{sym}{v:,.0f}"


def _problems() -> list[dict]:
    suite = {(r["Mega Project"], str(r["Notebook"])): r for r in _rows(SUITE_WB, "Full Problem Detail (25)")}
    out = []
    for mp, (fname, sheet) in MP_ROLLUPS.items():
        for i, r in enumerate(_rows(_reports(mp) / fname, sheet), start=1):
            nb = str(r.get("notebook_id") or f"{i:02d}")
            s = suite.get((mp, nb), {})
            verdict = r.get("deployment_verdict") or r.get("analysis_verdict") or r.get("Verdict") or ""
            headline = s.get("Real Headline Metric")
            if not headline or headline == "N/A":
                headline = r.get("headline_metric") or r.get("Real Headline Metric") or ""
            checks = s.get("Checks")
            if not checks or checks == "N/A":
                checks = r.get("integrity_checks") or r.get("checks") or r.get("Checks") or ""
            title = str(r.get("problem") or r.get("Problem") or "").replace("—", "-").replace(" -- ", " - ")
            out.append(
                {
                    "mega_project": mp,
                    "notebook": nb,
                    "title": title,
                    "method": str(r.get("champion_or_method") or r.get("method") or s.get("Method") or ""),
                    "verdict": str(verdict),
                    "recommended": not str(verdict).upper().startswith("NOT YET"),
                    "checks": str(checks).replace(" checks", ""),
                    "headline": str(headline),
                }
            )
    return out


@lru_cache(maxsize=1)
def results() -> dict[str, Any]:
    summary = _kv(SUITE_WB, "Assumptions")
    mp_rows = _rows(SUITE_WB, "Mega Project Rollup")
    roi = {r["horizon"]: r["cumulative_usd"] for r in _rows(SUITE_WB, "Suite ROI Timeline")}
    suite_checks = _rows(SUITE_WB, "Suite Consistency Checks")
    cross = _rows(SUITE_WB, "Cross-Notebook Checks By MP")
    lenses = {r["Lens"]: r["Real Capital USD"] for r in _rows(SUITE_WB, "MP2 Three Lenses On Capital")}
    seg = _rows(SUITE_WB, "MP3 Segmentation Power")
    cov = _rows(SUITE_WB, "MP4 Behavioral Coverage")
    baselines = {(r["Mega Project"], r["Field"]): r["Real Value"] for r in _rows(SUITE_WB, "Real Baselines By MP")}

    mp1 = _reports("MP1")
    hold1 = _kv(mp1 / "notebook_01_workbook.xlsx", "Holdout Metrics")
    hold2 = _kv(mp1 / "notebook_02_workbook.xlsx", "Holdout Metrics")
    calib = _rows(mp1 / "notebook_01_workbook.xlsx", "Calibration by Decile")
    n_hold = sum(int(r["N"]) for r in calib)
    actual_rate = sum(float(r["Actual Rate"]) * int(r["N"]) for r in calib) / n_hold
    predicted_rate = sum(float(r["Mean Predicted"]) * int(r["N"]) for r in calib) / n_hold
    mp4 = _reports("MP4")
    mp4_auc = {
        nb: float(_kv(mp4 / f"notebook_{nb}_workbook.xlsx", "Holdout Metrics")["roc_auc"]) for nb in ("01", "03", "04")
    }
    top_decile = {r["method"]: r for r in _rows(mp4 / "notebook_05_workbook.xlsx", "Top Decile Comparison")}

    problems = _problems()
    return {
        "n_mega_projects": int(summary["N_MEGA_PROJECTS_AVAILABLE"]),
        "n_problems": int(summary["TOTAL_PROBLEMS_AVAILABLE"]),
        "n_recommended": int(summary["TOTAL_PROBLEMS_RECOMMENDED"]),
        "annual_benefit_usd": float(summary["SUITE_TOTAL_ANNUAL_BENEFIT_USD"]),
        "five_year_benefit_usd": float(roi["5 Years"]),
        "suite_checks_pass": sum(1 for r in suite_checks if r["Result"] == "PASS"),
        "suite_checks_total": len(suite_checks),
        "cross_checks_pass": sum(1 for r in cross if r["Result"] == "PASS"),
        "cross_checks_total": len(cross),
        "mega_projects": [
            {
                "name": str(r["Mega Project"]).replace(" -- ", " - "),
                "status": r["Status"],
                "problems": int(r["Problems Available"]),
                "recommended": int(r["Recommended"]),
                "needs_review": int(r["Needs Review"]),
                "annual_benefit_usd": float(r["Annual Benefit USD"]),
            }
            for r in mp_rows
        ],
        "problems": problems,
        "mp1_credit_default_auc": float(hold1["roc_auc"]),
        "mp1_loan_approval_auc": float(hold2["roc_auc"]),
        "mp1_holdout_n": n_hold,
        "mp1_holdout_default_rate": actual_rate,
        "mp1_holdout_mean_predicted": predicted_rate,
        "mp2_baseline_capital_usd": float(lenses["Pillar-1 Baseline (Notebook 01)"]),
        "mp2_economic_capital_usd": float(lenses["99.9% Economic Capital — Monte Carlo (Notebook 03)"]),
        "mp2_severely_adverse_capital_usd": float(lenses["Severely Adverse Stress (Notebook 04)"]),
        "mp2_total_ead_usd": float(baselines[("MP2", "total_ead_usd")]),
        "mp2_rwa_density": float(baselines[("MP2", "rwa_density")]),
        "n_applicants": int(baselines[("MP2", "n_applicants")]),
        "mp3_segmentation": [
            {"axis": r["Axis"], "segments": int(r["N Segments"]), "spread": float(r["Real Spread"])} for r in seg
        ],
        "mp4_auc": mp4_auc,
        "mp4_composite_lift": float(top_decile["composite"]["lift"]),
        "mp4_naive_lift": float(top_decile["naive_current_dpd"]["lift"]),
        "mp4_coverage": [{"problem": r["Problem"], "coverage": float(r["Coverage Fraction"])} for r in cov],
        "known_discrepancies": [
            "Mega Project 4's own executive workbook (mp4_executive_report.xlsx) carries headline figures from an "
            "earlier run that differ in the fourth decimal from its notebook workbooks and the suite roll-up; the "
            "notebook workbooks win. Re-running Mega Project 4 notebook 06 on the laptop refreshes it. The two stale "
            "HTML dashboards (MP4 and suite roll-up) were resolved on 2026-12-30: they forward to the one-feed reports "
            "built from the saved results (governance/correction_register.csv)."
        ],
    }


def problem(mega_project: str, notebook: str) -> dict:
    for p in results()["problems"]:
        if p["mega_project"] == mega_project.upper() and p["notebook"] == notebook.zfill(2):
            return p
    raise KeyError(f"{mega_project} notebook {notebook}")


if __name__ == "__main__":
    import json

    print(json.dumps(results(), indent=2, default=str))
