# Runbook - Home Credit RiskIQ scoring services

Fifteen services (ids in `scripts/service_registry.py`), five images, namespace `home-credit-risk`
(`home-credit-risk-staging` for staging). Every alert below is defined in `deploy/observability/alerts.yml` and
unit-tested in `alerts_test.yml`.

## First checks for any alert
```bash
kubectl -n home-credit-risk get pods -l app.kubernetes.io/part-of=home-credit-riskiq
kubectl -n home-credit-risk logs deploy/<service id> --tail=100      # JSON lines: look for "MODEL NOT LOADED"
curl -s https://home-credit.example.com/<service id>/ready
```
Locally: `docker compose ps`, `docker compose logs <service id>`, `curl localhost:<port>/ready`.

## Alerts
| Alert | Meaning | Action |
|---|---|---|
| ScoringServiceDown | Prometheus cannot scrape the service | check pod status/events; `kubectl rollout restart deploy/<id>`; if a new release caused it, roll back (below) |
| ModelNotLoaded | service up, model refused or missing; scoring answers 503 | read the startup log reason: *model file not found* → populate the volume; *no fingerprint* → run `scripts/fingerprint_bundles.py` where the bundle was produced and copy the `.sha256`; *mismatch* → see ModelIntegrityFailure |
| ModelIntegrityFailure | a bundle's SHA-256 does not match its sidecar | **security incident**: do not override. Preserve the file, compare with the fingerprinted original, find who changed the volume, restore the known-good bundle + sidecar, restart pods |
| ScoringLatencyAboveSLO | p95 of `/score*` above 50 ms for 10 min | check CPU throttling and HPA (`kubectl get hpa`); scale out; look for oversized batches |
| ScoringServerErrors | more than 1% 5xx for 5 min | logs by request id; roll back if it started with a release |
| UnauthorisedRequestSpike | more than 1 rejected request/s | a client with a stale key (after rotation) or probing; check ingress logs by source |
| ClientRateLimited | one client keeps hitting its limit | contact the client owner; raise `HC_RATE_LIMIT` only with a documented reason |
| DefaultScoreDrift | live mean PD of mp1-credit-default outside 4.04%-16.15% (0.5x-2x the validated 8.07%) for an hour | run the monitoring job (`python scripts/run_all_monitoring_jobs.py`); inform model risk; do not retrain ad hoc |

## Key rotation (no downtime)
1. Add the new key: `HC_API_KEYS="app:<old>,app-v2:<new>"` in the `hc-api-keys` Secret (compose: `.env`); roll out.
2. Move the client to the new key; confirm in `hc_client_requests_total{client="app-v2"}`.
3. Remove the old entry; roll out. Requests with the old key now get 401.
JWT signing secret: rotate `JWT_SECRET_KEY` the same way; issued tokens expire within 30 minutes.

## Model bundles
Produce them by running the notebooks on the real data, then `python scripts/fingerprint_bundles.py`. Copy each
Mega Project's `decision_engine/artifacts/` (bundles **and** `.sha256` files) to `<volume>/<mega project folder>/`
of the `hc-model-bundles` volume and restart the pods. Never copy synthetic fixtures (folders containing
`CI_FIXTURE_BUNDLES.txt`).

## Release, deploy and roll back
- Release: push a tag `vX.Y.Z` → `release.yml` builds, signs, verifies and scans 5 images and attaches
  `home-credit-k8s.yaml` / `home-credit-k8s-staging.yaml` pinned to their digests.
- Deploy: `deploy.yml` runs after a successful release (staging → smoke → approval → production → smoke). It skips
  with a notice until `KUBE_CONFIG_STAGING`, `KUBE_CONFIG_PRODUCTION`, `HC_SMOKE_KEY` and `STAGING_URL` /
  `PRODUCTION_URL` exist.
- Manual roll back: `for d in $(kubectl -n home-credit-risk get deploy -o name); do kubectl -n home-credit-risk rollout undo $d; done`.

## Alert routing
Alertmanager reads the webhook URL from a file: `deploy/observability/alertmanager/secrets/webhook-url` (compose,
git-ignored) or the Kubernetes Secret `alertmanager-webhook`. Critical alerts repeat hourly, warnings every 12 hours;
a down or model-less service suppresses its own warnings.
