# Mega Project 3 - Risk Segmentation - reports

**[▶ Open the live interactive report](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/html/MP3_Executive_Report.html)**  
GitHub shows HTML files as source code, so open the live report from the link above.

| Format | File in this repository | On the live site |
|---|---|---|
| Interactive HTML | [docs/reports/MP3/html/MP3_Executive_Report.html](../../docs/reports/MP3/html/MP3_Executive_Report.html) | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/html/MP3_Executive_Report.html) |
| PDF | [docs/reports/MP3/pdf/MP3_Executive_Report.pdf](../../docs/reports/MP3/pdf/MP3_Executive_Report.pdf) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/pdf/MP3_Executive_Report.pdf) |
| Word | [docs/reports/MP3/word/MP3_Executive_Report.docx](../../docs/reports/MP3/word/MP3_Executive_Report.docx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/word/MP3_Executive_Report.docx) |
| Excel | [docs/reports/MP3/excel/MP3_Executive_Report.xlsx](../../docs/reports/MP3/excel/MP3_Executive_Report.xlsx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/excel/MP3_Executive_Report.xlsx) |
| PowerPoint | [docs/reports/MP3/powerpoint/MP3_Executive_Report.pptx](../../docs/reports/MP3/powerpoint/MP3_Executive_Report.pptx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/powerpoint/MP3_Executive_Report.pptx) |
| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/MP3/powerbi/](../../docs/reports/MP3/powerbi/) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/MP3/powerbi/MP3_Power_BI_Dashboard.pbix) |

All six formats come from one feed (`03_mega_project_3_risk_segmentation/artifacts/MP3_feed.json`) and print the same content SHA-256 `c524891273a1e7d6`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop from the CSVs with `MP3_PowerBI_build_guide.md` and save over it.

Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).
