// k6 load test for one Home Credit RiskIQ scoring service - run by CI for every one of the 15 services.
//   docker run --rm -i --network host -e BASE_URL=http://127.0.0.1:8001 -e API_KEY=... \
//     -e SCORE_PATH=/score -e PAYLOAD='{"ci_fixture_feature_1":1,"ci_fixture_feature_2":2}' grafana/k6 run - < loadtest/score_load.js
// Load: a constant RATE requests per second (default 20) for 60 s against one container with one Uvicorn worker.
// Every /score request also computes the per-request reason codes. The test FAILS unless p95 latency < 50 ms (the
// alerting objective), < 1% errors and > 99% checks. In CI the model-backed services run the synthetic fixture
// bundles (scripts/generate_ci_fixture_bundles.py), so the figures measure the serving path, not a real model.
import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:8001';
const KEY = __ENV.API_KEY || '';
const RATE = parseInt(__ENV.RATE || '20');
const PATH = __ENV.SCORE_PATH || '/score';
const PAYLOAD = __ENV.PAYLOAD || '{"ci_fixture_feature_1": 1.0, "ci_fixture_feature_2": 2.0}';
const BASE_BODY = JSON.parse(PAYLOAD);

export const options = {
  scenarios: {
    scoring: {
      executor: 'constant-arrival-rate',
      rate: RATE,
      timeUnit: '1s',
      duration: __ENV.DURATION || '60s',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<50'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate>0.99'],
  },
  summaryTrendStats: ['avg', 'p(50)', 'p(95)', 'p(99)', 'max'],
};

function body() {
  // jitter every numeric field by up to +/-5% so requests are not identical (synthetic, no customer data)
  const b = {};
  for (const [k, v] of Object.entries(BASE_BODY)) {
    b[k] = typeof v === 'number' ? Math.round(v * (0.95 + Math.random() * 0.1) * 1e6) / 1e6 : v;
  }
  if (typeof b.PD === 'number') b.PD = Math.min(0.99, Math.max(0.0001, b.PD));
  return JSON.stringify(b);
}

export default function () {
  const res = http.post(`${BASE}${PATH}`, body(), {
    headers: { 'Content-Type': 'application/json', 'X-API-Key': KEY },
  });
  check(res, {
    'status 200': (r) => r.status === 200,
    'request id returned': (r) => !!r.headers['X-Request-Id'],
  });
}

export function handleSummary(data) {
  const m = data.metrics;
  const v = (name, stat) => (m[name] && m[name].values[stat] !== undefined ? m[name].values[stat] : null);
  const out = {
    service: __ENV.SERVICE || 'unknown',
    rate_rps: RATE,
    requests: v('http_reqs', 'count'),
    achieved_rps: v('http_reqs', 'rate'),
    error_rate: v('http_req_failed', 'rate'),
    p50_ms: v('http_req_duration', 'p(50)'),
    p95_ms: v('http_req_duration', 'p(95)'),
    p99_ms: v('http_req_duration', 'p(99)'),
  };
  return { stdout: JSON.stringify(out, null, 2) + '\n', 'loadtest-summary.json': JSON.stringify(out, null, 2) };
}
