"""Model Context Protocol (MCP) server: lets AI agents use the Home Credit RiskIQ suite through governed,
read-only tools.

The agent never touches a model file: scoring tools call the deployed, authenticated FastAPI services (API key,
input validation, rate limit, Prometheus metrics), so every agent request is metered like any other client. Result
tools serve the notebooks' saved, validated results (through scripts/results_feed.py). No tool can change a model,
a threshold or a governance verdict.

    pip install -r requirements-ops.txt
    python agents/mcp_server.py                       # stdio transport (desktop and IDE agents)
    python agents/mcp_server.py --http --port 8030    # streamable HTTP at http://127.0.0.1:8030/mcp

Environment: HC_API_KEY (sent as X-API-Key) and HC_BASE_URL (default http://127.0.0.1; each service on its own
port from scripts/service_registry.py) or HC_INGRESS_URL (https://host - services under /<service id>).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from results_feed import problem, results  # noqa: E402
from service_registry import SERVICES, by_id  # noqa: E402

TIMEOUT = float(os.environ.get("HC_MCP_TIMEOUT", "10"))
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

mcp = MCPServer(
    "home-credit-riskiq",
    title="Home Credit RiskIQ",
    version="1.0.0",
    instructions=(
        "Credit-risk tools over five Mega Projects on the public Kaggle Home Credit data: scoring services "
        "(probability of default, approval, credit score, capital, stress, segments, early warning) and the saved, "
        "validated results. Quote the verdict and check counts with every result, say when a benefit figure is an "
        "ASSUMPTION-based illustration, and present scores as decision support for a credit analyst - never as a "
        "final credit decision."
    ),
)


def service_url(service_id: str) -> str:
    s = by_id(service_id)
    ingress = os.environ.get("HC_INGRESS_URL")
    if ingress:
        return f"{ingress.rstrip('/')}/{service_id}"
    return f"{os.environ.get('HC_BASE_URL', 'http://127.0.0.1').rstrip('/')}:{s['port']}"


def _call(service_id: str, method: str, path: str, body: dict | None = None) -> Any:
    try:
        base = service_url(service_id)
    except KeyError:
        return {"error": f"unknown service {service_id!r}", "services": [s["id"] for s in SERVICES]}
    headers = {"X-API-Key": os.environ.get("HC_API_KEY", "")}
    try:
        r = httpx.request(method, base + path, json=body, headers=headers, timeout=TIMEOUT)
    except httpx.HTTPError as e:
        return {"error": f"service {service_id} unreachable ({type(e).__name__}) - start it with docker compose up"}
    if r.status_code != 200:
        return {"error": f"service {service_id} returned HTTP {r.status_code}", "detail": r.text[:500]}
    return r.json()


@mcp.tool(annotations=READ_ONLY)
def list_services() -> list[dict]:
    """The 15 scoring services: id, Mega Project, scoring path and whether a model bundle backs it."""
    return [
        {"id": s["id"], "mega_project": s["mp"], "score_path": s["score_path"], "model_backed": bool(s["artifact"])}
        for s in SERVICES
    ]


@mcp.tool(annotations=READ_ONLY)
def service_health(service_id: str) -> Any:
    """Readiness of one service: ready only when its SHA-256-verified model (or reference file) is loaded."""
    return _call(service_id, "GET", "/ready")


@mcp.tool(annotations=READ_ONLY)
def service_schema(service_id: str) -> Any:
    """The input features (or fields) one service expects."""
    return _call(service_id, "GET", "/schema")


@mcp.tool(annotations=READ_ONLY)
def score(service_id: str, record: dict) -> Any:
    """Score one record with one service (probability, credit score, capital, tier or segment, with reason codes)."""
    try:
        path = by_id(service_id)["score_path"]
    except KeyError:
        return {"error": f"unknown service {service_id!r}"}
    return _call(service_id, "POST", path, record)


@mcp.tool(annotations=READ_ONLY)
def headline_results() -> dict:
    """Suite headline results as saved by the notebooks (recommended problems, checks, key metrics)."""
    r = results()
    return {k: v for k, v in r.items() if k not in ("problems",)}


@mcp.tool(annotations=READ_ONLY)
def problem_result(mega_project: str, notebook: str) -> dict:
    """Saved verdict, check count, method and headline metric for one problem, e.g. ("MP3", "03")."""
    try:
        return problem(mega_project, notebook)
    except KeyError as e:
        return {"error": str(e)}


@mcp.tool(annotations=READ_ONLY)
def problems_needing_review() -> list[dict]:
    """Problems whose saved verdict does not recommend production use."""
    return [p for p in results()["problems"] if not p["recommended"]]


@mcp.resource("home-credit://model-card/{mega_project}/{notebook}")
def model_card(mega_project: str, notebook: str) -> str:
    """One problem's model card (Markdown)."""
    folder = {"MP1": "01", "MP2": "02", "MP3": "03", "MP4": "04", "MP5": "05"}[mega_project.upper()]
    cards = sorted(ROOT.glob(f"{folder}_mega_project_*/model_cards/{notebook.zfill(2)}_*_MODEL_CARD.md"))
    return cards[0].read_text(encoding="utf-8") if cards else "model card not found"


@mcp.prompt()
def credit_case_review(service_id: str) -> str:
    """Prompt template: explain one scored application to a credit analyst."""
    return (
        f"Use service_health and service_schema for {service_id}, then score the applicant record. Explain the result "
        "from the returned reason codes in plain language, quote the problem's saved verdict with problem_result, "
        "and say what the analyst should verify next - the analyst decides, not you."
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Home Credit RiskIQ MCP server")
    ap.add_argument("--http", action="store_true", help="serve streamable HTTP instead of stdio")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8030)
    a = ap.parse_args()
    if a.http:
        mcp.run(transport="streamable-http", host=a.host, port=a.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
