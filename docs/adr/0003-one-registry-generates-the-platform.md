# 0003 - One registry generates the platform files

**Status:** accepted (2026-12-29)

**Context.** Fifteen services across five images had ports, module names and bundle paths repeated in Dockerfiles,
two compose files per Mega Project, CI matrices and nginx configs; they had drifted before.

**Decision.** `scripts/service_registry.py` is the single list. `scripts/generate_platform.py` writes the Dockerfiles,
per-Mega-Project and root compose files, the Kubernetes base and the Prometheus scrape config; `--check` runs in CI
and tests assert the CI, security and release matrices cover every service.

**Consequences.** Those files are not edited by hand. A base-image digest update goes into the generator.
