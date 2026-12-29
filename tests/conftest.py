"""Shared fixtures for the repository-level tests (security controls, generated platform files, site)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

TEST_KEY = "pytest-key-alpha"


@pytest.fixture()
def fixture_bundle(tmp_path):
    """A synthetic two-feature scoring bundle written with its SHA-256 sidecar (as a real one must be)."""
    from generate_ci_fixture_bundles import scoring_bundle
    from serving.platform_common import dump_fingerprinted

    return dump_fingerprinted(scoring_bundle(), tmp_path / "bundle.joblib")


@pytest.fixture()
def keyed_env(monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setenv("HC_API_KEYS", f"analyst-ui:{TEST_KEY},batch-job:pytest-key-beta")
    monkeypatch.delenv("HC_ALLOW_UNVERIFIED_MODEL", raising=False)
    return {"X-API-Key": TEST_KEY}
