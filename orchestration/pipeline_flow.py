"""Prefect flow that runs the suite's 31 notebooks in dependency order, plus a scheduled monitoring job.

Order: within each Mega Project the problem notebooks run in number order and the Mega Project's executive rollup
(notebook 06) runs last; Mega Project 2 needs Mega Project 1's credit-default PD, Mega Project 3 needs Mega Projects
1 and 2, and the suite rollup runs after all five. Notebooks execute in place with nbclient (outputs are written to
orchestration/runs/, the committed notebooks stay output-free).

    pip install -r requirements-ops.txt
    python orchestration/pipeline_flow.py --plan                 # print the run order (no Prefect needed)
    python orchestration/pipeline_flow.py                        # run everything (needs the Kaggle data locally)
    python orchestration/pipeline_flow.py --only MP4             # one Mega Project
    python orchestration/pipeline_flow.py --serve-monitoring     # monthly drift monitoring schedule (keeps running)

The monitoring schedule calls scripts/run_all_monitoring_jobs.py, which reports models without a baseline as
NOT_ONBOARDED instead of inventing one.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "orchestration" / "runs"
MEGA_PROJECTS = [
    ("MP1", "01_mega_project_1_underwriting_approval"),
    ("MP2", "02_mega_project_2_regulatory_capital"),
    ("MP3", "03_mega_project_3_risk_segmentation"),
    ("MP4", "04_mega_project_4_delinquency_prevention"),
    ("MP5", "05_mega_project_5_liquidity_cashflow"),
]
SUITE_ROLLUP = ROOT / "00_executive_rollup_report" / "00_suite_executive_rollup.ipynb"


def plan(only: str | None = None) -> list[Path]:
    """Notebooks in execution order."""
    order: list[Path] = []
    for code, folder in MEGA_PROJECTS:
        if only and code != only.upper():
            continue
        order += sorted((ROOT / folder / "notebooks").glob("*.ipynb"))
    if not only:
        order.append(SUITE_ROLLUP)
    return order


def run_notebook(path: Path, timeout: int = 6 * 3600) -> Path:
    import nbformat
    from nbclient import NotebookClient

    nb = nbformat.read(path, as_version=4)
    NotebookClient(
        nb, timeout=timeout, kernel_name="python3", resources={"metadata": {"path": str(path.parent)}}
    ).execute()
    out = RUNS / path.relative_to(ROOT)
    out.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, out)
    return out


def build_flows():
    from prefect import flow, task

    @task(retries=0, log_prints=True)
    def notebook_task(path: str) -> str:
        print(f"running {path}")
        return str(run_notebook(ROOT / path))

    @flow(name="home-credit-riskiq-pipeline", log_prints=True)
    def pipeline(only: str | None = None) -> list[str]:
        return [notebook_task(str(p.relative_to(ROOT))) for p in plan(only)]

    @flow(name="home-credit-riskiq-monitoring", log_prints=True)
    def monitoring() -> int:
        cmd = [sys.executable, str(ROOT / "scripts" / "run_all_monitoring_jobs.py"), "--list-only"]
        return subprocess.run(cmd, check=False).returncode

    return pipeline, monitoring


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--only", help="MP1 ... MP5")
    ap.add_argument("--serve-monitoring", action="store_true")
    a = ap.parse_args()
    if a.plan:
        for i, p in enumerate(plan(a.only), 1):
            print(f"{i:2d}. {p.relative_to(ROOT)}")
        return
    pipeline, monitoring = build_flows()
    if a.serve_monitoring:
        monitoring.serve(name="monthly-drift-monitoring", cron="0 6 1 * *")
        return
    pipeline(a.only)


if __name__ == "__main__":
    main()
