"""One feed -> every format, for every Mega Project and the suite executive roll-up (Corporate Credit Risk IQ ADR 0002).

For each unit (MP1 ... MP5 = the five Mega Projects, each with its five problems, and SUITE = the executive roll-up)
this script builds ONE feed from the notebooks' saved workbooks only (read through scripts/results_feed.py and the
per-notebook workbooks in each Mega Project's decision_engine/reports/), then renders it with the vendored
src/reporting/exec_report.py into Word, Excel (tables + native charts), PowerPoint, PDF, an offline interactive HTML
report (ECharts embedded, filters, light/dark) and a Power BI pack (an EMPTY placeholder .pbix to open and save in
Power BI Desktop, star-schema CSV tables and a build guide). Every format prints the feed's content SHA-256.

Nothing is invented: every number is a value a notebook saved, a count of saved rows, or a sum named as such. The
charts are drawn only from saved tables; a chart that would need the raw Kaggle data is not drawn.

    python scripts/build_report_packs.py            # feeds, roll-up JSON, unit READMEs and every report format
    python scripts/build_report_packs.py --feeds    # feeds, roll-up JSON and READMEs only (no binary reports)
    python scripts/build_report_packs.py --check    # exit 1 if a committed feed / roll-up / README is stale
    python scripts/build_report_packs.py --unit MP2 --out /tmp/packs   # one unit into another folder (tests)
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from results_feed import MP_DIRS, SUITE_WB, _rows, money, results  # noqa: E402

SITE = "https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite"
REPO = "https://github.com/rnanda19/Home_Credit_RiskIQ_Enterprise_Suite"
PACKS = ROOT / "docs" / "reports"  # served by GitHub Pages (main branch, docs/ folder)
ROLLUP_DIR = ROOT / "00_executive_rollup_report"
UNITS = ["MP1", "MP2", "MP3", "MP4", "MP5", "SUITE"]
FORMATS = [
    ("Interactive HTML", "html", "html", "open"),
    ("PDF", "pdf", "pdf", "download"),
    ("Word", "word", "docx", "download"),
    ("Excel", "excel", "xlsx", "download"),
    ("PowerPoint", "powerpoint", "pptx", "download"),
]
MP_INFO = {
    "MP1": (
        "Underwriting & Approval",
        "Who should be approved, at what score, and with how much repayment capacity?",
    ),
    "MP2": (
        "Regulatory Capital",
        "How much capital does the portfolio need under Basel Pillar 1, economic capital and stress?",
    ),
    "MP3": ("Risk Segmentation", "Which customer segments carry materially different default risk and capital?"),
    "MP4": (
        "Delinquency Prevention",
        "Which customers are drifting toward delinquency early enough to intervene?",
    ),
    "MP5": ("Liquidity & Cash Flow", "How reliable and how stressed are the portfolio's cash inflows?"),
}
# The one number each problem is known by, cut from its saved headline sentence (no number is formatted here).
KEY = {
    "MP1-01": r"ROC-AUC [\d.]+",
    "MP1-02": r"ROC-AUC [\d.]+",
    "MP1-03": r"score-AUC [\d.]+",
    "MP1-04": r"Cramér's V=[\d.]+",
    "MP1-05": r"utilization rate [\d.]+%",
    "MP2-01": r"\$[\d.]+B",
    "MP2-02": r"[\d.]+%(?= real portfolio RWA density)",
    "MP2-03": r"\$[\d.]+B",
    "MP2-04": r"\$[\d.]+B",
    "MP2-05": r"HHI=\d+",
    "MP3-01": r"default rate [\d.]+%-[\d.]+%",
    "MP3-02": r"default rate [\d.]+%-[\d.]+%",
    "MP3-03": r"default rate [\d.]+%-[\d.]+%",
    "MP3-04": r"default rate [\d.]+%-[\d.]+%",
    "MP3-05": r"[\d.]+% spread",
    "MP4-01": r"ROC-AUC [\d.]+",
    "MP4-02": r"silhouette=[\d.]+",
    "MP4-03": r"ROC-AUC [\d.]+",
    "MP4-04": r"ROC-AUC [\d.]+",
    "MP4-05": r"lift [\d.]+x",
    "MP5-01": r"[\d.]+%(?= real portfolio dollar collection rate)",
    "MP5-02": r"\$[\d.]+B",
    "MP5-03": r"RLCP = [\d.]+",
    "MP5-04": r"Cramer's V=[\d.]+",
    "MP5-05": r"coverage = [\d.]+",
}
DOCUMENTED = (
    "documented checks - each notebook's own integrity checks and the roll-ups' cross-notebook and suite "
    "consistency checks, as saved in the workbooks. The suite never pre-registered (froze) acceptance criteria, so "
    "this is a set of documented checks, not a frozen-criteria set."
)


# --------------------------------------------------------------------------------------------- saved results
def _reports(mp: str) -> Path:
    return ROOT / MP_DIRS[mp] / "decision_engine" / "reports"


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _num(v: Any) -> Any:
    """Workbook cells are stored as text by some notebooks: return a float when the text is a plain number."""
    if isinstance(v, str):
        t = v.replace(",", "").strip()
        if re.fullmatch(r"-?\d+(\.\d+)?([eE]-?\d+)?", t):
            return float(t)
    return v


def frame(path: Path, sheet: str) -> pd.DataFrame:
    df = pd.DataFrame(_rows(path, sheet))
    for c in df.columns:
        conv = df[c].map(_num)
        if all(isinstance(x, float) or x is None for x in conv):
            df[c] = pd.to_numeric(conv, errors="coerce")
    return df


def _sheet_exists(path: Path, sheet: str) -> bool:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    ok = sheet in wb.sheetnames
    wb.close()
    return ok


@lru_cache(maxsize=1)
def financial() -> dict:
    """(mp, notebook) -> benefit / cost-context row of the suite workbook's All-Problem Financial Impact sheet."""
    return {
        (r["mega_project"], str(r["notebook_id"]).zfill(2)): r for r in _rows(SUITE_WB, "All-Problem Financial Impact")
    }


@lru_cache(maxsize=1)
def cross_checks() -> list[dict]:
    return _rows(SUITE_WB, "Cross-Notebook Checks By MP")


def problem_checks(mp: str, nb: str, summary: str) -> tuple[list[dict], int, int, str]:
    """Named integrity checks when the notebook saved them, else the saved 'n/n PASS' count."""
    wb = _reports(mp) / f"notebook_{nb}_workbook.xlsx"
    if wb.exists() and _sheet_exists(wb, "Integrity Checks"):
        rows = [
            {"check": str(r["Check"]), "result": str(r["Result"]), "source": f"{_rel(wb)} - sheet Integrity Checks"}
            for r in _rows(wb, "Integrity Checks")
        ]
        return rows, sum(r["result"] == "PASS" for r in rows), len(rows), f"{_rel(wb)} - sheet Integrity Checks"
    m = re.match(r"(\d+)/(\d+)", summary or "")
    src = f"{_rel(_reports(mp) / ('notebook_06_workbook.xlsx' if mp == 'MP5' else f'{mp.lower()}_executive_report.xlsx'))} - sheet Problem Rollup"
    if m:
        return [], int(m.group(1)), int(m.group(2)), src
    return [], 0, 0, "not recorded in the saved workbooks"


