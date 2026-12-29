# Architecture decision records

| ADR | Decision |
|---|---|
| [0001](0001-bundles-mounted-at-run-time.md) | Model bundles are mounted at run time, never baked into images or committed |
| [0002](0002-verify-bundle-fingerprint-before-loading.md) | Verify a bundle's SHA-256 before deserialising it; refuse and report not-ready otherwise |
| [0003](0003-one-registry-generates-the-platform.md) | One service registry generates Dockerfiles, compose, Kubernetes and Prometheus config |
| [0004](0004-site-and-readme-from-saved-results.md) | Site, README, agent tools and registry read the notebooks' saved workbooks |
| [0005](0005-registry-alias-follows-verdict.md) | The MLflow alias follows each problem's saved governance verdict |
| [0006](0006-one-worker-per-container.md) | One Uvicorn worker per container; scale with replicas |
| [0007](0007-vectorised-reason-codes.md) | Score the request and all reason-code variants in one vectorised call |
| [0008](0008-one-feed-every-format.md) | One feed per unit renders Word, Excel, PowerPoint, PDF, HTML and Power BI with one content hash |
