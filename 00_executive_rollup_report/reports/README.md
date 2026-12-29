# Home Credit RiskIQ Enterprise Suite - Executive Roll-up - reports

**[▶ Open the live interactive report](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/html/SUITE_Executive_Report.html)**  
GitHub shows HTML files as source code, so open the live report from the link above.

| Format | File in this repository | On the live site |
|---|---|---|
| Interactive HTML | [docs/reports/SUITE/html/SUITE_Executive_Report.html](../../docs/reports/SUITE/html/SUITE_Executive_Report.html) | [open](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/html/SUITE_Executive_Report.html) |
| PDF | [docs/reports/SUITE/pdf/SUITE_Executive_Report.pdf](../../docs/reports/SUITE/pdf/SUITE_Executive_Report.pdf) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/pdf/SUITE_Executive_Report.pdf) |
| Word | [docs/reports/SUITE/word/SUITE_Executive_Report.docx](../../docs/reports/SUITE/word/SUITE_Executive_Report.docx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/word/SUITE_Executive_Report.docx) |
| Excel | [docs/reports/SUITE/excel/SUITE_Executive_Report.xlsx](../../docs/reports/SUITE/excel/SUITE_Executive_Report.xlsx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/excel/SUITE_Executive_Report.xlsx) |
| PowerPoint | [docs/reports/SUITE/powerpoint/SUITE_Executive_Report.pptx](../../docs/reports/SUITE/powerpoint/SUITE_Executive_Report.pptx) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/powerpoint/SUITE_Executive_Report.pptx) |
| Power BI (placeholder .pbix + CSVs + guide) | [docs/reports/SUITE/powerbi/](../../docs/reports/SUITE/powerbi/) | [download](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/reports/SUITE/powerbi/SUITE_Power_BI_Dashboard.pbix) |

All six formats come from one feed (`00_executive_rollup_report/artifacts/SUITE_feed.json`) and print the same content SHA-256 `bc42c0b0c71405ae`. The Power BI file is an empty placeholder: build the pages in Power BI Desktop from the CSVs with `SUITE_PowerBI_build_guide.md` and save over it.

Regenerate: `python scripts/build_report_packs.py` (reads only the saved workbooks).
