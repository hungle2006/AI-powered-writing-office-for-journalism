"""Keep identity stable across release artifacts; never rebuild the pinned 3D bundle."""
import ast
import json
from pathlib import Path
import re
import unittest
from html.parser import HTMLParser

import agent_registry
import live_ai
import workflow_account
from decision_questions import questions

ROOT = Path(__file__).resolve().parents[2]
APP = "web/vercel-office"
PUBLIC = APP + "/public"
LEGACY_REPLAY = (
    "atlas", "sofia", "leo", "oliver", "mia", "noah", "eva", "emma", "kai", "luna", "hugo", "iris",
)


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


def js_list(path, identifier):
    match = re.search(r"\bconst\s+" + re.escape(identifier) + r"\s*=\s*(?:Object\.freeze\()?\s*(\[[^\n]+?\])\)?;", source(path))
    if not match:
        raise AssertionError(f"No {identifier} array in {path}")
    return tuple(ast.literal_eval(match.group(1)))


class RoleOptions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.roles = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "select":
            self.active = attrs.get("id") == "agent-role"
        if tag == "option" and self.active and attrs.get("value"):
            self.roles.append(attrs["value"])

    def handle_endtag(self, tag):
        if tag == "select":
            self.active = False


class RegistryContract(unittest.TestCase):
    def test_runtime_exports_immutable_registry_without_new_permissions(self):
        self.assertIs(live_ai.ROLES, agent_registry.ROLE_IDS)
        self.assertIs(live_ai.ROLE_INSTRUCTIONS, agent_registry.ROLE_INSTRUCTIONS)
        self.assertIs(workflow_account.ORDER, agent_registry.WORKFLOW_ORDER)
        self.assertEqual(len(agent_registry.ROLE_IDS), 12)
        self.assertEqual(len(set(agent_registry.ROLE_IDS)), 12)
        self.assertEqual(set(agent_registry.ROLE_IDS), set(agent_registry.WORKFLOW_ORDER))
        self.assertEqual(set(agent_registry.ROLE_IDS), set(agent_registry.ROLE_INSTRUCTIONS))
        with self.assertRaises(TypeError):
            agent_registry.ROLE_INSTRUCTIONS["atlas"] = "not allowed"

    def test_display_workflow_and_legacy_replay_are_not_the_same_order(self):
        self.assertEqual(agent_registry.ROLE_IDS, js_list(PUBLIC + "/office-task-state.mjs", "ROLES"))
        self.assertEqual(agent_registry.ROLE_IDS, js_list("backend/cloudflare/ai-vault.mjs", "roles"))
        self.assertEqual(agent_registry.WORKFLOW_ORDER, js_list("backend/cloudflare/ai-workflows.mjs", "roles"))
        self.assertEqual(agent_registry.WORKFLOW_ORDER, tuple(row[0] for row in js_list(PUBLIC + "/workflow-ui.mjs", "roles")))
        self.assertEqual(LEGACY_REPLAY, js_list(PUBLIC + "/replay.mjs", "ROLES"))
        self.assertNotEqual(agent_registry.ROLE_IDS, agent_registry.WORKFLOW_ORDER)
        self.assertNotEqual(agent_registry.ROLE_IDS, LEGACY_REPLAY)

    def test_launcher_and_pinned_3d_manifest_use_same_twelve_ids(self):
        launcher = RoleOptions()
        launcher.feed(source(PUBLIC + "/agent.html"))
        character_ids = [row["id"] for row in json.loads(source(PUBLIC + "/agents.json"))["agents"]]
        for surface, roles in (("launcher", launcher.roles), ("3D manifest", character_ids)):
            with self.subTest(surface=surface):
                self.assertCountEqual(roles, agent_registry.ROLE_IDS)

    def test_worker_decision_contract_matches_versioned_role_prompts(self):
        generated = source("backend/ai-cloud/decision-contract.mjs")
        payload = json.loads(generated.split("export const QUESTIONS=", 1)[1].strip().removesuffix(";"))
        self.assertEqual(payload, questions())
        self.assertEqual(payload["lead"]["criteria"], dict(agent_registry.ROLE_INSTRUCTIONS))
        self.assertEqual({key[5:] for key in payload if key.startswith("role_")}, set(agent_registry.ROLE_IDS))
