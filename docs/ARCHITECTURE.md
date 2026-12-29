# Architecture

The generated diagram ([architecture/system_architecture.svg](architecture/system_architecture.svg), zoomable on the
[site](https://rnanda19.github.io/Home_Credit_RiskIQ_Enterprise_Suite/architecture.html)) reads its figures from the
saved results. The C4 views below describe the same system. **Built** = in this repository and exercised by CI;
**target** = the production state a lender would add around it.

## 1. System context

```mermaid
flowchart LR
    analyst([Credit analyst / underwriter])
    risk([Risk, capital and model-validation teams])
    agent([AI agent via MCP])
    kaggle[(Kaggle Home Credit data<br/>7 tables, 307,511 applicants)]
    suite[[Home Credit RiskIQ Enterprise Suite]]
    los[Loan origination system<br/><i>target</i>]
    bureau[Credit bureau feed<br/><i>target</i>]
    kaggle --> suite
    bureau -.-> suite
    analyst -->|scores, reason codes, notices| suite
    risk -->|reports, dashboards, model cards| suite
    agent -->|read-only tools| suite
    suite -.->|real-time decisions| los
```

## 2. Containers

```mermaid
flowchart TB
    subgraph Build["Model build (owner's machine, real data)"]
        nb[31 notebooks<br/>5 Mega Projects + suite rollup]
        lib[src/ shared library<br/>features · serving · monitoring · reporting · stats]
        wb[(Saved results<br/>Word, Excel, HTML dashboards)]
        bundles[(Model bundles .joblib<br/>+ .sha256 sidecars, git-ignored)]
        nb --> lib
        nb --> wb
        nb --> bundles
    end
    subgraph Serve["Serving (5 images, 15 services)"]
        mp1[MP1 image: credit default · loan approval · credit score · repayment capacity]
        mp2[MP2 image: capital requirement · stress testing - formulas, no model]
        mp3[MP3 image: risk tier · bureau · repayment · utilisation segments]
        mp4[MP4 image: early delinquency · payment pattern · revolving distress · POS/cash]
        mp5[MP5 image: prepayment segment]
    end
    subgraph Ops["Operations"]
        prom[Prometheus + 8 alert rules] --> am[Alertmanager → on-call webhook]
        graf[Grafana dashboard]
        mlflow[MLflow registry<br/>alias follows verdict]
        prefect[Prefect flow<br/>31 notebooks + monitoring schedule]
        mcp[MCP server<br/>read-only tools]
        site[GitHub Pages site<br/>from saved results]
    end
    bundles -->|read-only mount| Serve
    Serve -->|/metrics| prom
    prom --> graf
    wb --> site
    wb --> mlflow
    wb --> mcp
    mcp -->|X-API-Key| Serve
```

## 3. Deployment

```mermaid
flowchart LR
    gh[GitHub Actions<br/>Release workflow] -->|signed images + SBOM + provenance| ghcr[(GHCR)]
    gh -->|digest-pinned bundles| rel[GitHub Release]
    subgraph K8s["Kubernetes (staging, then production with approval)"]
        ing[Ingress · TLS · 100 rps] --> svc[15 Deployments<br/>HPA · PDB · restricted PSS · default-deny NetworkPolicy]
        pvc[(PVC hc-model-bundles<br/>read-only)] --> svc
        kyv[Kyverno: signed images only] -.-> svc
    end
    ghcr --> svc
    rel -->|Deploy workflow| K8s
```

## Built versus target

| Area | Built here | Target state (not in this repository) |
|---|---|---|
| Data | Kaggle extract, 7 tables, owner-run notebooks | live origination and bureau feeds, data contracts |
| Models | 25 problems with model cards, two check families, honest verdicts | independent model validation, annual review |
| Serving | 15 hardened services, SHA-256-verified bundles, named keys / OAuth2, per-client limits | SSO-issued tokens, secrets vault, shared rate-limit store across replicas |
| Platform | compose stack, Kustomize staging + production, Kyverno, signed images | managed cluster, populated model volume, real ingress hostnames |
| Operations | 8 alert rules with unit tests, Grafana, runbook, MLflow, Prefect, MCP | paging rota, SLO reporting, scheduled retraining |
| Evidence in CI | fixture-bundle container smoke, k6 (p95 < 50 ms) and ZAP per service | load and penetration tests against real bundles in staging |

Decisions are recorded in [adr/](adr/).