def problems(mp: str) -> list[dict]:
    out = []
    for p in results()["problems"]:
        if p["mega_project"] != mp:
            continue
        pid = f"{mp}-{p['notebook']}"
        checks, met, total, src = problem_checks(mp, p["notebook"], p["checks"])
        fin = financial().get((mp, p["notebook"]), {})
        m = re.search(KEY[pid], p["headline"])
        title = re.sub(r"^Problem \d+\s*-+\s*", "", p["title"]).strip()
        out.append(
            {
                "problem_id": pid,
                "unit": mp,
                "problem": f"Problem {int(p['notebook'])} - {title}",
                "title": title,
                "method": p["method"],
                "verdict": p["verdict"],
                "verdict_group": "Recommended" if p["recommended"] else "Needs review",
                "headline": p["headline"],
                "key_result": m.group(0) if m else p["headline"],
                "checks": f"{met}/{total} PASS" if total else "not recorded",
                "checks_met": met,
                "checks_total": total,
                "checks_source": src,
                "named_checks": checks,
                "financial_kind": str(fin.get("kind") or ""),
                "financial_label": str(fin.get("label") or ""),
                "financial_usd": float(fin["usd"]) if fin.get("usd") not in (None, "") else None,
            }
        )
    return out


def smart_rows(mp: str, nb: str | None) -> tuple[list[dict], str]:
    if nb is None:
        path = SUITE_WB
        sheets = ["Insights & SMART Actions"]
    else:
        path = _reports(mp) / f"notebook_{nb}_workbook.xlsx"
        sheets = ["Insights & SMART Actions", "SMART Insights"]
    for s in sheets:
        if path.exists() and _sheet_exists(path, s):
            return _rows(path, s), f"{_rel(path)} - sheet {s}"
    return [], ""


def recs_for(mp: str, nb: str | None, prefix: str) -> list[dict]:
    rows, src = smart_rows(mp, nb)
    out = []
    for r in rows:
        out.append(
            {
                "id": f"{prefix}.{r.get('#')}",
                "priority": "Not ranked",
                "title": str(r.get("Headline") or ""),
                "specific": str(r.get("Specific") or ""),
                "measurable": str(r.get("Measurable") or ""),
                "achievable": str(r.get("Achievable") or ""),
                "relevant": str(r.get("Relevant") or ""),
                "time_bound": str(r.get("Time-bound") or ""),
                "deadline": "",
                "owner": "",
                "evidence": src,
                "unit": mp if nb is not None else "SUITE",
            }
        )
    return out


# --------------------------------------------------------------------------------------------- charts and tables
def chart_specs(unit: str) -> list[dict]:
    """Each chart: a saved table (workbook + sheet) and the columns to draw."""
    r = _reports
    if unit == "MP1":
        return [
            dict(
                key="p01_calibration",
                title="P01 calibration by score decile",
                wb=r("MP1") / "notebook_01_workbook.xlsx",
                sheet="Calibration by Decile",
                x="Score Decile",
                y=["Mean Predicted", "Actual Rate"],
                type="line",
                pct=True,
                problem="MP1-01",
            ),
            dict(
                key="p01_screening",
                title="P01 model screening ROC-AUC",
                wb=r("MP1") / "notebook_01_workbook.xlsx",
                sheet="Model Screening (Top 4)",
                x="Model",
                y=["Screen ROC-AUC"],
                problem="MP1-01",
            ),
            dict(
                key="p01_shap",
                title="P01 top 12 features by mean |SHAP|",
                wb=r("MP1") / "notebook_01_workbook.xlsx",
                sheet="SHAP Feature Importance",
                x="Feature",
                y=["Mean |SHAP|"],
                head=12,
                problem="MP1-01",
            ),
            dict(
                key="p03_bands",
                title="P03 real default rate by score band",
                wb=r("MP1") / "notebook_03_workbook.xlsx",
                sheet="Band Validation",
                x="Score Band",
                y=["Real Default Rate"],
                pct=True,
                problem="MP1-03",
            ),
            dict(
                key="p05_funnel",
                title="P05 previous-application decision funnel",
                wb=r("MP1") / "notebook_05_workbook.xlsx",
                sheet="Decision Funnel",
                x="Status",
                y=["Count"],
                problem="MP1-05",
            ),
        ]
    if unit == "MP2":
        return [
            dict(
                key="three_lenses",
                title="Capital under three lenses",
                wb=SUITE_WB,
                sheet="MP2 Three Lenses On Capital",
                x="Lens",
                y=["Real Capital USD"],
                money=True,
                problem="MP2-03",
            ),
            dict(
                key="p02_band_density",
                title="P02 RWA density by PD risk band",
                wb=r("MP2") / "notebook_02_workbook.xlsx",
                sheet="Band RWA Density",
                x="PD_RISK_BAND",
                y=["rwa_density"],
                pct=True,
                problem="MP2-02",
            ),
            dict(
                key="p04_scenarios",
                title="P04 capital requirement by scenario",
                wb=r("MP2") / "notebook_04_workbook.xlsx",
                sheet="Scenario Results",
                x="scenario",
                y=["total_capital_requirement"],
                money=True,
                problem="MP2-04",
            ),
            dict(
                key="p05_hhi",
                title="P05 HHI points by dimension",
                wb=r("MP2") / "notebook_05_workbook.xlsx",
                sheet="HHI by Dimension",
                x="dimension",
                y=["hhi_points"],
                problem="MP2-05",
            ),
        ]
    if unit == "MP3":
        return [
            dict(
                key="seg_power",
                title="Default-rate spread by segmentation axis",
                wb=SUITE_WB,
                sheet="MP3 Segmentation Power",
                x="Axis",
                y=["Real Spread"],
                pct=True,
                problem="MP3-05",
            ),
            dict(
                key="p01_tiers",
                title="P01 real default rate by risk tier",
                wb=r("MP3") / "notebook_01_workbook.xlsx",
                sheet="Tier Aggregation",
                x="RISK_TIER",
                y=["real_default_rate", "mean_pd"],
                pct=True,
                problem="MP3-01",
            ),
            dict(
                key="p02_segments",
                title="P02 bureau segments: real default rate",
                wb=r("MP3") / "notebook_02_workbook.xlsx",
                sheet="Segment Aggregation",
                x=None,
                y=["real_default_rate"],
                pct=True,
                problem="MP3-02",
            ),
            dict(
                key="p04_segments",
                title="P04 utilization segments: real default rate",
                wb=r("MP3") / "notebook_04_workbook.xlsx",
                sheet="Segment Aggregation",
                x=None,
                y=["real_default_rate"],
                pct=True,
                problem="MP3-04",
            ),
        ]
    if unit == "MP4":
        return [
            dict(
                key="coverage",
                title="Behavioural coverage of the applicant base",
                wb=SUITE_WB,
                sheet="MP4 Behavioral Coverage",
                x="Problem",
                y=["Coverage Fraction"],
                pct=True,
                problem="MP4-05",
            ),
            dict(
                key="p02_patterns",
                title="P02 payment patterns: real default rate",
                wb=r("MP4") / "notebook_02_workbook.xlsx",
                sheet="Pattern Profiles",
                x="pattern",
                y=["real_default_rate"],
                pct=True,
                problem="MP4-02",
            ),
            dict(
                key="p05_lift",
                title="P05 top-decile lift: composite vs naive",
                wb=r("MP4") / "notebook_05_workbook.xlsx",
                sheet="Top Decile Comparison",
                x="method",
                y=["lift"],
                problem="MP4-05",
            ),
            dict(
                key="p01_deciles",
                title="P01 calibration by decile",
                wb=r("MP4") / "notebook_01_workbook.xlsx",
                sheet="Decile Calibration",
                x=None,
                y=None,
                type="line",
                pct=True,
                problem="MP4-01",
            ),
        ]
    if unit == "MP5":
        return [
            dict(
                key="p02_cfar",
                title="P02 Cash-Flow-at-Risk by horizon",
                wb=r("MP5") / "notebook_02_workbook.xlsx",
                sheet="CFaR by Horizon",
                x="Horizon (days)",
                y=["5th Pct CFaR", "Median Expected"],
                money=True,
                problem="MP5-02",
            ),
            dict(
                key="p03_rlcp",
                title="P03 Retail Liquidity Coverage Proxy by horizon",
                wb=r("MP5") / "notebook_03_workbook.xlsx",
                sheet="RLCP by Horizon",
                x="Horizon (days)",
                y=["RLCP"],
                problem="MP5-03",
            ),
            dict(
                key="p05_scenarios",
                title="P05 90-day stressed collections by scenario",
                wb=r("MP5") / "notebook_05_workbook.xlsx",
                sheet="Scenarios (90d)",
                x="Scenario",
                y=["90d Stressed Collections"],
                money=True,
                problem="MP5-05",
            ),
            dict(
                key="p04_segments",
                title="P04 prepayment segments",
                wb=r("MP5") / "notebook_04_workbook.xlsx",
                sheet="Segment Profile",
                x=None,
                y=None,
                problem="MP5-04",
            ),
        ]
    return [
        dict(
            key="mp_benefit",
            title="Annual illustrative benefit by Mega Project",
            wb=SUITE_WB,
            sheet="Mega Project Rollup",
            x="Mega Project",
            y=["Annual Benefit USD"],
            money=True,
        ),
        dict(
            key="roi",
            title="Suite cumulative illustrative benefit",
            wb=SUITE_WB,
            sheet="Suite ROI Timeline",
            x="horizon",
            y=["cumulative_usd"],
            type="line",
            money=True,
        ),
        dict(
            key="mp_problems",
            title="Problems available and recommended",
            wb=SUITE_WB,
            sheet="Mega Project Rollup",
            x="Mega Project",
            y=["Problems Available", "Recommended"],
        ),
    ]


