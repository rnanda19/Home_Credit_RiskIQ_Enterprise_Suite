# make help - one-word commands for the whole suite (Linux, macOS, WSL; on Windows run the commands inside)
CODE = src tests scripts agents mlops orchestration docs/architecture demo $(wildcard 0*_mega_project_*/services) $(wildcard 0*_mega_project_*/tests)
SERVICE ?= mp1-credit-default
URL ?= http://127.0.0.1:8001
.PHONY: help install dev lint format test check fixtures fingerprints up down smoke load k8s-validate register pipeline-plan pipeline monitor agent site reports governance platform clean

help:            ## list the commands
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk 'BEGIN {FS=":.*## "}; {printf "  \033[32m%-15s\033[0m %s\n", $$1, $$2}'

install:         ## notebook and library dependencies (pinned)
	pip install -c constraints.txt -r requirements.txt

dev:             ## developer tools, test dependencies and git hooks
	pip install -c constraints.txt -r requirements-dev.txt && pre-commit install

lint:            ## black, isort, flake8, mypy (as CI)
	black --check $(CODE)
	isort --check-only $(CODE)
	flake8 $(CODE)
	mypy

format:          ## auto-format the code
	isort $(CODE)
	black $(CODE)

test:            ## every test suite (repository, shared library, then each Mega Project in its own folder)
	pytest tests src/tests
	for p in 0*_mega_project_*; do (cd $$p && pytest tests) || exit 1; done

check: lint test ## everything CI runs on Python code
	python scripts/check_notebook_syntax.py
	python scripts/build_site.py --check
	python scripts/generate_platform.py --check
	python scripts/build_report_packs.py --check
	python scripts/build_governance.py --check
	python scripts/check_report_consistency.py --no-write

fixtures:        ## synthetic CI fixture bundles (NOT real models) for local container runs
	python scripts/generate_ci_fixture_bundles.py

fingerprints:    ## write the SHA-256 sidecars after running the notebooks on the real data
	python scripts/fingerprint_bundles.py

up:              ## all 15 services + Prometheus (9090) + Alertmanager (9093) + Grafana (3000)
	docker compose up -d --build

down:            ## stop the local stack
	docker compose down

smoke:           ## smoke test one service: make smoke SERVICE=mp1-credit-default URL=http://127.0.0.1:8001
	python scripts/smoke_test.py --service $(SERVICE) --url $(URL) --key $$API_KEY

load:            ## k6 load test of mp1-credit-default: 20 requests/s for 60 s, p95 must stay under 50 ms
	docker run --rm -i --network host -e BASE_URL=$(URL) -e API_KEY=$$API_KEY grafana/k6:1.8.3 run - < loadtest/score_load.js

k8s-validate:    ## render and validate the Kubernetes manifests
	for o in staging production; do kubectl kustomize deploy/k8s/overlays/$$o | kubeconform -strict -summary -kubernetes-version 1.31.0 -; done

register:        ## register the model-backed problems in MLflow (alias follows each verdict)
	python mlops/register_model.py

pipeline-plan:   ## show the 31-notebook run order (Prefect flow)
	python orchestration/pipeline_flow.py --plan

pipeline:        ## run all 31 notebooks in order (needs the Kaggle data and project_config.json)
	python orchestration/pipeline_flow.py

monitor:         ## schedule the monthly monitoring job with Prefect - keeps running
	python orchestration/pipeline_flow.py --serve-monitoring

agent:           ## start the MCP server for AI agents (stdio)
	python agents/mcp_server.py

reports:         ## one feed per unit -> Word, Excel, PowerPoint, PDF, HTML, Power BI pack (docs/reports/<unit>/)
	python scripts/build_report_packs.py
	python scripts/build_governance.py
	python scripts/build_site.py
	python scripts/check_report_consistency.py

governance:      ## governance pack and platform config from what the repository holds
	python scripts/build_governance.py

site:            ## refresh the website, the README results and the architecture diagram
	python docs/architecture/build_architecture.py
	python scripts/build_site.py

platform:        ## regenerate Dockerfiles, compose files, Kubernetes base and Prometheus config from the registry
	python scripts/generate_platform.py

clean:           ## remove local run outputs
	rm -rf orchestration/runs mlops/mlruns mlops/mlflow.db .pytest_cache .mypy_cache
