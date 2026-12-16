"""The archived theme builder must keep serving standalone CSS snapshots."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'web' / 'galaxy-theme'))
from workspace_css import flatten_workspace_css


class WorkspaceCSS(unittest.TestCase):
    def test_two_known_imports_preserve_the_original_cascade_order(self):
        files = {
            'agent-base.css?v=split-1': b'.panel{padding:8px}',
            'office-workspace-common.css?v=split-1': b'.panel{padding:12px}',
        }
        wrapper = (b'@import "./agent-base.css?v=split-1";\n'
                   b'@import "./office-workspace-common.css?v=split-1";'
                   b'\n.panel{padding:16px}')
        self.assertEqual(flatten_workspace_css('agent.css', wrapper, files.__getitem__),
                         b'.panel{padding:8px}.panel{padding:12px}\n.panel{padding:16px}')

    def test_existing_flat_bundle_needs_no_fragment_download(self):
        data = b'.panel { color: red; }'
        self.assertIs(flatten_workspace_css('cloud-workspace.css', data, {}.__getitem__), data)

    def test_mismatched_versions_are_not_opened(self):
        wrapper = (b'@import "./cloud-workspace-base.css?v=split-1";\n'
                   b'@import "./office-workspace-common.css?v=split-2";')
        with self.assertRaises(ValueError):
            flatten_workspace_css('cloud-workspace.css', wrapper, {}.__getitem__)


if __name__ == '__main__':
    unittest.main()