def resolve_chart(spec: dict) -> tuple[pd.DataFrame, str, list[str]] | None:
    """The saved table and the x / y columns; None when the sheet is missing (the chart is then not drawn)."""
    if not spec["wb"].exists() or not _sheet_exists(spec["wb"], spec["sheet"]):
        return None
    df = frame(spec["wb"], spec["sheet"])
    if spec.get("head"):
        df = df.head(spec["head"])
    x = spec.get("x") or df.columns[0]
    num = [c for c in df.columns if c != x and pd.api.types.is_numeric_dtype(df[c])]
    y = spec.get("y") or num[:2]
    y = [c for c in y if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    if not y:
        return None
    return df, str(x), y


def render_png(spec: dict, df: pd.DataFrame, x: str, y: list[str], path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter

    pal = ["#0f9f6e", "#65a30d", "#0e7490", "#b45309", "#7c3aed"]
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=130)
    xs = [str(v) if len(str(v)) <= 22 else str(v)[:21] + "…" for v in df[x]]
    if spec.get("type") == "line":
        for i, c in enumerate(y):
            ax.plot(xs, df[c], marker="o", color=pal[i % 5], label=c, linewidth=2)
    else:
        w = 0.8 / len(y)
        for i, c in enumerate(y):
            ax.bar([j + i * w - 0.4 + w / 2 for j in range(len(xs))], df[c], width=w, color=pal[i % 5], label=c)
        ax.set_xticks(range(len(xs)))
        ax.set_xticklabels(xs)
    if spec.get("pct"):
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{100 * v:.1f}%"))
    elif spec.get("money"):
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: money(v)))
    ax.set_title(spec["title"], fontsize=12, color="#064e3b", fontweight="bold", loc="left")
    ax.grid(axis="y", color="#e3ebe7")
    ax.spines[["top", "right"]].set_visible(False)
    plt.setp(
        ax.get_xticklabels(), rotation=30 if len(xs) > 4 else 0, ha="right" if len(xs) > 4 else "center", fontsize=8
    )
    if len(y) > 1:
        ax.legend(frameon=False, fontsize=8)
    fig.text(0.01, 0.005, f"Source: {_rel(spec['wb'])} - sheet {spec['sheet']}", fontsize=6.5, color="#55625c")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Software": None})
    plt.close(fig)
    return path


def _unique_title(title: str, used: set) -> str:
    t = re.sub(r"[\[\]:*?/\\]", "-", title)[:31]
    i = 2
    while t.lower() in used:
        t = f"{t[:28]} {i}"
        i += 1
    used.add(t.lower())
    return t


