# 0006 - One worker per container

**Status:** accepted (2026-12-29)

**Decision.** Every container runs `uvicorn --workers 1`; capacity comes from replicas (HPA). Prometheus counters,
the in-memory per-client rate limit and the loaded model are then per process and exact.

**Consequences.** The per-client limit is per replica; a shared store (for example Redis via slowapi's `storage_uri`)
is the target state for a strict global limit.
