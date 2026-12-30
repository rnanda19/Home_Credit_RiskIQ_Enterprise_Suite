# MP5 models (pointer)

Trained bundles are written by the notebooks to [`../decision_engine/artifacts/`](../decision_engine/artifacts/) with a `.sha256` sidecar that every scoring service checks before loading. They are git-ignored (DATA_PRIVACY.md): run the notebooks on the Kaggle data to create them; CI uses synthetic fixture bundles from `scripts/generate_ci_fixture_bundles.py`. The inventory is in [`governance/model_inventory.json`](../../governance/model_inventory.json).
