"""Draw docs/architecture/system_architecture.svg (and a 3200-px PNG when Playwright is installed).

The diagram is generated, not hand-drawn: every figure in it is read from the saved results through
scripts/results_feed.py, and the service list comes from scripts/service_registry.py.
    python docs/architecture/build_architecture.py
Colour identity: Emerald (#10b981 -> #a3e635) on the portfolio's dark navy background.
"""

from __future__ import annotations

import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
from results_feed import money, results  # noqa: E402
from service_registry import SERVICES  # noqa: E402

W, H = 1600, 1000
EMERALD, LIME, TEAL, SKY, AMBER = "#10b981", "#a3e635", "#2dd4bf", "#7dd3fc", "#fbbf24"


def t(x, y, s, size=13, fill="#dbe6ff", weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
        f'text-anchor="{anchor}">{escape(s)}</text>'
    )


def box(x, y, w, h, fill, stroke, dash=False, rx=10):
    d = ' stroke-dasharray="6 5"' if dash else ""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="1.4"{d}/>'


def card(x, y, w, h, title, lines, fill, stroke, dash=False):
    out = [box(x, y, w, h, fill, stroke, dash), t(x + 12, y + 21, title, 13.5, "#ffffff", 700)]
    for i, ln in enumerate(lines):
        out.append(t(x + 12, y + 39 + i * 15, ln, 11.2, "#c3d9cf"))
    return "".join(out)


def arrow(x1, y1, x2, y2, col=LIME):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="1.8" marker-end="url(#ah)"/>'


