"""Optional arXiv discovery adapter for the Harness's existing search tool.

Only the reviewed public keyword leaves Vercel. The private workflow retains
bounded discovery metadata, not full text, excerpts, or verified evidence.
"""
import http.client
import re
import uuid

import live_search
from harness_contract import digest, require

REGISTRY = "render_arxiv"
UPSTREAM = "https://arxiv.org"


def selected(tool, parameters):
    return tool == "search" and parameters.get("registry") == REGISTRY


def validate(parameters):
    query = parameters.get("query")
    limit = parameters.get("limit", 3)
    require(set(parameters) <= {"query", "limit", "registry", "approved_public_value"}
            and isinstance(query, str) and 1 <= len(query) <= 180 and query == query.strip()
            and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", query)
            and parameters.get("approved_public_value") == query
            and type(limit) is int and 1 <= limit <= 5,
            "Approve the exact public Render search query")


def available(owner, env):
    try:
        owners = {str(uuid.UUID(value.strip())) for value in env.get("OFFICE_SEARCH_OWNERS", "").split(",")
                  if value.strip()}
    except ValueError:
        return False
    return (owner in owners and env.get("OFFICE_SCIENTIFIC_ENABLED") == "1"
            and live_search.RENDER_PROVIDER in live_search.configured(env))


def disclose(owner, parameters, env):
    require(available(owner, env), "Owner Render discovery is not available", 503)
    validate(parameters)
    return {"action": "search", "destination": live_search.RENDER_DISCOVERY,
            "upstream": UPSTREAM, "public_value": parameters["query"],
            "limit": parameters.get("limit", 3), "data_sent": "public_value_only",
            "storage": "owner_workflow_checkpoint_metadata_only"}


def execute(owner, parameters, env, revision):
    reviewed = disclose(owner, parameters, env)
    try:
        response = live_search.get_render_results(reviewed["public_value"], env)
        rows = live_search.candidates(live_search.RENDER_PROVIDER, response, reviewed["limit"])
    except live_search.Unavailable as error:
        require(False, "Render discovery returned a known failure; no retry",
                429 if error.code == "http_429" else 503)
    except (ValueError, KeyError, TypeError, RecursionError, http.client.HTTPException):
        require(False, "Invalid Render discovery receipt; no retry", 502)
    # Transport timeouts / lost responses deliberately reach the Harness unknown-outcome hold.
    records = [{"title": row["title"], "url": row["url"], "verification": row["verification"]}
               for row in rows]
    return {"schema": "office.scientific.v1", "operation": "search", "registry": REGISTRY,
            "project_revision": revision, "status": "candidate", "llm_calls": 0, "ai_tokens": 0,
            "network_used": True, "response_sha256": digest(response), "records": records,
            "verification": "discovery_only_not_evidence",
            "limitation": "Title and arXiv URL only; not full text, citations, or claim evidence."}
