# 0004 - Every published number comes from the saved workbooks

**Status:** accepted (2026-12-29)

**Context.** The previous README carried hand-typed figures and long narrative that could disagree with the reports.

**Decision.** `scripts/results_feed.py` reads the notebooks' Excel workbooks; the site, the README results block,
the architecture diagram, the MCP tools and the MLflow registration all use it. When two saved files disagree, the
per-notebook workbook wins and the discrepancy is listed (`known_discrepancies`).

**Consequences.** `build_site.py --check` fails CI when the README or site is stale. Figures change only when a
notebook is re-run and its workbook committed.
