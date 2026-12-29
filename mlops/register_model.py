"""Register the suite's model-backed problems in an MLflow model registry, from the saved results.

Reads only what the notebooks already produced: the saved workbooks (through scripts/results_feed.py) and, when
present, the fingerprinted model bundles. It re-estimates nothing. For every problem behind a scoring service it
records one MLflow run (headline metric text, check counts, verdict, bundle SHA-256) and creates a registry version
whose alias follows the governance verdict: "champion" when the problem's saved verdict recommends it for production
and its real bundle is present, "conditional" otherwise (for example Mega Project 3 Problem 3, which fails its
significance gate). Synthetic CI fixture bundles (marked by CI_FIXTURE_BUNDLES.txt) are never registered as models.

    pip install -r requirements-ops.txt
    python mlops/register_model.py --plan                       # show what would be registered (no MLflow needed)
    python mlops/register_model.py                              # local registry: mlops/mlflow.db
    mlflow ui --backend-store-uri sqlite:///mlops/mlflow.db      # browse at http://127.0.0.1:5000

Bundles are git-ignored notebook outputs; a problem whose bundle is absent is registered without an artifact and
tagged bundle_present=false, so the registry never implies a model that does not exist.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from results_feed import MP_DIRS, problem  # noqa: E402
from service_registry import SERVICES  # noqa: E402

os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")  # no usage data leaves the institution
os.environ.setdefault("DO_NOT_TRACK", "1")
MP_OF_DIR = {v: k for k, v in MP_DIRS.items()}


def entries() -> list[dict]:
    """One registry entry per model-backed scoring service (formula services have no model to register)."""
    out = []
    seen = set()
    for s in SERVICES:
        if not s["artifact"] or not s["artifact"].endswith(".joblib"):
            continue
        mp = MP_OF_DIR[s["mp"]]
        nb = s["artifact"].split("_")[1]
        key = (mp, nb)
        if key in seen:
            continue
        seen.add(key)
        p = problem(mp, nb)
        bundle = ROOT / s["mp"] / "decision_engine" / "artifacts" / s["artifact"]
        synthetic = (bundle.parent / "CI_FIXTURE_BUNDLES.txt").exists()
        present = bundle.exists() and not synthetic
        out.append(
            {
                "name": f"home-credit-{mp.lower()}-nb{nb}",
                "service": s["id"],
                "mega_project": mp,
                "notebook": nb,
                "title": p["title"],
                "alias": "champion" if p["recommended"] and present else "conditional",
                "verdict": p["verdict"][:250],
                "checks": p["checks"],
                "headline": p["headline"][:250],
                "bundle": str(bundle.relative_to(ROOT)),
                "bundle_present": present,
                "synthetic_fixture_in_folder": synthetic,
                "bundle_sha256": hashlib.sha256(bundle.read_bytes()).hexdigest() if present else None,
            }
        )
    return out


def register(tracking_uri: str, experiment: str = "home-credit-riskiq") -> list[dict]:
    import mlflow
    from mlflow.tracking import MlflowClient

    mlflow.set_tracking_uri(tracking_uri)
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=(ROOT / "mlops" / "mlruns").as_uri())
    mlflow.set_experiment(experiment)
    client = MlflowClient()
    done = []
    for ent in entries():
        tags = {k: str(v) for k, v in ent.items() if k not in ("name",)}
        with mlflow.start_run(run_name=ent["title"]) as run:
            mlflow.set_tags(tags)
            mlflow.log_dict(ent, "governance/summary.json")
            if ent["bundle_present"]:
                mlflow.log_artifact(str(ROOT / ent["bundle"]), artifact_path="model")
            source = f"{run.info.artifact_uri}/model"
        try:
            client.create_registered_model(ent["name"], description=ent["title"])
        except Exception:  # noqa: BLE001 - already registered on a previous run
            pass
        mv = client.create_model_version(ent["name"], source=source, run_id=run.info.run_id, tags=tags)
        client.set_registered_model_alias(ent["name"], ent["alias"], mv.version)
        print(f"{ent['name']} v{mv.version} @{ent['alias']} (bundle present: {ent['bundle_present']})")
        done.append({"model": ent["name"], "version": mv.version, "alias": ent["alias"]})
    return done


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    default = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(ROOT / 'mlops' / 'mlflow.db').as_posix()}")
    ap.add_argument("--tracking-uri", default=default)
    ap.add_argument("--plan", action="store_true", help="print the entries without contacting MLflow")
    a = ap.parse_args()
    if a.plan:
        print(json.dumps(entries(), indent=2))
        return
    register(a.tracking_uri)


if __name__ == "__main__":
    main()
