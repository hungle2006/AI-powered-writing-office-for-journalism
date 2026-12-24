import os
import sys
import tempfile
import unittest
import importlib.util
from pathlib import Path
from unittest.mock import patch
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import office_graph as office

class TestGraph(unittest.TestCase):
    def test_local_entry_point_uses_canonical_fixture(self):
        expected = Path(__file__).resolve().parents[3] / "web/vercel-office/office_graph.py"
        self.assertEqual(Path(office.__file__).resolve(), expected)

    def test_legacy_live_mode_never_constructs_provider_client(self):
        web_path=Path(__file__).resolve().parents[3]/"web/vercel-office/office_graph.py"
        spec=importlib.util.spec_from_file_location("web_office_graph",web_path)
        web=importlib.util.module_from_spec(spec);spec.loader.exec_module(web)
        for module in (office,web):
            with self.subTest(module=module.__name__),patch.dict(os.environ,{"OFFICE_PROVIDER":"live","OFFICE_API_KEY":"unapproved","OFFICE_BASE_URL":"https://unapproved.invalid","OFFICE_MODEL":"paid-model"}),patch("openai.OpenAI") as client:
                with self.assertRaisesRegex(ValueError,"approved account AI gateway"):
                    module.write({"verified_facts":{"count":1,"mean":"2"}})
                client.assert_not_called()
    def test_resume_and_reject(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ,{"OFFICE_PROVIDER":"fixture"}):
            file = Path(d)/"data.csv"
            file.write_text("value\n2\n4\n6\n", encoding="utf-8")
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
            file.write_text("value\n2\n", encoding="utf-8")
            with SqliteSaver.from_conn_string(":memory:") as saver:
                result=office.build_graph(saver).invoke({"csv_path":str(file),"retries":0},{"configurable":{"thread_id":"failure"}})
                self.assertEqual(result["status"],"manual_review")
                self.assertEqual(result["retries"],3)
                self.assertFalse(result["passed"])