# --------------------------------------------------------------------------------------------- feeds
def data_source(unit: str, files: list[str]) -> dict:
    r = results()
    base = {(b["Mega Project"], b["Field"]): b["Real Value"] for b in _rows(SUITE_WB, "Real Baselines By MP")}
    scope = f"{r['n_applicants']:,} applications (application_train) and their bureau, previous-application and instalment history"
    if unit == "MP5":
        scope += f"; Mega Project 5 works on the {int(float(base[('MP5', 'n_applicants')])):,} applicants with instalment history"
    about = (
        "Home Credit Default Risk (Kaggle competition data, Home Credit Group). The notebooks ran on the full data on the "
        "owner's laptop and saved their results as Excel workbooks; this report reads only those saved workbooks. The "
        "raw Kaggle files are not in the repository (competition terms) and nothing here is recomputed from them."
    )
    table = pd.DataFrame(
        [
            {
                "item": "Dataset",
                "detail": "Home Credit Default Risk - Kaggle competition (https://www.kaggle.com/c/home-credit-default-risk)",
            },
            {"item": "Scope", "detail": scope},
            {"item": "Source of truth", "detail": "The notebooks' saved workbooks: " + "; ".join(files)},
            {
                "item": "Money",
                "detail": "US dollars as the notebooks label them, shown in B/M/K shorthand next to the full figure",
            },
            {
                "item": "Benefit figures",
                "detail": "Illustrative run-rates from documented ASSUMPTION unit costs in each notebook - never added to cost context or portfolio scale",
            },
            {
                "item": "Limitations",
                "detail": "Historical competition data, one snapshot; Mega Project 4 notebooks did not save named integrity checks",
            },
        ]
    )
    return {
        "footer": "Data: Home Credit Default Risk (Kaggle) - figures read from the notebooks' saved workbooks",
        "about_title": "About the data",
        "about": about,
        "facts": [
            {"label": "Applications", "value": f"{r['n_applicants']:,}"},
            {"label": "Mega Projects", "value": str(r["n_mega_projects"])},
            {"label": "Problems", "value": str(r["n_problems"])},
            {"label": "Saved workbooks read", "value": str(len(files))},
        ],
        "table": table,
    }


def _records(df: pd.DataFrame) -> dict:
    d = df.astype(object).where(df.notna(), None)
    return {"cols": [str(c) for c in d.columns], "rows": json.loads(d.to_json(orient="records"))}


