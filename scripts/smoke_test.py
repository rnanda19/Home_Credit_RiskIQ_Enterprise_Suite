#!/usr/bin/env python3
"""Smoke test for one running Home Credit RiskIQ scoring service - local container, staging or production.

    python scripts/smoke_test.py --service mp1-credit-default --url http://127.0.0.1:8001 --key "$API_KEY"
    python scripts/smoke_test.py --all --base https://home-credit.example.com --key "$KEY"   # every service via ingress

Checks, in order: liveness (/health), readiness (/ready: the fingerprint-verified model is loaded), the API key is
enforced (401 without it), a real score request succeeds (200, JSON, request id echoed), malformed input is
rejected (422), security headers are set (incl. Cross-Origin-Resource-Policy), and Prometheus metrics are exposed.
The probe payloads come from scripts/service_registry.py and are synthetic (no customer data). Standard library
only, so it runs anywhere. Exit code 0 = all checks passed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service_registry import SERVICES, by_id  # noqa: E402

REQUIRED_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "cross-origin-resource-policy": "same-origin",
}


def _call(method: str, url: str, key: str | None = None, body: dict | None = None, rid: str | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("X-API-Key", key)
    if rid:
        req.add_header("X-Request-ID", rid)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310 - operator-supplied URL
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read().decode()
    except urllib.error.HTTPError as err:
        return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read().decode()


def smoke(service_id: str, url: str, key: str) -> list[str]:
    svc = by_id(service_id)
    url = url.rstrip("/")
    failures: list[str] = []

    def expect(cond: bool, label: str) -> None:
        print(f"  {'ok  ' if cond else 'FAIL'} {label}")
        if not cond:
            failures.append(f"{service_id}: {label}")

    print(f"{service_id} @ {url}")
    status, _, _ = _call("GET", f"{url}/health")
    expect(status == 200, "liveness /health answers 200")
    status, _, text = _call("GET", f"{url}/ready")
    expect(status == 200, f"readiness /ready answers 200 (got {status}: {text[:120]})")
    status, _, _ = _call("POST", f"{url}{svc['score_path']}", body=svc["probe"])
    expect(status == 401, f"scoring without a key is refused with 401 (got {status})")
    status, headers, text = _call("POST", f"{url}{svc['score_path']}", key=key, body=svc["probe"], rid="smoke-0001")
    expect(status == 200, f"scoring with the key answers 200 (got {status}: {text[:160]})")
    try:
        json.loads(text)
        expect(True, "response is JSON")
    except ValueError:
        expect(False, "response is JSON")
    expect(headers.get("x-request-id") == "smoke-0001", "X-Request-ID is echoed")
    for name, value in REQUIRED_HEADERS.items():
        expect(headers.get(name) == value, f"security header {name}: {value}")
    bad = {k: ("not-a-number" if isinstance(v, (int, float)) else v) for k, v in svc["probe"].items()}
    status, _, _ = _call("POST", f"{url}{svc['score_path']}", key=key, body=bad)
    expect(status == 422, f"malformed input is rejected with 422 (got {status})")
    status, _, text = _call("GET", f"{url}/metrics")
    expect(status == 200 and "hc_requests_total" in text, "Prometheus /metrics exposes hc_requests_total")
    return failures


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--service", help="service id from scripts/service_registry.py")
    ap.add_argument("--url", help="base URL of that service")
    ap.add_argument("--all", action="store_true", help="test every service under --base/<service id>")
    ap.add_argument("--base", help="ingress base URL used with --all")
    ap.add_argument("--key", default=os.environ.get("API_KEY", ""))
    args = ap.parse_args()
    if args.all:
        if not args.base:
            ap.error("--all needs --base")
        targets = [(s["id"], f"{args.base.rstrip('/')}/{s['id']}") for s in SERVICES]
    else:
        if not (args.service and args.url):
            ap.error("give --service and --url, or --all --base")
        targets = [(args.service, args.url)]
    failures: list[str] = []
    for sid, url in targets:
        failures += smoke(sid, url, args.key)
    print(f"\n{len(failures)} failure(s)" if failures else "\nall smoke checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
