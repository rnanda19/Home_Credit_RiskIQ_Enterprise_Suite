# Mega Project 2 - Regulatory Capital - reports

**[▶ Open the live interactive report](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/html/MP2_Executive_Report.html)**  
GitHub shows HTML files as source code, so open the live report from the link above.

| Format | File in this repository | On the live site |
|---|---|---|
| Interactive HTML | [docs/reports/MP2/html/MP2_Executive_Report.html](../../docs/reports/MP2/html/MP2_Executive_Report.html) | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/html/MP2_Executive_Report.html) |
| PDF | [docs/reports/MP2/pdf/MP2_Executive_Report.pdf](../../docs/reports/MP2/pdf/MP2_Executive_Report.pdf) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/pdf/MP2_Executive_Report.pdf) |
| Word | [docs/reports/MP2/word/MP2_Executive_Report.docx](../../docs/reports/MP2/word/MP2_Executive_Report.docx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/word/MP2_Executive_Report.docx) |
| Excel | [docs/reports/MP2/excel/MP2_Executive_Report.xlsx](../../docs/reports/MP2/excel/MP2_Executive_Report.xlsx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/excel/MP2_Executive_Report.xlsx) |
| PowerPoint | [docs/reports/MP2/powerpoint/MP2_Executive_Report.pptx](../../docs/reports/MP2/powerpoint/MP2_Executive_Report.pptx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/powerpoint/MP2_Executive_Report.pptx) |
| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/MP2/powerbi/](../../docs/reports/MP2/powerbi/) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP2/powerbi/MP2_Power_BI_Dashboard.pbix) |

All six formats come from one feed (`02_mega_project_2_regulatory_capital/artifacts/MP2_feed.json`) and print the same content SHA-256 `c63562d1c622b777`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop from the CSVs with `MP2_PowerBI_build_guide.md` and save over it.

Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).