def build_feed(unit: str, chart_dir: Path | None) -> dict:
    r = results()
    if unit == "SUITE":
        probs = [p for mp in MP_DIRS for p in problems(mp)]
        title = "Home Credit RiskIQ Enterprise Suite - Executive Roll-up"
        subtitle = "Five Mega Projects, 25 business problems, one roll-up read from the saved workbooks"
    else:
        probs = problems(unit)
        name, question = MP_INFO[unit]
        title = f"Mega Project {unit[-1]} - {name}"
        subtitle = question
    xchecks = [c for c in cross_checks() if unit == "SUITE" or c["Mega Project"] == unit]
    suite_checks = _rows(SUITE_WB, "Suite Consistency Checks") if unit == "SUITE" else []
    met = (
        sum(p["checks_met"] for p in probs)
        + sum(c["Result"] == "PASS" for c in xchecks)
        + sum(c["Result"] == "PASS" for c in suite_checks)
    )
    total = sum(p["checks_total"] for p in probs) + len(xchecks) + len(suite_checks)
    n_rec = sum(p["verdict_group"] == "Recommended" for p in probs)
    mp_row = {m["name"].split(" - ")[0].replace("Mega Project ", "MP"): m for m in r["mega_projects"]}
    annual = r["annual_benefit_usd"] if unit == "SUITE" else mp_row[unit]["annual_benefit_usd"]

    kpis = []
    if unit == "SUITE":
        kpis += [
            {
                "label": "Problems recommended",
                "value": f"{r['n_recommended']} of {r['n_problems']} problems",
                "note": "Suite Rollup Summary",
                "tone": "good" if r["n_recommended"] == r["n_problems"] else "warning",
            },
            {
                "label": "Annual illustrative benefit",
                "value": money(annual),
                "note": f"${annual:,.0f} - sum of the five Mega Projects (ASSUMPTION-based unit costs)",
            },
            {
                "label": "5-year cumulative (illustrative)",
                "value": money(r["five_year_benefit_usd"]),
                "note": "Suite ROI Timeline - flat run-rate ASSUMPTION",
            },
            {
                "label": "Documented checks met",
                "value": f"{met} of {total}",
                "note": "integrity + cross-notebook + suite checks",
                "tone": "good" if met == total else "warning",
            },
        ]
        for mp in MP_DIRS:
            m = mp_row[mp]
            kpis.append(
                {
                    "label": f"{mp} {MP_INFO[mp][0]}",
                    "value": f"{m['recommended']} of {m['problems']} recommended",
                    "note": f"annual benefit {money(m['annual_benefit_usd'])}",
                }
            )
    else:
        kpis += [
            {
                "label": "Problems recommended",
                "value": f"{n_rec} of {len(probs)} problems",
                "note": "deployment / analysis verdicts",
                "tone": "good" if n_rec == len(probs) else "warning",
            },
            {
                "label": "Documented checks met",
                "value": f"{met} of {total}",
                "note": "integrity + cross-notebook checks",
                "tone": "good" if met == total else "warning",
            },
            {
                "label": "Annual illustrative benefit",
                "value": money(annual),
                "note": f"${annual:,.2f} - ASSUMPTION-based unit costs",
            },
        ]
        for p in probs:
            kpis.append(
                {
                    "label": f"P{p['problem_id'][-2:]} {p['title']}",
                    "value": p["key_result"],
                    "note": p["verdict"],
                    "tone": "good" if p["verdict_group"] == "Recommended" else "warning",
                }
            )

    tables: dict[str, dict] = {}
    used: set = set()
    files: set = {_rel(SUITE_WB)}
    for mp in sorted({p["unit"] for p in probs}):
        fname = "notebook_06_workbook.xlsx" if mp == "MP5" else f"{mp.lower()}_executive_report.xlsx"
        files.add(_rel(_reports(mp) / fname))
    for p in probs:
        if p["checks_source"].endswith("sheet Integrity Checks"):
            files.add(p["checks_source"].split(" - ")[0])

    def add_table(key: str, title: str, df: pd.DataFrame, source: str) -> str:
        tables[key] = {"title": _unique_title(title, used), "df": df.reset_index(drop=True), "source": source}
        return key

    pcols = [
        "problem_id",
        "unit",
        "problem",
        "method",
        "verdict",
        "verdict_group",
        "checks",
        "headline",
        "financial_kind",
        "financial_label",
        "financial_usd",
    ]
    add_table(
        "problems",
        "Problems",
        pd.DataFrame([{c: p[c] for c in pcols} for p in probs]),
        "results_feed.problems + All-Problem Financial Impact",
    )
    score = pd.DataFrame(
        [
            {
                "problem_id": p["problem_id"],
                "unit": p["unit"],
                "problem": p["problem"],
                "met": p["checks_met"],
                "total": p["checks_total"],
                "all_met": p["checks_met"] == p["checks_total"] and p["checks_total"] > 0,
                "source": p["checks_source"],
            }
            for p in probs
        ]
        + [
            {
                "problem_id": f"{c['Mega Project']} cross",
                "unit": c["Mega Project"],
                "problem": f"Cross-notebook: {c['Check']}",
                "met": int(c["Result"] == "PASS"),
                "total": 1,
                "all_met": c["Result"] == "PASS",
                "source": f"{_rel(SUITE_WB)} - sheet Cross-Notebook Checks By MP",
            }
            for c in xchecks
        ]
        + [
            {
                "problem_id": "SUITE",
                "unit": "SUITE",
                "problem": f"Suite consistency: {c['Check']}",
                "met": int(c["Result"] == "PASS"),
                "total": 1,
                "all_met": c["Result"] == "PASS",
                "source": f"{_rel(SUITE_WB)} - sheet Suite Consistency Checks",
            }
            for c in suite_checks
        ]
    )
    add_table("scorecard", "Documented checks scorecard", score, "saved workbooks")
    named = [dict(problem_id=p["problem_id"], **c) for p in probs for c in p["named_checks"]]
    if named:
        add_table(
            "named_checks", "Named integrity checks", pd.DataFrame(named), "notebook workbooks - sheet Integrity Checks"
        )
    if unit == "SUITE":
        add_table(
            "mp_rollup",
            "Mega Project roll-up",
            frame(SUITE_WB, "Mega Project Rollup"),
            f"{_rel(SUITE_WB)} - Mega Project Rollup",
        )
        add_table(
            "roi", "Suite ROI timeline", frame(SUITE_WB, "Suite ROI Timeline"), f"{_rel(SUITE_WB)} - Suite ROI Timeline"
        )
        add_table(
            "fin",
            "All-problem financial impact",
            frame(SUITE_WB, "All-Problem Financial Impact"),
            f"{_rel(SUITE_WB)} - All-Problem Financial Impact",
        )

    sections = []
    charts_html: list[dict] = []
    excel_charts: dict = {}
    by_problem: dict[str, list[str]] = {}
    for spec in chart_specs(unit):
        got = resolve_chart(spec)
        if got is None:
            continue
        df, x, y = got
        files.add(_rel(spec["wb"]))
        key = add_table("c_" + spec["key"], spec["title"], df, f"{_rel(spec['wb'])} - sheet {spec['sheet']}")
        charts_html.append(
            {
                "id": "ch_" + spec["key"],
                "title": spec["title"],
                "source": f"Source: {_rel(spec['wb'])} - sheet {spec['sheet']}",
                "type": spec.get("type", "bar"),
                "x": [str(v) for v in df[x]],
                "pct": bool(spec.get("pct")),
                "money": bool(spec.get("money")),
                "series": [{"name": c, "data": [None if pd.isna(v) else float(v) for v in df[c]]} for c in y],
            }
        )
        cols = list(df.columns)
        excel_charts[tables[key]["title"]] = {
            "title": spec["title"],
            "type": spec.get("type", "bar"),
            "cat_col": cols.index(x) + 1,
            "series_cols": [cols.index(c) + 1 for c in y],
            "anchor": "L2",
        }
        png = (chart_dir or PACKS / unit / "charts") / f"{unit}_{spec['key']}.png"
        if chart_dir is not None:
            render_png(spec, df, x, y, png)
        by_problem.setdefault(spec.get("problem", unit), []).append(str(png))
        by_problem.setdefault(spec.get("problem", unit), []).append("table:" + key)

    def chart_paths(k: str) -> list[str]:
        return [c for c in by_problem.get(k, []) if not c.startswith("table:")]

    def table_keys(k: str) -> list[str]:
        return [c[6:] for c in by_problem.get(k, []) if c.startswith("table:")]

    if unit == "SUITE":
        sections.append(
            {
                "title": "Suite summary",
                "bullets": [
                    f"{r['n_recommended']} of {r['n_problems']} problems recommended across the {r['n_mega_projects']} Mega Projects (Suite Rollup Summary).",
                    f"Suite-wide total annual illustrative benefit run-rate: ${annual:,.0f} ({money(annual)}) - the sum of each Mega Project's own run-rate; "
                    f"5-year cumulative {money(r['five_year_benefit_usd'])} at a flat run-rate (ASSUMPTION).",
                    f"Documented checks met: {met} of {total} ({DOCUMENTED})",
                    f"Suite consistency checks {r['suite_checks_pass']}/{r['suite_checks_total']} PASS; cross-notebook checks {r['cross_checks_pass']}/{r['cross_checks_total']} PASS.",
                ],
                "charts": chart_paths("SUITE"),
                "tables": ["mp_rollup"] + table_keys("SUITE"),
            }
        )
        for mp in MP_DIRS:
            m = mp_row[mp]
            bl = [
                f"{mp} - {m['name']}: {m['recommended']} of {m['problems']} problems recommended, annual illustrative benefit {money(m['annual_benefit_usd'])} (${m['annual_benefit_usd']:,.2f})."
            ]
            bl += [f"{p['problem']}: {p['headline']} - {p['verdict']}" for p in probs if p["unit"] == mp]
            sections.append({"title": f"{mp} - {MP_INFO[mp][0]}", "bullets": bl, "charts": [], "tables": []})
        sections.append(
            {
                "title": "Documented checks scorecard",
                "bullets": [f"{met} of {total} documented checks met.", DOCUMENTED],
                "charts": [],
                "tables": ["scorecard"],
            }
        )
        recs = recs_for("SUITE", None, "SUITE")
    else:
        sections.append(
            {
                "title": f"{unit} summary",
                "bullets": [
                    f"Question: {MP_INFO[unit][1]}",
                    f"{n_rec} of {len(probs)} problems recommended; documented checks met: {met} of {total}.",
                    f"Annual illustrative benefit run-rate {money(annual)} (${annual:,.2f}), from documented ASSUMPTION unit costs (suite workbook, Mega Project Rollup).",
                ]
                + [f"Cross-notebook check {c['Check']}: {c['Result']}" for c in xchecks],
                "charts": chart_paths(unit),
                "tables": ["problems"] + table_keys(unit),
            }
        )
        recs = []
        for p in probs:
            fin = ""
            if p["financial_usd"] is not None:
                fin = f"{'Benefit' if p['financial_kind'] == 'benefit' else 'Cost context'}: {p['financial_label']} - ${p['financial_usd']:,.2f} ({money(p['financial_usd'])})"
            bl = [
                f"{p['problem']}: {p['headline']}",
                f"Method: {p['method']}",
                f"Verdict: {p['verdict']}",
                f"Documented integrity checks: {p['checks']} ({p['checks_source']})",
            ] + ([fin] if fin else [])
            rr = recs_for(unit, p["problem_id"][-2:], p["problem_id"])
            files.update(x["evidence"].split(" - ")[0] for x in rr)
            bl += [f"SMART action: {x['title']}" for x in rr]
            recs += rr
            sections.append(
                {
                    "title": p["problem"],
                    "bullets": bl,
                    "charts": chart_paths(p["problem_id"]),
                    "tables": table_keys(p["problem_id"]),
                }
            )
        sections.append(
            {
                "title": "Documented checks scorecard",
                "bullets": [f"{met} of {total} documented checks met.", DOCUMENTED],
                "charts": [],
                "tables": ["scorecard"] + (["named_checks"] if named else []),
            }
        )

    assumptions = [
        "Benefit figures are ILLUSTRATIVE run-rates built from documented ASSUMPTION unit costs in each notebook; they are not booked savings.",
        "BENEFIT, COST CONTEXT and PORTFOLIO SCALE are different kinds of number and are never added together.",
        "Multi-year figures hold the run-rate flat (no growth, no compounding) - ASSUMPTION, as the roll-up workbooks state.",
        "Charts are drawn only from tables the notebooks saved; anything that would need the raw Kaggle data is not drawn.",
    ]
    if unit == "MP4":
        assumptions.append(
            "Mega Project 4's notebooks did not save named integrity checks; its scorecard counts only its cross-notebook checks."
        )
    footer = [
        f"{title} - generated by scripts/build_report_packs.py from the saved workbooks (one feed for every format).",
        f"Repository: {REPO}",
    ]
    feed = {
        "code": unit,
        "title": title,
        "subtitle": subtitle,
        "verdict": f"{n_rec if unit != 'SUITE' else r['n_recommended']} of {len(probs)} problems recommended - {met} of {total} documented checks met",
        "verdict_tone": "good" if n_rec == len(probs) else "warning",
        "meta": ["Home Credit RiskIQ Enterprise Suite", "Source: saved notebook workbooks", f"{len(probs)} problems"],
        "headline": (
            f"{title}: {n_rec} of {len(probs)} problems recommended, {met} of {total} documented checks met, "
            f"annual illustrative benefit {money(annual)}."
        ),
        "kpis": kpis,
        "sections": sections,
        "tables": tables,
        "assumptions": assumptions,
        "footer": footer,
        "capital_note": "",
        "recommendations": recs,
        "data_source": data_source(unit, sorted(files)),
        "powerbi_guide": powerbi_guide(unit, title),
        "_excel_charts": excel_charts,
        "_scorecard": {"met": met, "total": total},
        "_problems": probs,
        "_annual": annual,
    }
    feed["html"] = {
        "title": title,
        "subtitle": subtitle,
        "verdict": feed["verdict"],
        "verdict_tone": feed["verdict_tone"],
        "meta": feed["meta"],
        "headline": feed["headline"],
        "kpis": kpis,
        "domains": {
            "unit": sorted({p["unit"] for p in probs} | {s["unit"] for s in score.to_dict("records")}),
            "verdict": ["Recommended", "Needs review"],
        },
        "problems": _records(tables["problems"]["df"]),
        "scorecard": dict(_records(score), note=f"{met} of {total} {DOCUMENTED}"),
        "charts": charts_html,
        "tables": [dict(_records(t["df"]), title=t["title"], source=t["source"]) for t in tables.values()],
    }
    for rec in recs:
        rec.setdefault("unit", unit)
    return feed


