# Roadmap

Forward-looking status and next steps for the suite. For the full,
itemized, version-by-version history of every real fix, rename, and
scope change already made, see [`CHANGELOG.md`](CHANGELOG.md) — this
file is the summary and what's-next view; `CHANGELOG.md` is the
detailed record.

## Mega Project status

| # | Mega Project | Notebooks | Recommended | Services | Docker | Tests | Sample reports | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | Underwriting & Approval Intelligence | 6/6 | 5/5 | 4 | ✅ | ✅ | restored 2026-09-10 (real docx/xlsx — see README) | **Built & hardened** |
| 2 | Regulatory Capital & Stress Testing | 6/6 | 5/5 | 2 | ✅ | ✅ | restored 2026-09-10 (real docx/xlsx — see README) | **Built & hardened** |
| 3 | Risk Segmentation | 6/6 | 4/5 (Problem 3: NOT YET STATISTICALLY ROBUST) | 4 | ✅ | ✅ | restored 2026-09-10 (real docx/xlsx — see README) | **Built & hardened** |
| 4 | Delinquency Prevention | 6/6 | 5/5 | 4 | ✅ | ✅ | restored 2026-09-10 (real docx/xlsx — see README) | **Built & hardened** |
| 5 | Liquidity & Cashflow | 6/6 | 5/5 | 1 verified (Problem 4, real bundle produced 2026-09-08, reconfirmed 2026-09-10 after a path-resolution hardening fix) | ✅ | partial | restored 2026-09-10 (real docx/xlsx — see README) | **Built & verified**, hardening in progress |

**Suite total: 24 of 25 real problems statistically robust and
recommended for production**, per your own real, current
`00_suite_executive_summary.json`. The 1 disclosed exception is Mega
Project 3's Problem 3 (Repayment Behavior Segmentation), which fails the
`cramers_v_ci_excludes_zero` significance gate on your real data — a
separate, stricter check from the structural pipeline-integrity checks it
does pass. See that problem's own `MODEL_CARD.md` for the full detail.

Each built Mega Project's own `README.md` and `CHANGELOG.md` (in its
own folder) carry the problem-by-problem detail; this table is the
suite-wide summary.

## Hardening track — status

Mega Projects 1-4 are at full parity on:

- Real notebooks, verified end-to-end (execute → 0 errors → clear
  outputs → `nbformat` validate → Playwright network-blocked dashboard
  check → LibreOffice headless workbook recalc check) — **except Mega
  Project 4's Problems 3-6**, which per an explicit 2026-09-01 policy
  change were instead verified with small, hand-built test cases plus a
  syntax/AST check and `nbformat.validate()`, with no fixture execution;
  see that Mega Project's own README for the full disclosure. All
  `sample_reports/` fixture-era folders (Mega Projects 1-4) were removed
  2026-09-02 — superseded by the real GitHub Pages live dashboards —
  then restored 2026-09-10 with real Word/Excel files from each Mega
  Project's own full-scale rerun (see each Mega Project's own README).
- Deployable FastAPI services for every problem where a per-record
  service is a meaningful thing to build (population-level analyses
  deliberately have none — see each Mega Project's own README for the
  disclosed scope boundary), with Docker Compose orchestration and a
  pytest suite verifying each service bit-identical against an
  independent reference computation. 15 services total across all 5
  Mega Projects (4 + 2 + 4 + 4 + 1).
- CI (`ci.yml` notebook-syntax + unit-tests, `ci.yml`/`security.yml` (formerly code-quality.yml)
  pyflakes/black/bandit) running across Mega Projects 1-4.
- GitHub Pages live dashboards for all 3 of Mega Projects 1-3's problems,
  plus Mega Project 4's Problems 1-2 (the only ones with a fixture-
  generated dashboard to publish).
- An architecture flow diagram (Mermaid + PNG) embedded directly in each
  Mega Project's own `README.md`.
- **Real `X-API-Key` authentication on every `/schema` and `/score`
  endpoint of all 14 deployable services** (`/health` stays open, for
  liveness probes), plus real per-request explainability
  (`"top_reasons"` on every classifier-backed service,
  `"distance_to_each_segment"` on every clustering-backed one). Retrofit
  onto the 10 pre-existing Mega Project 1-3 services in [1.9.7]; built in
  from day one for Mega Project 4's 4 new services in [1.9.8] — closing
  this suite's own version of the exact gap the AMEX RiskIQ Enterprise
  Credit Risk Platform (a separate personal portfolio project of mine,
  unaffiliated with American Express) documents having found and fixed
  in its own hardening history. See `CHANGELOG.md` [1.9.7]/[1.9.8] for
  the full detail.

