"""Stateless, synthetic demo only. Replays the deterministic fixture on approval."""
import json, tempfile, os
from pathlib import Path
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from office_graph import build_graph
def execute(approved=None):
    os.environ["OFFICE_PROVIDER"]="fixture"
    with tempfile.TemporaryDirectory() as d:
        data=Path(d)/"sample.csv";data.write_text("value\n2\n4\n6\n",encoding="utf-8")
        graph=build_graph(InMemorySaver());cfg={"configurable":{"thread_id":"synthetic-demo"}}
        events=[]
        for event in graph.stream({"csv_path":str(data),"retries":0},cfg,stream_mode="updates"):
            events.extend(event.keys())
        state=graph.get_state(cfg)
        if state.next!=("approval",):raise RuntimeError("Fixture approval checkpoint missing")
        result={"mode":"fixture","persistent":False,"status":"awaiting_approval","events":events,"draft":state.values["draft"],"facts":state.values["verified_facts"]}
        if approved is not None:
            if type(approved) is not bool:raise ValueError("Invalid approval")
            result["status"]=graph.invoke(Command(resume=approved),cfg)["status"]
        return result
