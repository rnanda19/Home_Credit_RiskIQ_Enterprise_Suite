# 0008 - One feed per unit renders every report format

**Status:** accepted (2026-12-30) - adopted from Corporate Credit Risk IQ ADR 0002

**Context.** Each Mega Project already had notebook-generated Word, Excel and HTML reports, but they were written
at different times; two HTML dashboards showed an older run's figures, and there was no PowerPoint, PDF or Power BI
deliverable. A reader could not tell whether two formats came from the same results.

**Decision.** `scripts/build_report_packs.py` builds one feed per unit (MP1-MP5 and the suite roll-up) from the
saved workbooks only, and the vendored `src/reporting/exec_report.py` renders it into Word, Excel (tables + native
charts), PowerPoint, PDF, an offline interactive HTML report (ECharts embedded, filters, light/dark) and a Power BI
pack (empty placeholder .pbix + star-schema CSVs + build guide). Every format prints the feed's content SHA-256.
The roll-up reads the units' roll-up JSON and must equal them. Charts come only from saved tables.

**Consequences.** `build_report_packs.py --check` (CI) fails when a feed, roll-up JSON or unit README is stale;
`tests/test_report_packs.py` checks that every committed format carries the same hash and that the roll-up equals
the units; `check_report_consistency.py` reads the packs (PDF and PowerPoint included). The packs are regenerated
in the cloud or on the laptop with the same command, since they need no raw data.
