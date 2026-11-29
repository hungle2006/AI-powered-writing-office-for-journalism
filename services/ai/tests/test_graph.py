import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import office_graph as office

class TestGraph(unittest.TestCase):
    def test_resume_and_reject(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"OFFICE_PROVIDER":"fixture"}):
            file = Path(d)/"data.csv"
            file.write_text("value\n2\n4\n6\n")
            db = str(Path(d)/"checkpoint.sqlite")
            config = {"configurable":{"thread_id":"test"}}
            with SqliteSaver.from_conn_string(db) as saver:
                graph=office.build_graph(saver)
                graph.invoke({"csv_path":str(file),"retries":0},config)
                self.assertEqual(graph.get_state(config).next,("approval",))
                self.assertEqual(graph.get_state(config).values["verified_facts"],{"count":3,"mean":"4"})
            with SqliteSaver.from_conn_string(db) as saver:
                graph=office.build_graph(saver)
                self.assertEqual(graph.invoke(Command(resume=False),config)["status"],"rejected")
    def test_three_failed_attempts_never_approve(self):
        def bad(state):
            return {"draft":"wrong","retries":state.get("retries",0)+1}
        with tempfile.TemporaryDirectory() as d, patch.object(office,"write",bad):
            file=Path(d)/"data.csv"
            file.write_text("value\n2\n")
            with SqliteSaver.from_conn_string(":memory:") as saver:
                result=office.build_graph(saver).invoke({"csv_path":str(file),"retries":0},{"configurable":{"thread_id":"failure"}})
                self.assertEqual(result["status"],"manual_review")
                self.assertEqual(result["retries"],3)
                self.assertFalse(result["passed"])
