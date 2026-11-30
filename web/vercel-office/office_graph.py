"""Narrow, deterministic evidence contract for the foundation smoke test."""
import os
import csv
from pathlib import Path
from decimal import Decimal
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from openai import OpenAI

class OfficeState(TypedDict, total=False):
    csv_path: str
    verified_facts: dict
    draft: str
    retries: int
    passed: bool
    feedback: str
    status: str

def extract_metrics(state):
    with Path(state["csv_path"]).open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("No observations")
    values = [Decimal(r["value"]) for r in rows]
    if any(not v.is_finite() for v in values):
        raise ValueError("Non-finite data")
    return {"verified_facts": {"count": len(values), "mean": str(sum(values)/len(values))}, "status": "analyzed"}

def expected(facts):
    return f"Observations: {facts['count']}; mean: {facts['mean']}. [DATA_1]"

def write(state):
    target = expected(state["verified_facts"])
    provider = os.getenv("OFFICE_PROVIDER", "fixture")
    if provider == "fixture":
        draft = target
    elif provider == "live":
        client = OpenAI(api_key=os.environ["OFFICE_API_KEY"], base_url=os.environ["OFFICE_BASE_URL"], timeout=45, max_retries=1)
        response = client.chat.completions.create(model=os.environ["OFFICE_MODEL"], messages=[
            {"role":"system","content":"Return the exact verified sentence only. Do not add claims."},
            {"role":"user","content":target + "\nFeedback: " + state.get("feedback","")}])
        draft = (response.choices[0].message.content or "").strip()
    else:
        raise ValueError("Unknown OFFICE_PROVIDER")
    return {"draft": draft, "retries": state.get("retries", 0)+1, "status":"drafted"}

def review(state):
    passed = state["draft"] == expected(state["verified_facts"])
    return {"passed": passed, "feedback": "" if passed else "Draft differs from verified facts."}

def route(state):
    return "approval" if state["passed"] else "manual_review" if state["retries"] >= 3 else "write"

def manual_review(state):
    return {"status":"manual_review"}

def approval(state):
    approved = interrupt({"draft": state["draft"], "question":"Approve verified draft?"})
    return {"status": "approved" if approved is True else "rejected"}

def build_graph(checkpointer):
    g = StateGraph(OfficeState)
    for name, fn in [("extract_metrics",extract_metrics),("write",write),("review",review),("manual_review",manual_review),("approval",approval)]:
        g.add_node(name,fn)
    g.add_edge(START,"extract_metrics")
    g.add_edge("extract_metrics","write")
    g.add_edge("write","review")
    g.add_conditional_edges("review",route,{"approval":"approval","manual_review":"manual_review","write":"write"})
    g.add_edge("approval",END)
    g.add_edge("manual_review",END)
    return g.compile(checkpointer=checkpointer)