def powerbi_guide(unit: str, title: str) -> str:
    return (
        f"# {unit} Power BI build guide\n\n"
        f"`{unit}_Power_BI_Dashboard.pbix` is an EMPTY PLACEHOLDER file, not a dashboard. Open Power BI Desktop, build the "
        "pages below from the CSV files in `data/`, and save over the placeholder.\n\n"
        "## Star schema\n"
        f"- Fact: `{unit}_fact_problems.csv` (one row per problem: verdict, checks, headline, financial line).\n"
        f"- `{unit}_kpis.csv` (report KPIs - the same values as every other format), `{unit}_scorecard.csv` (documented checks),\n"
        "  one CSV per saved table (`c_*`), `*_smart_recommendations.csv` and `*_data_source.csv`.\n"
        "- Relationship: `problem_id` (fact) 1-to-many `problem_id` (scorecard, named_checks).\n\n"
        "## Pages\n"
        "1. Overview - KPI cards from the kpis table; slicers on unit and verdict_group.\n"
        "2. Problems - table visual of the fact table; conditional formatting on verdict_group.\n"
        "3. Checks - stacked bar of met vs total by problem_id.\n"
        "4. Charts - one visual per `c_*` table (the same charts as the HTML report).\n"
        f"5. Same truth - a text box with the content SHA-256 printed in the {title} report footer.\n"
    )


# --------------------------------------------------------------------------------------------- serialisation
def feed_json(feed: dict) -> dict:
    """The feed as committed JSON (tables as records) - what --check compares."""
    out = {
        k: v
        for k, v in feed.items()
        if not k.startswith("_") and k not in ("tables", "data_source", "html", "powerbi_guide")
    }
    out["sections"] = [
        dict(sec, charts=[f"docs/reports/{feed['code']}/charts/{Path(c).name}" for c in sec.get("charts", [])])
        for sec in feed["sections"]
    ]
    out["tables"] = {
        k: dict(title=t["title"], source=t["source"], **_records(t["df"])) for k, t in feed["tables"].items()
    }
    ds = dict(feed["data_source"])
    ds["table"] = _records(ds["table"])
    out["data_source"] = ds
    return out


def rollup_json(feed: dict) -> dict:
    probs = feed["_problems"]
    return {
        "unit": feed["code"],
        "title": feed["title"],
        "content_sha256": feed["content_sha256"],
        "n_problems": len(probs),
        "n_recommended": sum(p["verdict_group"] == "Recommended" for p in probs),
        "annual_benefit_usd": feed["_annual"],
        "documented_checks_met": feed["_scorecard"]["met"],
        "documented_checks_total": feed["_scorecard"]["total"],
        "kpis": [{"label": k["label"], "value": k["value"]} for k in feed["kpis"]],
        "problems": [
            {k: p[k] for k in ("problem_id", "problem", "verdict", "verdict_group", "checks", "headline", "key_result")}
            for p in probs
        ],
    }


