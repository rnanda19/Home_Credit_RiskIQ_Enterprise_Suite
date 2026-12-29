#!/usr/bin/env python3
"""Write (or check) the SHA-256 fingerprint sidecar of every model bundle the services load.

Run once after the notebooks have produced the bundles on the real Home Credit data:

    python scripts/fingerprint_bundles.py            # writes <bundle>.sha256 next to every bundle
    python scripts/fingerprint_bundles.py --check    # exit 1 if any bundle is missing or does not match

The scoring services refuse to open a joblib bundle whose sidecar is missing or does not match (a pickle can
run code when it is opened), so a bundle that was replaced, corrupted or tampered with after fingerprinting is
never loaded. Ship the .sha256 files together with the bundles (compose bind mount / Kubernetes volume).
The bundles themselves are git-ignored notebook outputs and are never committed.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from service_registry import SERVICES  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def bundles() -> list[Path]:
    out = []
    for s in SERVICES:
        if s["artifact"] and s["artifact"].endswith(".joblib"):
            p = ROOT / s["mp"] / "decision_engine" / "artifacts" / s["artifact"]
            if p not in out:
                out.append(p)
    return out


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    problems = 0
    for p in bundles():
        rel = p.relative_to(ROOT)
        side = p.with_name(p.name + ".sha256")
        if not p.exists():
            print(f"missing   {rel}  (run its notebook first)")
            problems += args.check
            continue
        if (p.parent / "CI_FIXTURE_BUNDLES.txt").exists():
            print(f"note      {rel} is a SYNTHETIC CI fixture (see CI_FIXTURE_BUNDLES.txt)")
        actual = digest(p)
        if args.check:
            recorded = side.read_text(encoding="utf-8").split()[0] if side.exists() else None
            ok = recorded == actual
            print(f"{'ok      ' if ok else 'MISMATCH'}  {rel}")
            problems += not ok
        else:
            side.write_text(f"{actual}  {p.name}\n", encoding="utf-8")
            print(f"wrote     {side.relative_to(ROOT)}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
