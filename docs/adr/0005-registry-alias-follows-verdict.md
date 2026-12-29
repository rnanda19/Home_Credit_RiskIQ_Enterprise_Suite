# 0005 - The registry alias follows the governance verdict

**Status:** accepted (2026-12-29)

**Decision.** `mlops/register_model.py` gives a model version the alias `champion` only when the problem's saved
verdict recommends it for production **and** a real (non-fixture) bundle is present; otherwise `conditional`.
Mega Project 3 Problem 3 (fails its significance gate) is therefore `conditional`.

**Consequences.** Deployment tooling that resolves `@champion` cannot pick an unvalidated or synthetic model.