def rollup_summary(unit_rolls: dict[str, dict], suite: dict) -> dict:
    r = results()
    checks = {
        "problems_sum_equals_suite": sum(u["n_problems"] for u in unit_rolls.values()) == r["n_problems"],
        "recommended_sum_equals_suite": sum(u["n_recommended"] for u in unit_rolls.values()) == r["n_recommended"],
        "annual_benefit_sum_equals_suite": abs(
            sum(u["annual_benefit_usd"] for u in unit_rolls.values()) - r["annual_benefit_usd"]
        )
        < 0.01,
        "problem_checks_sum_equals_suite": sum(u["documented_checks_met"] for u in unit_rolls.values())
        + r["suite_checks_pass"]
        == suite["documented_checks_met"],
        "suite_headlines_equal_unit_headlines": [p["headline"] for u in unit_rolls.values() for p in u["problems"]]
        == [p["headline"] for p in suite["problems"]],
    }
    return {
        "suite": suite,
        "units": {
            k: {
                kk: v[kk]
                for kk in (
                    "title",
                    "content_sha256",
                    "n_problems",
                    "n_recommended",
                    "annual_benefit_usd",
                    "documented_checks_met",
                    "documented_checks_total",
                )
            }
            for k, v in unit_rolls.items()
        },
        "rollup_equals_units": checks,
        "documented_checks": f"{suite['documented_checks_met']} of {suite['documented_checks_total']} documented checks met",
        "note": DOCUMENTED,
    }


def unit_dir(unit: str) -> Path:
    return ROLLUP_DIR if unit == "SUITE" else ROOT / MP_DIRS[unit]


def pack_paths(unit: str, out_root: Path) -> dict:
    d = out_root / unit
    name = f"{unit}_Executive_Report"
    return {
        "word": d / "word" / f"{name}.docx",
        "excel": d / "excel" / f"{name}.xlsx",
        "pptx": d / "powerpoint" / f"{name}.pptx",
        "pdf": d / "pdf" / f"{name}.pdf",
        "html": d / "html" / f"{name}.html",
        "powerbi_dir": d / "powerbi",
        "pbix_name": f"{unit}_Power_BI_Dashboard.pbix",
        "charts": d / "charts",
    }


def render(feed: dict, out_root: Path) -> dict:
    from src.reporting import exec_report as er

    paths = pack_paths(feed["code"], out_root)
    for k in ("word", "excel", "pptx", "pdf", "html"):
        paths[k].parent.mkdir(parents=True, exist_ok=True)
    f = copy.copy(feed)
    fact = f["tables"]["problems"]["df"]
    written = er.build_all(f, paths, rows=None, excel_charts=f["_excel_charts"], template="hc_report.html")
    data = paths["powerbi_dir"] / "data"
    fact.to_csv(data / f"{f['code']}_fact_problems.csv", index=False)
    return written


def reports_readme(unit: str, feed: dict) -> str:
    rel = "../.." if unit != "SUITE" else "../.."
    lines = [
        f"# {feed['title']} - reports",
        "",
        f"**[▶ Open the live interactive report]({SITE}/reports/{unit}/html/{unit}_Executive_Report.html)**  ",
        "GitHub shows HTML files as source code, so open the live report from the link above.",
        "",
        "| Format | File in this repository | On the live site |",
        "|---|---|---|",
    ]
    for label, sub, ext, verb in FORMATS:
        f = f"{unit}/{sub}/{unit}_Executive_Report.{ext}"
        lines.append(f"| {label} | [docs/reports/{f}]({rel}/docs/reports/{f}) | [{verb}]({SITE}/reports/{f}) |")
    pb = f"{unit}/powerbi/{unit}_Power_BI_Dashboard.pbix"
    lines.append(
        f"| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/{unit}/powerbi/]({rel}/docs/reports/{unit}/powerbi/) | [download]({SITE}/reports/{pb}) |"
    )
    lines += [
        "",
        f"All six formats come from one feed (`{_rel(unit_dir(unit) / 'artifacts' / (unit + '_feed.json'))}`) and print the same content "
        f"SHA-256 `{feed['content_sha256'][:16]}`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop "
        f"from the CSVs with `{unit}_PowerBI_build_guide.md` and save over it.",
        "",
        "Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).",
        "",
    ]
    return "\n".join(lines)


def unit_artifacts(feed: dict) -> dict[Path, str]:
    """Text files written into the unit folder (compared by --check)."""
    unit = feed["code"]
    d = unit_dir(unit)
    out: dict[Path, str] = {}
    out[d / "artifacts" / f"{unit}_feed.json"] = (
        json.dumps(feed_json(feed), indent=1, ensure_ascii=False, default=str) + "\n"
    )
    out[d / "artifacts" / f"{unit}_scorecard.csv"] = feed["tables"]["scorecard"]["df"].to_csv(
        index=False, lineterminator="\n"
    )
    out[d / "reports" / "README.md"] = reports_readme(unit, feed)
    if unit != "SUITE":
        out[d / "config" / f"{unit}_policy.json"] = (
            json.dumps(unit_policy(unit, feed), indent=1, ensure_ascii=False) + "\n"
        )
        out[d / "docs" / "README.md"] = (
            f"# {unit} unit documentation\n\nThe unit model cards live in [`../model_cards/`](../model_cards/) (one per problem plus "
            "the executive roll-up) - kept there because notebooks, services and the site link to that path.\n\n"
            + "\n".join(f"- [{c.name}](../model_cards/{c.name})" for c in sorted((d / "model_cards").glob("*.md")))
            + "\n"
        )
        out[d / "models" / "README.md"] = (
            f"# {unit} models (pointer)\n\nTrained bundles are written by the notebooks to "
            "[`../decision_engine/artifacts/`](../decision_engine/artifacts/) with a `.sha256` sidecar that every scoring service checks "
            "before loading. They are git-ignored (DATA_PRIVACY.md): run the notebooks on the Kaggle data to create them; CI uses "
            "synthetic fixture bundles from `scripts/generate_ci_fixture_bundles.py`. The inventory is in "
            "[`governance/model_inventory.json`](../../governance/model_inventory.json).\n"
        )
    readme = d / "README.md"
    out[readme] = _with_block(readme.read_text(encoding="utf-8") if readme.exists() else "", layout_block(unit, feed))
    return out


def layout_block(unit: str, feed: dict) -> str:
    rows = [
        ("README.md", "this file"),
        (
            "config/",
            (
                f"`{unit}_policy.json` - documented checks, monitoring thresholds and notebook assumptions (not a frozen pre-registration)"
                if unit != "SUITE"
                else "-"
            ),
        ),
        (
            "artifacts/",
            f"`{unit}_feed.json` (the one report feed) and `{unit}_scorecard.csv`"
            + (
                " plus `<unit>_rollup.json` per Mega Project and `SUITE_rollup_summary.json`" if unit == "SUITE" else ""
            ),
        ),
        ("docs/", "pointer to `model_cards/`" if unit != "SUITE" else "-"),
        ("models/", "pointer to `decision_engine/artifacts/` (git-ignored bundles)" if unit != "SUITE" else "-"),
        (
            "notebooks/",
            (
                "the problem notebooks and the executive-report notebook"
                if unit != "SUITE"
                else "`00_suite_executive_rollup.ipynb` (this folder)"
            ),
        ),
        ("reports/", f"[README](reports/README.md) - every format live on Pages; files in `docs/reports/{unit}/`"),
    ]
    lines = (
        [
            "## Unit layout and one-feed reports",
            "",
            f"**{feed['verdict']}**. "
            f"[▶ Live interactive report]({SITE}/reports/{unit}/html/{unit}_Executive_Report.html) · "
            f"[all formats](reports/README.md)",
            "",
            "| Folder | Holds |",
            "|---|---|",
        ]
        + [f"| `{a}` | {b} |" for a, b in rows]
        + [
            "",
            "The report pack (Word, Excel, PowerPoint, PDF, interactive HTML, Power BI placeholder) is generated from the saved "
            "workbooks by `scripts/build_report_packs.py`; every format prints the same content SHA-256. See "
            "[PROJECT_STRUCTURE.md](../PROJECT_STRUCTURE.md) for how this maps onto the suite.",
        ]
    )
    return "\n".join(lines)


