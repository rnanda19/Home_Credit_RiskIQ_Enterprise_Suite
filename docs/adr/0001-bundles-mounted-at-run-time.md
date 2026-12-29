# 0001 - Model bundles are mounted at run time

**Status:** accepted (2026-12-29)

**Context.** The bundles are notebook outputs trained on the Kaggle data, git-ignored by design (licence, size, and the
rule that the repository never redistributes trained artefacts). Earlier Dockerfiles copied them into the image, so
CI had to bake synthetic fixtures into images that looked like real releases.

**Decision.** Images carry code only. Bundles and their `.sha256` sidecars are mounted read-only at
`/app/<mega project>/decision_engine/artifacts`: a bind mount in compose, a read-only PersistentVolumeClaim in
Kubernetes. CI mounts clearly labelled fixture bundles.

**Consequences.** A released image can never contain a synthetic model. A deployment without bundles starts, reports
not-ready (503 on `/ready`) and raises `ModelNotLoaded` instead of serving. Populating the volume is an operator step
(docs/RUNBOOK.md).
