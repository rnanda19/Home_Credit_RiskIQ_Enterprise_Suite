# Project structure

How the Home Credit RiskIQ Enterprise Suite is laid out, and how it maps onto the Corporate Credit Risk IQ unit
layout (unit = one Mega Project with its five problems, plus the suite executive roll-up).

## Units

| Unit | Folder | Problems | Live report |
|---|---|---|---|
| MP1 | [`01_mega_project_1_underwriting_approval/`](01_mega_project_1_underwriting_approval/) | credit default, loan approval, credit score, repayment capacity, previous-application outcomes | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/html/MP1_Executive_Report.html) |
| MP2 | [`02_mega_project_2_regulatory_capital/`](02_mega_project_2_regulatory_capital/) | expected loss & Pillar-1 capital, RWA analytics, economic capital, macro stress, concentration | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/html/MP2_Executive_Report.html) |
| MP3 | [`03_mega_project_3_risk_segmentation/`](03_mega_project_3_risk_segmentation/) | risk tiers, bureau, repayment and utilisation segments, cross-axis synthesis | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/html/MP3_Executive_Report.html) |
| MP4 | [`04_mega_project_4_delinquency_prevention/`](04_mega_project_4_delinquency_prevention/) | early delinquency, payment patterns, revolving distress, POS/cash trajectory, intervention ranking | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/html/MP4_Executive_Report.html) |
| MP5 | [`05_mega_project_5_liquidity_cashflow/`](05_mega_project_5_liquidity_cashflow/) | cashflow timing, cash-flow-at-risk, liquidity coverage proxy, prepayment segments, cashflow stress | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/html/MP5_Executive_Report.html) |
| SUITE | [`00_executive_rollup_report/`](00_executive_rollup_report/) | executive roll-up of all 25 problems | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/html/SUITE_Executive_Report.html) |

## Inside a unit folder (Corporate layout -> this suite)

| Corporate layout | Here | Notes |
|---|---|---|
| `README.md` | `README.md` | ends with a generated "Unit layout and one-feed reports" block |
| `config/` | `config/<unit>_policy.json` | documented checks, monitoring thresholds and the notebooks' assumptions - **documented, not frozen** |
| `artifacts/` | `artifacts/<unit>_feed.json`, `<unit>_scorecard.csv` | the one report feed; the notebooks' own saved results stay in `decision_engine/reports/*.xlsx` (source of truth) |
| `docs/` (model card) | `docs/README.md` -> `model_cards/` | model cards stay in `model_cards/` because notebooks, services and the site link there |
| `models/` | `models/README.md` -> `decision_engine/artifacts/` | bundles are git-ignored notebook outputs with SHA-256 sidecars |
| `notebooks/` | `notebooks/` | 5 problem notebooks + the Mega Project executive notebook (the suite notebook sits in its folder root) |
| `reports/{word,excel,powerpoint,pdf,html,powerbi,charts}/` | `reports/README.md` -> `docs/reports/<unit>/{word,excel,powerpoint,pdf,html,powerbi,charts}/` | the files live under `docs/` because GitHub Pages serves this repository from the `docs/` folder of `main`; moving them would break the live links |
| - | `services/`, `docker/`, `tests/`, `loadtest/`, `monitoring/`, `sample_reports/`, `decision_engine/` | kept as they were (scoring services, containers, tests, notebook outputs) |

The executive roll-up folder also holds `artifacts/MP1_rollup.json` ... `MP5_rollup.json` and
`SUITE_rollup_summary.json`; the roll-up's totals must equal the units (`rollup_equals_units`, tested).

## Platform level

| Path | What |
|---|---|
| `config/` | `pipeline_config.json` (31-notebook order, result locations), `data_contract.json` (Kaggle tables, documented rules, service request fields), `dq_rules.json` (monitoring thresholds, notebook integrity checks) |
| `governance/` | `model_inventory.json`, `model_findings.csv`, `evidence_ledger.csv`, `data_dictionary.csv`, `data_provenance_log.csv`, `policy_change_log.csv`, `correction_register.csv`, `dq_rule_results.csv`, `dq_scorecard.json` (baselines: pending laptop run), `environment_packages.csv` |
| `src/reporting/` | `exec_report.py` (vendored from Corporate Credit Risk IQ - one feed -> every format), `templates/hc_report.html`, `assets/echarts.min.js`; `report_builder.py` (the notebooks' own Stage-5 renderer) |
| `src/runtime/` | `nb_runtime.py`, `temp_monitor.py`, `temp_sources.py` (WARP limits and temperature monitor, copied unchanged) |
| `scripts/` | `build_report_packs.py` (feeds + every format + roll-up), `build_governance.py`, `build_site.py`, `check_report_consistency.py`, `results_feed.py` (reads the saved workbooks) and the platform generators |
| `docs/` | GitHub Pages site: `index.html`, `architecture.html`, `reports/` (packs, consistency report, notebook exports), `dashboards/` (notebook dashboards) |
| `deploy/`, `docker-compose.yml`, `mlops/`, `orchestration/`, `agents/` | platform, observability, MLflow, Prefect, MCP server |

## Regenerate

```bash
make reports        # feeds -> every format, roll-up, governance pack, site, consistency report
make check          # everything CI checks, including the --check modes of the generators
```

Only the notebooks need the raw Kaggle data; every generator above reads the committed saved results.