def _with_block(text: str, block: str) -> str:
    start, end = "<!-- UNIT-LAYOUT:START (generated by scripts/build_report_packs.py) -->", "<!-- UNIT-LAYOUT:END -->"
    new = f"{start}\n{block}\n{end}"
    if start in text:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: new, text, flags=re.S)
    return text.rstrip("\n") + "\n\n" + new + "\n"


def unit_policy(unit: str, feed: dict) -> dict:
    """The thresholds and checks the unit's notebooks documented (nothing new is set here)."""
    mon = sorted((ROOT / MP_DIRS[unit] / "monitoring").glob("*_config.json"))
    assumptions = []
    for p in sorted(_reports(unit).glob("notebook_0[1-5]_workbook.xlsx")):
        for row in _rows(p, "Assumptions"):
            vals = list(row.values())
            assumptions.append(
                {
                    "notebook": p.name[9:11],
                    "label": str(vals[0]),
                    "value": str(vals[1]) if len(vals) > 1 else "",
                    "source_note": str(vals[2]) if len(vals) > 2 else "",
                }
            )
    return {
        "unit": unit,
        "status": "documented thresholds and checks - not a frozen pre-registration",
        "documented_checks": [
            {
                "problem_id": r["problem_id"],
                "check": r["problem"],
                "met": int(r["met"]),
                "total": int(r["total"]),
                "source": r["source"],
            }
            for r in feed["tables"]["scorecard"]["df"].to_dict("records")
        ],
        "monitoring_thresholds": {p.name: json.loads(p.read_text(encoding="utf-8")).get("thresholds", {}) for p in mon},
        "notebook_assumptions": assumptions,
    }


# Notebook-generated dashboards that predate the saved results (they showed an earlier run's figures - see
# governance/correction_register.csv). They now forward to the unit's one-feed report built from the saved results;
# re-running the named notebook on the laptop writes a full dashboard here again and the consistency check covers it.
SUPERSEDED = {
    "docs/dashboards/mp4_executive_dashboard.html": (
        "MP4",
        "04_mega_project_4_delinquency_prevention/notebooks/06_mp4_executive_report.ipynb",
    ),
    "docs/dashboards/00_suite_executive_dashboard.html": (
        "SUITE",
        "00_executive_rollup_report/00_suite_executive_rollup.ipynb",
    ),
}


def superseded_page(unit: str, notebook: str) -> str:
    target = f"../reports/{unit}/html/{unit}_Executive_Report.html"
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        f'<meta http-equiv="refresh" content="0; url={target}"><link rel="canonical" href="{target}">'
        f"<title>{unit} executive report</title><style>body{{font-family:system-ui,sans-serif;background:#04291f;color:#e8f3ee;"
        "padding:40px;line-height:1.5}a{color:#a3e635}</style></head><body>"
        f"<h1>{unit} executive report</h1><p>This dashboard now opens the {unit} report built from the saved results: "
        f'<a href="{target}">{target}</a>.</p><p>The earlier notebook-generated dashboard showed figures from an older run '
        "that differed from the saved workbooks (recorded in governance/correction_register.csv; it remains in the git "
        f"history). Re-running <code>{notebook}</code> on the machine that holds the notebooks' JSON summaries writes a "
        "full dashboard here again.</p></body></html>\n"
    )


def build(units: list[str], out_root: Path, render_formats: bool, write: bool = True) -> dict[Path, str]:
    """Build feeds (and optionally every format); returns the text files that belong in the repository."""
    from src.reporting import exec_report as er

    texts: dict[Path, str] = {}
    feeds = {}
    for u in UNITS:
        chart_dir = pack_paths(u, out_root)["charts"] if render_formats and u in units else None
        f = build_feed(u, chart_dir)
        er.stamp(f)
        feeds[u] = f
    rolls = {u: rollup_json(feeds[u]) for u in UNITS[:-1] if u in feeds}
    for u in units:
        texts.update(unit_artifacts(feeds[u]))
        if render_formats:
            render(feeds[u], out_root)
    if set(rolls) == set(UNITS[:-1]) and "SUITE" in feeds:
        for u, ru in rolls.items():
            texts[ROLLUP_DIR / "artifacts" / f"{u}_rollup.json"] = json.dumps(ru, indent=1, ensure_ascii=False) + "\n"
        summ = rollup_summary(rolls, rollup_json(feeds["SUITE"]))
        texts[ROLLUP_DIR / "artifacts" / "SUITE_rollup_summary.json"] = (
            json.dumps(summ, indent=1, ensure_ascii=False) + "\n"
        )
        if not all(summ["rollup_equals_units"].values()):
            raise SystemExit(f"roll-up does not equal the units: {summ['rollup_equals_units']}")
    if out_root == PACKS:
        for rel, (u, nb) in SUPERSEDED.items():
            texts[ROOT / rel] = superseded_page(u, nb)
    if write:
        for p, t in texts.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(t, encoding="utf-8")
    return texts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="exit 1 if a committed feed, roll-up JSON or README is stale")
    ap.add_argument("--feeds", action="store_true", help="write feeds, roll-up JSON and READMEs only")
    ap.add_argument("--unit", choices=UNITS, action="append")
    ap.add_argument("--out", type=Path, default=PACKS)
    a = ap.parse_args()
    units = a.unit or UNITS
    if a.check:
        texts = build(UNITS, a.out, render_formats=False, write=False)
        stale = [p for p, t in texts.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
        for p in stale:
            print(f"stale: {_rel(p)} - run python scripts/build_report_packs.py")
        print(f"{len(texts) - len(stale)} of {len(texts)} generated report files are current")
        return 1 if stale else 0
    texts = build(units, a.out, render_formats=not a.feeds, write=a.out == PACKS)
    print(
        f"wrote {len(texts)} feed / roll-up / README files"
        + ("" if a.feeds else f" and every format for {', '.join(units)} under {a.out}")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
