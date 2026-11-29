import json
import tempfile
from pathlib import Path
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
from office_graph import build_graph

def main():
    with tempfile.TemporaryDirectory() as d:
        data = Path(d)/"sample.csv"
        data.write_text("value\n2\n4\n6\n",encoding="utf-8")
        db = str(Path(d)/"checkpoint.sqlite")
        config = {"configurable":{"thread_id":"foundation-demo"}}
        with SqliteSaver.from_conn_string(db) as saver:
            graph = build_graph(saver)
            for event in graph.stream({"csv_path":str(data),"retries":0},config,stream_mode="updates"):
                print(json.dumps({"event":list(event.keys())},ensure_ascii=False))
            state = graph.get_state(config)
            if state.next != ("approval",):
                raise RuntimeError(f"Verification did not reach approval: {state.values.get('status')}")
        # Reopen the persistent checkpoint in a separate graph instance.
        with SqliteSaver.from_conn_string(db) as saver:
            graph = build_graph(saver)
            result = graph.invoke(Command(resume=True),config)
            assert result["status"] == "approved"
            print("PASS: checkpoint reopened; synthetic CI approval completed.")

if __name__ == "__main__":
    main()