Mega Project 5 is built (6/6 notebooks) and verified end-to-end, with all
5 problems recommended for production. **Update, 2026-09-02:** its
documentation hardening is now complete — architecture diagram
(`docs/mp5_architecture_flow.mmd`/`.png`), Problem 4's real deployable
service (`services/prepayment_segment_assignment_service.py`), Docker
packaging (`docker/`), a real integration test (`tests/`), and CI/Makefile
wiring are all in place, matching Mega Projects 1-4's pattern exactly.
**Update, 2026-09-08:** Notebook 04 was re-run and produced the real
`.joblib` bundle, verified against the deployable service — see
`README.md`/`CHANGELOG.md` for that detail. **Update, 2026-09-10:** a real
bug was found and fixed in Notebook 04's path-resolution code — the
`.ipynb` still had the old auto-detecting `_find_suite_root()` logic
(a fallback candidate list starting with a Downloads-folder guess),
which could silently resolve to the wrong working copy depending on
where Jupyter's kernel launched from, even though its `.py` mirror file
had already been hardened against this on 2026-09-08. Fixed by hardcoding
`SUITE_ROOT` to the real OneDrive working copy, matching every other
fixed notebook in the suite. Re-run end-to-end after the fix: same real
result, bit-identical to the 2026-09-08 run (k=3, silhouette 0.3828,
291,635/307,511 real applicants with payment history, 7/7 integrity
checks pass) — confirms the fix changes nothing about the real output,
only removes the ambiguity in how the notebook finds itself. **Disclosed
remaining gap:** the other 28 notebooks in the suite (all of Mega
Projects 1-4 and this Mega Project's Notebooks 01/02/03/05) still carry
the older auto-detecting path logic with the same Downloads-folder
fallback candidate. It has not caused an incident in any of them, but it
is the same class of risk that caused this one — extending the same
hardcoded-`SUITE_ROOT` fix suite-wide is an open, disclosed item (see
Immediate next steps below).

## What's not yet done

- **Kaggle notebook/dataset packaging** hasn't been done yet.

## Fixed since the above was written (2026-09-08)

- **Repo-wide `black` reformat**: done. All 38 files `black --check` used
  to flag are reformatted (pure style, zero logic change -- every existing
  test suite re-verified passing afterward). CI's lint gate
  (`.github/workflows/ci.yml` + `security.yml` (formerly code-quality.yml)) is now blocking, not advisory --
  the `|| true` fallback on both `pyflakes` and `black --check` is gone.
- **Verified container build & run**: done, for real, in CI --
  `.github/workflows/ci.yml` (container and tls jobs, formerly docker-build-verify.yml) builds and runs all 5 Mega
  Projects' Docker images on GitHub Actions' own `ubuntu-latest` runners
  (Docker ships preinstalled there) and curls each one's real `/health`
  endpoint inside the running container. This build environment still has
  no local Docker daemon, so local verification remains structural only --
  but the actual `docker build && docker run` this file used to say had
  never been performed now runs on every push, using synthetic fixture
  model bundles (`scripts/generate_ci_fixture_bundles.py` -- proves the
  image builds and the service starts, proves nothing about model
  quality, which is validated separately at the notebook level on the
  real dataset).
- **File-based model registry**: done -- see `MODEL_REGISTRY.md`.
- **Data privacy/PII documentation**: done -- see `DATA_PRIVACY.md`.
- **OAuth2/JWT authentication**: done -- every service now accepts a real
  OAuth2/JWT Bearer token (issued by its own `POST /token`, HS256-signed,
  scoped, real expiry) as an alternative to the existing `X-API-Key`
  header, via `serving.auth_common.require_auth`. The static API key is
  kept as a documented secondary path for simple machine-to-machine batch
  callers, not removed -- see `README.md`/`CHANGELOG.md` [2.1.3].
- **MP2 Docker image bug found and fixed by the new Docker verification
  job, on its very first real run**: `02_mega_project_2_regulatory_capital/docker/Dockerfile`
  was missing `COPY src/serving /app/src/serving`, so its container
  crashed on import at startup and never served `/health` -- invisible
  until a real `docker build`/`docker run` was performed against it for
  the first time. Fixed; all 5 Mega Projects now build, run, and pass
  their `/health` check in CI.
- **Production drift monitoring**: extended from 1 of 10 eligible models
  to 4 of 10 (2026-10-14) -- see `MONITORING.md` for the real job, the
  real baseline generator (now handling both classifier and `KMeans`
  bundles), and the honest current scope: MP3 Problems 2/4 and MP4
  Problems 3/4 have real PSI + data-quality baselines against real
  Kaggle-trained bundles, with the drift `ALERT` path live-verified on
  2 of them. 6 of 10 eligible models remain `BLOCKED`, disclosed, not
  silently skipped -- pending 2 missing raw tables
  (`previous_application.csv`, `installments_payments.csv`). The other
  15 problems in the suite either have no trained bundle to monitor or
  are out of this item's current scope -- same shape of gap the AMEX
  platform discloses for its own monitoring job, narrower than before.
- **Real API hardening -- rate limiting + TLS termination**: done.
  `src/serving/rate_limit_common.py` adds real, tested, per-process
  slowapi rate limiting to every `/token`, `/schema`, `/score` (and MP2's
  `/score/{scenario}`) route across all 15 services (both shared
  factories + all standalone services) -- 6 new tests, including a real
  end-to-end proof against the real scoring-service factory (60 real
  calls succeed, the 61st gets a real 429). TLS termination is verified
  end-to-end in CI (`tls-termination-verify` job) for **all 15 services**
  (extended 2026-09-10 from one flagship service) -- a real self-signed
  cert, a real nginx TLS listener, real HTTPS requests reaching every real
  running service. **Also wired into `docker-compose.yml` for real
  local/production use as of 2026-09-10** -- each Mega Project now has an
  opt-in `docker/docker-compose.tls.yml` adding a real `nginx`
  TLS-terminating service and unpublishing every backend's plain-HTTP
  port, plus a shared `scripts/generate_local_tls_cert.sh`. See `TLS.md`
  for the current honest scope (self-signed only, no automatic renewal --
  both disclosed, open items).
- **Real load testing**: extended from 1 of 15 services to all 15
  (2026-10-14) -- see `LOAD_TESTING.md`. Every real, deployable service
  now has its own bespoke, real Locust load test run against a real
  live instance; every failure across all 15 runs was confirmed to be
  the rate limiter's own `429` (zero `5xx`/timeout/connection errors
  suite-wide). Explicit p95/p99/max latency ceilings and a throughput
  floor are now set per service, derived from the measured 15-run
  baseline plus an explicit margin (never invented ahead of the data).
  The review also found and fixed a real rate-limiter keying bug
  specific to MP2 Problem 2's path-parameterized endpoint (see
  `CHANGELOG.md` [2.3.0] and `LOAD_TESTING.md`'s own writeup). Honest
  scope unchanged in one respect: every run is synthetic local load
  from one machine, not genuine unpredictable production traffic, and
  not yet a sustained/soak or multi-source-IP profile -- see
  `LOAD_TESTING.md`'s "Honest scope" section.

