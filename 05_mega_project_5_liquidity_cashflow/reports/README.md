# Mega Project 5 - Liquidity & Cash Flow - reports

**[▶ Open the live interactive report](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/html/MP5_Executive_Report.html)**  
GitHub shows HTML files as source code, so open the live report from the link above.

| Format | File in this repository | On the live site |
|---|---|---|
| Interactive HTML | [docs/reports/MP5/html/MP5_Executive_Report.html](../../docs/reports/MP5/html/MP5_Executive_Report.html) | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/html/MP5_Executive_Report.html) |
| PDF | [docs/reports/MP5/pdf/MP5_Executive_Report.pdf](../../docs/reports/MP5/pdf/MP5_Executive_Report.pdf) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/pdf/MP5_Executive_Report.pdf) |
| Word | [docs/reports/MP5/word/MP5_Executive_Report.docx](../../docs/reports/MP5/word/MP5_Executive_Report.docx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/word/MP5_Executive_Report.docx) |
| Excel | [docs/reports/MP5/excel/MP5_Executive_Report.xlsx](../../docs/reports/MP5/excel/MP5_Executive_Report.xlsx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/excel/MP5_Executive_Report.xlsx) |
| PowerPoint | [docs/reports/MP5/powerpoint/MP5_Executive_Report.pptx](../../docs/reports/MP5/powerpoint/MP5_Executive_Report.pptx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/powerpoint/MP5_Executive_Report.pptx) |
| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/MP5/powerbi/](../../docs/reports/MP5/powerbi/) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP5/powerbi/MP5_Power_BI_Dashboard.pbix) |

All six formats come from one feed (`05_mega_project_5_liquidity_cashflow/artifacts/MP5_feed.json`) and print the same content SHA-256 `ee1c243e52323883`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop from the CSVs with `MP5_PowerBI_build_guide.md` and save over it.

Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).
