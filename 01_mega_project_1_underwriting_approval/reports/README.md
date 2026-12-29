# Mega Project 1 - Underwriting & Approval - reports

**[▶ Open the live interactive report](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/html/MP1_Executive_Report.html)**  
GitHub shows HTML files as source code, so open the live report from the link above.

| Format | File in this repository | On the live site |
|---|---|---|
| Interactive HTML | [docs/reports/MP1/html/MP1_Executive_Report.html](../../docs/reports/MP1/html/MP1_Executive_Report.html) | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/html/MP1_Executive_Report.html) |
| PDF | [docs/reports/MP1/pdf/MP1_Executive_Report.pdf](../../docs/reports/MP1/pdf/MP1_Executive_Report.pdf) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/pdf/MP1_Executive_Report.pdf) |
| Word | [docs/reports/MP1/word/MP1_Executive_Report.docx](../../docs/reports/MP1/word/MP1_Executive_Report.docx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/word/MP1_Executive_Report.docx) |
| Excel | [docs/reports/MP1/excel/MP1_Executive_Report.xlsx](../../docs/reports/MP1/excel/MP1_Executive_Report.xlsx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/excel/MP1_Executive_Report.xlsx) |
| PowerPoint | [docs/reports/MP1/powerpoint/MP1_Executive_Report.pptx](../../docs/reports/MP1/powerpoint/MP1_Executive_Report.pptx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/powerpoint/MP1_Executive_Report.pptx) |
| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/MP1/powerbi/](../../docs/reports/MP1/powerbi/) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP1/powerbi/MP1_Power_BI_Dashboard.pbix) |

All six formats come from one feed (`01_mega_project_1_underwriting_approval/artifacts/MP1_feed.json`) and print the same content SHA-256 `cae3d41f257c5d0f`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop from the CSVs with `MP1_PowerBI_build_guide.md` and save over it.

Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).
