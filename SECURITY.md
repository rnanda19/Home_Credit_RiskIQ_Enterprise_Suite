# Security policy

A portfolio suite built on the public Kaggle "Home Credit Default Risk" competition data. It processes no real
customer data, but its services are built and tested to production standards, and responsible disclosure is welcome.

## Supported versions
| Version | Supported |
|---|---|
| 2.4.x (`main`) | ✅ security fixes |
| < 2.4 | ❌ |

## Reporting a vulnerability
Please **do not open a public issue**. Use GitHub's private reporting: **Security → Report a vulnerability** on this
repository (or e-mail rnanda19@gmail.com). Include the affected Mega Project or service, the impact and steps to
reproduce. You will get an acknowledgement within 5 working days and a fix or a documented decision within 30 days.

In scope: application code, workflows, Dockerfiles, Kubernetes manifests and dependency manifests in this repository.
Out of scope: the Kaggle dataset and third-party services (GitHub, PyPI, container registries) - report those to them.

## What protects the suite
| Layer | Control |
|---|---|
| Code | CodeQL on every push and pull request; bandit; black/isort/flake8/mypy; pre-commit with gitleaks secret scanning |
| Dependencies | pip-audit on every requirements file (weekly and on every pull request); one pinned lock (`constraints.txt`); grouped monthly Dependabot for pip, GitHub Actions and the base images; dependency review on pull requests |
| Attack testing | OWASP ZAP API scan of each of the 15 running services on every pull request; High findings fail the build |
| Repository | Trivy scan for vulnerabilities, secrets and misconfiguration; OpenSSF Scorecard; third-party actions pinned by commit |
| Model files | every joblib bundle is opened only after its SHA-256 matches the `.sha256` sidecar (`scripts/fingerprint_bundles.py`); a missing or mismatching fingerprint is refused, `/ready` answers 503 and the `ModelIntegrityFailure` alert fires. Bundles are never committed |
| Container | base image pinned by digest; non-root user/group 10001; read-only root filesystem; all Linux capabilities dropped; seccomp RuntimeDefault; one Uvicorn worker per container; no model baked into the image |
| Supply chain | release images signed keylessly with Sigstore cosign and the signature verified in the same run; SLSA build provenance; SBOM; Kubernetes bundles pinned to digests; Kyverno admission policy admits only images signed by this repository's release workflow |
| Runtime | named, rotatable API keys (`HC_API_KEYS`) compared in constant time, or short-lived OAuth2/JWT bearer tokens (HS256 only, explicit algorithm allow-list); per-client rate limit (429 with Retry-After) plus 100 requests/s at the ingress; batch limit; strict input validation; security headers incl. Cross-Origin-Resource-Policy; TLS at the ingress (and nginx TLS compose files); default-deny NetworkPolicy |
| Errors and logs | clients see fixed, public failure reasons only (no paths, no exception text); JSON logs carry request ids, routes and status - never feature values, keys or client names (per-client counts live in the metrics) |
| Data | raw data and `project_config.json` are git-ignored; notebooks resolve paths from `HC_SUITE_ROOT` or by searching upward, never a stored machine path |

Incident handling for every alert, key rotation and rollback: [docs/RUNBOOK.md](docs/RUNBOOK.md).

## Accepted advisories
Advisories with **no fixed release** that were assessed and accepted. Each is ignored by id only (`.trivyignore`,
`pip-audit --ignore-vuln` in `.github/workflows/security.yml`) and re-checked whenever Dependabot proposes an upgrade.

| Advisory | Package | Why it does not apply here | Reviewed |
|---|---|---|---|
| CVE-2026-92786 | lightgbm 4.7.0 | Needs a crafted model file. LightGBM is the Mega Project 1 champion and is in that image, but a bundle is opened only after its SHA-256 fingerprint matches; no outside model file is ever loaded. | 2026-12-29 |
| CVE-2026-137940 | pillow 13.0.0 (indirect, via matplotlib) | Needs `ImageMath` on a crafted image. No service reads images; the notebooks only write charts they drew themselves. | 2026-12-29 |

Earlier decisions (python-jose replaced by PyJWT for CVE-2026-85394; setuptools floor for PYSEC-2026-3447 and
GHSA-xmj3-9gf7-h52w) are recorded in [CHANGELOG.md](CHANGELOG.md) and `security/pip-audit-exceptions.txt`.
