# SUITE Power BI build guide

`SUITE_Power_BI_Dashboard.pbix` is an EMPTY PLACEHOLDER file, not a dashboard. Open Power BI Desktop, build the pages below from the CSV files in `data/`, and save over the placeholder.

## Star schema
- Fact: `SUITE_fact_problems.csv` (one row per problem: verdict, checks, headline, financial line).
- `SUITE_kpis.csv` (report KPIs - the same values as every other format), `SUITE_scorecard.csv` (documented checks),
  one CSV per saved table (`c_*`), `*_smart_recommendations.csv` and `*_data_source.csv`.
- Relationship: `problem_id` (fact) 1-to-many `problem_id` (scorecard, named_checks).

## Pages
1. Overview - KPI cards from the kpis table; slicers on unit and verdict_group.
2. Problems - table visual of the fact table; conditional formatting on verdict_group.
3. Checks - stacked bar of met vs total by problem_id.
4. Charts - one visual per `c_*` table (the same charts as the HTML report).
5. Same truth - a text box with the content SHA-256 printed in the Home Credit RiskIQ Enterprise Suite - Executive Roll-up report footer.

## SMART recommendations page
Load `SUITE_smart_recommendations.csv`. Table visual: id, priority, title, deadline, owner; slicers on priority and owner; a card per recommendation showing specific, measurable, achievable, relevant and time_bound. Conditional formatting on priority: High red, Medium amber, Low blue.

## Data source - show it on every page
1. **Footer on every page** - add a text box at the bottom of each page with:
   > Data: Home Credit Default Risk (Kaggle) - figures read from the notebooks' saved workbooks | Same truth: every format of this report comes from one feed, content SHA-256 bc42c0b0c71405ae
2. **About the data** - on the Overview page add a text box titled *About the data* with:
   > Home Credit Default Risk (Kaggle competition data, Home Credit Group). The notebooks ran on the full data on the owner's laptop and saved their results as Excel workbooks; this report reads only those saved workbooks. The raw Kaggle files are not in the repository (competition terms) and nothing here is recomputed from them.
3. **Data page** - load `SUITE_data_source.csv` (table visual: item, detail) and `SUITE_sector_coverage.csv` (table + bar chart of company-years by sector).