def build() -> str:
    r = results()
    g = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        'font-family="Segoe UI, Inter, Helvetica, Arial, sans-serif">'
        "<title>Home Credit RiskIQ Enterprise Suite - system architecture</title>"
        '<defs><marker id="ah" markerWidth="9" markerHeight="9" refX="8" refY="4.5" orient="auto">'
        f'<path d="M0,0 L9,4.5 L0,9 z" fill="{LIME}"/></marker>'
        f'<linearGradient id="tg" x1="0" x2="1"><stop offset="0" stop-color="{EMERALD}"/>'
        f'<stop offset="1" stop-color="{LIME}"/></linearGradient></defs>',
        f'<rect width="{W}" height="{H}" fill="#07131f"/>',
        '<text x="40" y="52" font-size="30" font-weight="800" fill="url(#tg)">'
        "Home Credit RiskIQ Enterprise Suite - system architecture</text>",
        t(
            40,
            78,
            f"{r['n_mega_projects']} Mega Projects, {r['n_problems']} credit-risk problems and "
            f"{len(SERVICES)} secured scoring services on the Kaggle Home Credit Default Risk data. "
            "Solid = built and tested here; dashed = production target state.",
            14,
            "#9fb8ad",
        ),
    ]
    for x, h in [
        (40, "1 · SOURCE"),
        (250, "2 · SHARED LIBRARY (src/)"),
        (560, "3 · 5 MEGA PROJECTS (31 NOTEBOOKS)"),
        (1000, "4 · SERVING (15 SERVICES)"),
        (1310, "5 · CONSUMPTION"),
    ]:
        g.append(t(x, 118, h, 12, LIME, 700))
    g.append(
        card(
            40,
            132,
            190,
            120,
            "Home Credit data",
            [
                "Kaggle home-credit-default-risk",
                f"{r['n_applicants']:,} applicants",
                "7 tables: application, bureau,",
                "installments, POS, cards, prev.",
            ],
            "#0f2a2a",
            EMERALD,
        )
    )
    g.append(
        card(
            40,
            268,
            190,
            92,
            "Published methods",
            ["Basel retail IRB (Vasicek/ASRF)", "PDO scorecard scaling", "ECOA / Reg B reason codes"],
            "#0f2a2a",
            EMERALD,
        )
    )
    g.append(
        card(
            40,
            376,
            190,
            76,
            "Bank systems",
            ["live applications,", "bureau feeds (target)"],
            "#101b26",
            "#64748b",
            dash=True,
        )
    )
    g.append(box(250, 132, 290, 320, "#0e2a22", EMERALD))
    for i, (a, b) in enumerate(
        [
            ("features/", "8 shared feature builders (Polars)"),
            ("serving/", "factories · auth · rate limit · integrity"),
            ("monitoring/", "PSI / drift jobs on saved baselines"),
            ("reporting/", "Word · Excel · HTML dashboards"),
            ("utils/stats_checks", "monotonicity · bootstrap gates"),
            ("testing/", "live-process E2E harness"),
        ]
    ):
        y = 146 + i * 50
        g.append(box(264, y, 262, 42, "#12392e", "#34d399", rx=8))
        g.append(t(276, y + 18, a, 12.5, "#ffffff", 600))
        g.append(t(276, y + 34, b, 11, "#bfe8d6"))
    mp_lines = [
        (
            "MP1 Underwriting & Approval",
            f"PD ROC-AUC {r['mp1_credit_default_auc']:.4f} · approval {r['mp1_loan_approval_auc']:.4f}",
        ),
        (
            "MP2 Regulatory Capital",
            f"Pillar-1 {money(r['mp2_baseline_capital_usd'])} · stress {money(r['mp2_severely_adverse_capital_usd'])}",
        ),
        ("MP3 Risk Segmentation", f"risk tiers spread {r['mp3_segmentation'][0]['spread']:.1%} default rate"),
        (
            "MP4 Delinquency Prevention",
            f"composite top-decile lift {r['mp4_composite_lift']:.2f}x vs {r['mp4_naive_lift']:.2f}x",
        ),
        ("MP5 Liquidity & Cashflow", "CFaR · liquidity coverage · macro stress"),
        (
            "00 Suite executive rollup",
            f"{r['n_recommended']}/{r['n_problems']} recommended · checks {r['suite_checks_pass']}/{r['suite_checks_total']}",
        ),
    ]
    for i, (a, b) in enumerate(mp_lines):
        g.append(card(560, 132 + i * 54, 424, 46, a, [b], "#13302b", TEAL))
    g.append(box(1000, 132, 290, 320, "#0f2a24", EMERALD))
    g.append(box(1014, 146, 262, 50, "#123b35", "#5fe0c4", rx=8))
    g.append(t(1026, 166, "Kubernetes · Ingress · TLS", 12.5, "#ffffff", 600))
    g.append(t(1026, 184, "HPA · NetworkPolicy · PDB · Kyverno", 11, "#a7f3d0"))
    g.append(t(1014, 220, f"{len(SERVICES)} FastAPI services in 5 images", 13, "#ffffff", 700))
    g.append(t(1014, 236, "non-root · read-only · named keys · OAuth2", 11, "#a7f3d0"))
    for i, (a, b) in enumerate(
        [
            ("/score · /score/batch", "probability or segment + reason codes"),
            ("/adverse-action-notice", "ECOA / Reg B style reasons"),
            ("/ready", "503 until SHA-256-verified model"),
            ("/metrics", "Prometheus counters · latency"),
        ]
    ):
        y = 248 + i * 48
        g.append(box(1014, y, 262, 40, "#14463d", TEAL, rx=8))
        g.append(t(1026, y + 17, a, 12.5, "#ffffff", 600))
        g.append(t(1026, y + 32, b, 11, "#a7f3d0"))
    for i, (a, ls, dash) in enumerate(
        [
            ("Executive reports", ["Word · Excel · 32 HTML dashboards"], False),
            ("GitHub Pages site", ["results from saved workbooks"], False),
            ("AI agents", ["MCP: read-only tools"], False),
            ("Credit analysts", ["decisions with reason codes"], False),
            ("Loan origination", ["real-time decisions (target)"], True),
        ]
    ):
        g.append(
            card(
                1310,
                132 + i * 64,
                250,
                56,
                a,
                ls,
                "#2b2a0c" if not dash else "#1c1a12",
                AMBER if not dash else "#8a7a3a",
                dash,
            )
        )
    g += [
        arrow(230, 192, 248, 192),
        arrow(230, 314, 248, 314),
        arrow(540, 292, 558, 292),
        arrow(986, 292, 998, 292),
        arrow(1290, 292, 1308, 292),
    ]
    g.append(
        t(
            250,
            478,
            "Model bundles are notebook outputs on the real data - git-ignored, fingerprinted (SHA-256) and mounted "
            "read-only at run time; CI uses clearly labelled synthetic fixture bundles.",
            12,
            "#9fb8ad",
        )
    )
    g.append(t(40, 520, "6 · CROSS-CUTTING CONTROLS (ALL LAYERS)", 12, LIME, 700))
    ctr = [
        (
            "Model risk governance",
            EMERALD,
            [
                "model card per problem (25)",
                "two check families per notebook",
                "honest NOT-YET-ROBUST verdict (MP3 P3)",
                "MLflow alias follows the verdict",
                "validation gate in CI",
            ],
            "dashed target: independent validation",
        ),
        (
            "CI/CD · DevSecOps",
            SKY,
            [
                "black · isort · flake8 · mypy",
                "tests on Python 3.11 and 3.12",
                "CodeQL · Trivy · pip-audit · SBOM",
                "k6 + ZAP on every service",
                "signed images · staged deploy · rollback",
            ],
            "built: Prefect flow over 31 notebooks",
        ),
        (
            "Monitoring & observability",
            TEAL,
            [
                "PSI drift jobs (src/monitoring)",
                f"score drift alert vs validated {r['mp1_holdout_default_rate']:.2%}",
                "p95 latency vs 50 ms per service",
                "8 alert rules → Alertmanager · runbook",
                "JSON logs · request ids",
            ],
            "built: scheduled monitoring flow",
        ),
        (
            "Security & privacy",
            AMBER,
            [
                "SHA-256 checked before joblib load",
                "named rotatable keys · per-client limit",
                "Kyverno: signed images only",
                "non-root 10001 · read-only · drop ALL",
                "no feature values in logs",
            ],
            "dashed target: secrets vault · SSO",
        ),
    ]
    for i, (title, col, lines, foot) in enumerate(ctr):
        x = 40 + i * 385
        g.append(box(x, 534, 370, 172, "#0f1d29", "#1f3b4a"))
        g.append(f'<rect x="{x}" y="534" width="5" height="172" fill="{col}"/>')
        g.append(t(x + 18, 560, title, 15, "#ffffff", 700))
        for j, ln in enumerate(lines):
            g.append(t(x + 18, 584 + j * 19, "• " + ln, 12.2, "#c3d9cf"))
        g.append(t(x + 18, 696, foot, 10.5, "#86a59a"))
    g.append(box(40, 728, 1520, 78, "#0c1a24", "#1e3a3a"))
    g.append(t(60, 752, "TECHNOLOGY STACK", 11.5, "#9fb8ad", 700))
    chips = [
        "Python",
        "Polars · pandas",
        "LightGBM · XGBoost · CatBoost",
        "scikit-learn · SHAP · LIME",
        "SciPy",
        "FastAPI",
        "Docker · Kubernetes",
        "Prometheus · Grafana",
        "MLflow · Prefect",
        "MCP agents",
        "GitHub Actions",
        "Trivy · CodeQL",
    ]
    widths = [len(c) * 6.3 + 20 for c in chips]
    gap = (1480 - sum(widths)) / (len(chips) - 1)
    x = 60.0
    for c, w in zip(chips, widths):
        g.append(f'<rect x="{x:.0f}" y="764" width="{w:.0f}" height="28" rx="14" fill="#123326"/>')
        g.append(t(round(x + w / 2), 782, c, 12, "#e3f7ec", 400, "middle"))
        x += w + gap
    g.append(box(40, 826, 34, 16, "#0e2a22", EMERALD, rx=4))
    g.append(t(82, 839, "built and tested in this repository", 12, "#c3d9cf"))
    g.append(box(330, 826, 34, 16, "#101b26", "#64748b", dash=True, rx=4))
    g.append(t(372, 839, "production target state (not in this repository)", 12, "#c3d9cf"))
    abbr = [
        "PD probability of default · ROC-AUC area under the receiver operating characteristic curve · IRB internal ratings-based · "
        "ASRF asymptotic single risk factor · PDO points to double the odds",
        "CFaR cash-flow-at-risk · PSI Population Stability Index · ECOA Equal Credit Opportunity Act · Reg B Regulation B · "
        "HPA Horizontal Pod Autoscaler · PDB PodDisruptionBudget",
        "MCP Model Context Protocol · SBOM software bill of materials · TLS Transport Layer Security · OAuth2 Open Authorization 2.0 · "
        "JWT JSON Web Token · SSO single sign-on",
    ]
    for i, ln in enumerate(abbr):
        g.append(t(40, 880 + i * 18, ln, 11, "#86a59a"))
    g.append(
        t(
            40,
            950,
            f"Illustrative annual benefit across the suite {money(r['annual_benefit_usd'])} - an ASSUMPTION-based run-rate "
            "computed by the notebooks, not a realised saving. Public Kaggle data, not any lender's live portfolio.",
            11.5,
            "#86a59a",
        )
    )
    g.append("</svg>")
    return "".join(g)


def main() -> None:
    svg = build()
    (OUT / "system_architecture.svg").write_text(svg, encoding="utf-8")
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=2)
            pg.set_content(f"<html><body style='margin:0;background:#07131f'>{svg}</body></html>")
            pg.locator("svg").screenshot(path=str(OUT / "system_architecture.png"))
            b.close()
    except ImportError:
        print("Playwright not installed - SVG written, PNG skipped")
    print("written", OUT / "system_architecture.svg")


if __name__ == "__main__":
    main()