- **Real ECOA/Reg B adverse-action notices**: done -- see
  `ADVERSE_ACTION.md`. `src/serving/adverse_action_common.py` turns this
  suite's existing real explainability output into plain-English,
  ECOA/Reg B-style "specific reasons," with sex/marital-status/age and two
  real fair-lending-proxy features (social-circle default history, coarse
  geography) structurally removed from the customer-facing reason list at
  generation time, not just documented as a risk. Wired into every
  factory-built classifier service via `build_scoring_app()`'s new
  `POST /adverse-action-notice` endpoint (HYPER). 13 new tests, full suite
  65/65 passing. Does not audit the underlying model for disparate impact
  -- that remains the separate, permanently-open fair-lending/bias-audit
  gap.

- **Real end-to-end integration testing**: done, for all 15 services --
  see `E2E_TESTING.md`. `src/testing/e2e_process_harness.py` launches a
  real service as a real `uvicorn` subprocess and talks to it over real
  HTTP (`requests`, a real socket), closing the gap that every prior
  service test used in-process `TestClient` only. Started 2026-09-08 with
  3 services (MP1 Problem 1, MP3 Problem 2, MP5 Problem 4); extended
  2026-09-10 to the remaining 12 -- all 4 MP1 services, both MP2 services
  (real, independently hand-recomputed Basel Vasicek/ASRF values, no model
  bundle needed), all 4 MP3 services, and all 4 MP4 services (this Mega
  Project's first E2E coverage of any kind). 56 real end-to-end tests
  total, wired into the existing CI matrix job for free -- no workflow
  change needed, `pytest tests/ -v` picks up every new file automatically.

## Immediate next steps (in order)

1. Extend Mega Project 5 Notebook 4's hardcoded-`SUITE_ROOT` path-resolution
   fix (2026-09-10) to the remaining 28 notebooks in the suite, closing the
   same disclosed Downloads-fallback risk everywhere, not just here. Still
   open as of 2026-10-14 -- 94 files in the suite still reference
   `_find_suite_root()`/the Downloads-folder fallback candidate, verified
   directly, not assumed.
2. **Added 2026-10-14, current priority order (see `LOAD_TESTING.md`,
   `MONITORING.md`):**
   1. Resilience/failure-recovery tests (auth-expiry, malformed-request,
      dependency-failure, timeout, restart/recovery) -- the single
      largest untested dimension now that load-test breadth is complete.
   2. Observability + SLOs (structured logs, request IDs, a
      machine-readable cross-service health report) -- needed before any
      unified release gate can mean anything.
   3. The 2 missing raw tables (`previous_application.csv`,
      `installments_payments.csv`) -- the one blocker genuinely outside
      this repo's own code, needed to move monitoring onboarding past
      4 of 10.
   4. Repo hygiene cleanup (6 stray `commit_msg*.txt` files at the repo
      root, an empty root `tests/` directory) -- low effort, already
      identified in `VALIDATION_REPORT.md`, still open.
3. Revisit the deferred items above (Kaggle packaging, the `SUITE_ROOT`
   extension) once the above is complete.
