# 0007 - Vectorised reason codes

**Status:** accepted (2026-12-29)

**Context.** Every `/score` returns occlusion-based reason codes: the request is re-scored once per feature that
differs from its baseline. With the real 100+-feature bundles that meant 100+ separate DataFrame builds and model calls.

**Decision.** `score_many` builds one DataFrame for the request and all occluded variants and calls `predict_proba`
once. Preprocessing is unchanged row by row; tests assert the vectorised scores and reasons are bit-identical to the
row-by-row path.

**Consequences.** Explanation cost no longer grows with one model call per feature.
