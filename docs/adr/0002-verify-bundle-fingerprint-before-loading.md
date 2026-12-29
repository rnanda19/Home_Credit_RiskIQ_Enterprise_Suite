# 0002 - Verify the bundle fingerprint before loading

**Status:** accepted (2026-12-29)

**Context.** joblib/pickle files execute code when opened. A swapped or corrupted bundle on a shared volume would
run with the service's privileges, and accepted advisory CVE-2026-92786 (lightgbm) needs exactly a crafted model file.

**Decision.** `serving.platform_common.read_verified_bytes` hashes the file, compares it in constant time with the
`.sha256` sidecar, and deserialises the same bytes it hashed. No sidecar or a mismatch is refused
(`HC_ALLOW_UNVERIFIED_MODEL=1` is a development-only override that logs a warning).

**Consequences.** `scripts/fingerprint_bundles.py` must run after the notebooks. Refusals increment
`hc_model_integrity_failures_total` and page as a security incident.
