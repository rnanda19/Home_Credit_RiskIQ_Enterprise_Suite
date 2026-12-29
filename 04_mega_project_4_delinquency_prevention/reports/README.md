# Mega Project 4 - Delinquency Prevention - reports

**[▶ Open the live interactive report](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/html/MP4_Executive_Report.html)**  
GitHub shows HTML files as source code, so open the live report from the link above.

| Format | File in this repository | On the live site |
|---|---|---|
| Interactive HTML | [docs/reports/MP4/html/MP4_Executive_Report.html](../../docs/reports/MP4/html/MP4_Executive_Report.html) | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/html/MP4_Executive_Report.html) |
| PDF | [docs/reports/MP4/pdf/MP4_Executive_Report.pdf](../../docs/reports/MP4/pdf/MP4_Executive_Report.pdf) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/pdf/MP4_Executive_Report.pdf) |
| Word | [docs/reports/MP4/word/MP4_Executive_Report.docx](../../docs/reports/MP4/word/MP4_Executive_Report.docx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/word/MP4_Executive_Report.docx) |
| Excel | [docs/reports/MP4/excel/MP4_Executive_Report.xlsx](../../docs/reports/MP4/excel/MP4_Executive_Report.xlsx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/excel/MP4_Executive_Report.xlsx) |
| PowerPoint | [docs/reports/MP4/powerpoint/MP4_Executive_Report.pptx](../../docs/reports/MP4/powerpoint/MP4_Executive_Report.pptx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/powerpoint/MP4_Executive_Report.pptx) |
| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/MP4/powerbi/](../../docs/reports/MP4/powerbi/) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP4/powerbi/MP4_Power_BI_Dashboard.pbix) |

All six formats come from one feed (`04_mega_project_4_delinquency_prevention/artifacts/MP4_feed.json`) and print the same content SHA-256 `52e7b72af4144961`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop from the CSVs with `MP4_PowerBI_build_guide.md` and save over it.

Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).
