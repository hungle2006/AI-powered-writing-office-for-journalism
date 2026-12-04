import copy
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
import zipfile

from scripts.desktop_build_metadata import metadata
from scripts.publish_downloads import GitHub, Refused, collect_artifacts, inspect_archive, publish, validate_run

REPO = 'hungle2006/AI-powered-writing-office-for-journalism'
SHA = 'a' * 40
RUN = {'id': 123, 'run_attempt': 1, 'head_sha': SHA,
       'head_repository': {'full_name': REPO}, 'event': 'push',
       'head_branch': 'main', 'status': 'completed',
       'conclusion': 'success', 'name': 'Windows Desktop Preview',
       'html_url': f'https://github.com/{REPO}/actions/runs/123',
       'updated_at': '2026-12-04T10:00:00Z'}


def archive_bytes(entries):
    result = io.BytesIO()
    with zipfile.ZipFile(result, 'w') as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return result.getvalue()


class FakeGitHub:
    repository = REPO

    def __init__(self, raw, *, expired=False, run=None):
        self.raw, self.expired = raw, expired
        self.run = run or copy.deepcopy(RUN)
        self.uploaded = {}
        self.calls = []
        self.existing = None
        self.prior_assets = []

    def list(self, path, key):
        if key is None:
            return self.prior_assets
        if key == 'jobs':
            return [{'name': 'windows-x64', 'conclusion': 'success', 'status': 'completed'}]
        return [{'id': 50, 'name': 'ai-writing-office-windows-x64-research-preview', 'expired': self.expired,
                 'size_in_bytes': len(self.raw), 'digest': 'sha256:' + hashlib.sha256(self.raw).hexdigest(),
                 'workflow_run': {'head_sha': SHA}}]

    def download_artifact(self, artifact_id, output):
        output.write_bytes(self.raw)
        return len(self.raw)

    def request(self, method, path, data=None, *, raw=False):
        self.calls.append((method, path, data))
        if method == 'GET' and '/actions/runs/' in path:
            return self.run
        if method == 'GET' and '/releases/tags/' in path:
            if self.existing:
                return self.existing
            raise urllib.error.HTTPError(path, 404, 'Not found', {}, None)
        if method == 'POST' and path.endswith('/releases'):
            self.assert_create = data
            return {'id': 22, 'upload_url': f'https://uploads.github.com/repos/{REPO}/releases/22/assets{{?name,label}}'}
        if method == 'POST' and raw:
            name = path.split('?name=', 1)[1]
            self.uploaded[name] = data
            return {'name': name}
        if method == 'PATCH':
            self.assert_publish = data
            return {'html_url': f'https://github.com/{REPO}/releases/tag/build-123-1-{SHA[:12]}'}
        raise AssertionError((method, path))


class Downloads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.installer = self.root / 'Office_0.30.1_x64-setup.exe'
        self.installer.write_bytes(b'MZ' + b'installer-data' * 9000)
        self.env = {'GITHUB_SHA': SHA, 'GITHUB_REPOSITORY': REPO,
                    'GITHUB_REF_NAME': RUN['head_branch'], 'GITHUB_RUN_ID': '123',
                    'GITHUB_RUN_ATTEMPT': '1', 'RUNNER_OS': 'Windows', 'RUNNER_ARCH': 'X64'}
        self.meta = metadata(self.installer, {'version': '0.30.1'}, self.env)
        self.raw = archive_bytes({self.installer.name: self.installer.read_bytes(),
                                  'desktop-build.json': json.dumps(self.meta),
                                  'report.txt': 'Successful build'})

    def tearDown(self):
        self.tmp.cleanup()

    def test_non_desktop_workflow_rejected(self):
        with self.assertRaises(Refused):
            validate_run({**RUN, 'name': '3D preview'}, REPO)

    def test_actual_installer_identity_and_checksum(self):
        self.assertEqual(self.meta['sha256'], hashlib.sha256(self.installer.read_bytes()).hexdigest())
        self.assertEqual(self.meta['version'], '0.30.1')
        self.assertEqual(self.meta['runner_arch'], 'X64')
        self.assertFalse(self.meta['signed'])
        self.assertFalse(self.meta['clean_machine_verified'])
        with self.assertRaises(ValueError):
            metadata(self.installer, {'version': '0.30.1'}, {**self.env, 'GITHUB_SHA': 'bad'})

    def test_trust_boundary_and_success_gate(self):
        self.assertEqual(validate_run(RUN, REPO), 'build-123-1-' + SHA[:12])
        for key, value in [('head_branch', 'attacker-branch'), ('event', 'pull_request'),
                           ('conclusion', 'failure'), ('status', 'in_progress'),
                           ('head_repository', {'full_name': 'fork/repo'}), ('head_repository', None)]:
            with self.subTest(key=key), self.assertRaises(Refused):
                validate_run({**RUN, key: value}, REPO)
        active = {**RUN, 'status': 'in_progress', 'conclusion': None}
        jobs = [{'name': 'windows-x64', 'conclusion': 'success', 'status': 'completed'}]
        self.assertTrue(validate_run(active, REPO, build_job='windows-x64', jobs=jobs))
        with self.assertRaises(Refused):
            validate_run(active, REPO, build_job='windows-x64', jobs=[])

    def test_only_verified_installer_is_published(self):
        client = FakeGitHub(self.raw)
        result = collect_artifacts(client, RUN, self.root)
        self.assertEqual(len(result), 1)
        installer = next(x for x in result if x['kind'] == 'installer')
        self.assertEqual(installer['sha256'], self.meta['sha256'])
        self.assertEqual(installer['platform'], 'windows-x64')
        self.assertEqual(installer['version'], '0.30.1')
        self.assertEqual((self.root / installer['name']).read_bytes(), self.installer.read_bytes())

    def test_metadata_tampering_and_archive_traversal_are_rejected(self):
        for name in ('../escaped.exe', '/escaped.exe', 'C:/escaped.exe', 'dir\\escaped.exe'):
            bad = self.root / 'bad.zip'
            bad.write_bytes(archive_bytes({name: b'installer' * 20000}))
            with self.assertRaises(Refused):
                inspect_archive(bad)
        changed = {**self.meta, 'commit_sha': 'b'*40}
        raw = archive_bytes({self.installer.name: self.installer.read_bytes(), 'desktop-build.json': json.dumps(changed)})
        with self.assertRaises(Refused):
            collect_artifacts(FakeGitHub(raw), RUN, self.root)

    def test_no_expired_or_failed_build_publication(self):
        expired = FakeGitHub(self.raw, expired=True)
        self.assertIsNone(publish(expired, 123))
        self.assertFalse(any(method == 'POST' for method, _, _ in expired.calls))
        failed = FakeGitHub(self.raw, run={**RUN, 'conclusion': 'failure'})
        with self.assertRaises(Refused):
            publish(failed, 123)
        self.assertFalse(any(method == 'POST' for method, _, _ in failed.calls))

    def test_draft_then_assets_catalog_checksums_then_publish(self):
        client = FakeGitHub(self.raw)
        result = publish(client, 123)
        self.assertIn('/releases/tag/', result['html_url'])
        self.assertTrue(client.assert_create['draft'])
        self.assertTrue(client.assert_create['prerelease'])
        self.assertEqual(client.assert_create['make_latest'], 'false')
        self.assertFalse(client.assert_publish['draft'])
        catalog = json.loads(client.uploaded['downloads.json'])
        self.assertEqual(catalog['schema'], 'office.downloads.v1')
        self.assertEqual(catalog['commit_sha'], SHA)
        self.assertEqual(len(catalog['assets']), 1)
        sums = client.uploaded['SHA256SUMS.txt'].decode()
        for name, raw in client.uploaded.items():
            if name != 'SHA256SUMS.txt':
                self.assertIn(hashlib.sha256(raw).hexdigest() + '  ' + name, sums)
        self.assertTrue(all(a['url'].startswith(f'https://github.com/{REPO}/releases/download/') for a in catalog['assets']))

    def test_artifact_download_never_forwards_token_to_storage(self):
        class RedirectingOpener:
            def __init__(self, location):
                self.location, self.requests = location, []
            def open(self, request, timeout):
                self.requests.append(request)
                if len(self.requests) == 1:
                    raise urllib.error.HTTPError(request.full_url, 302, 'Redirect',
                                                 {'Location': self.location}, None)
                return io.BytesIO(b'archive-bytes')
        client = GitHub(REPO, 'workflow-token')
        allowed = RedirectingOpener('https://results.blob.core.windows.net/signed-archive')
        client.opener = allowed
        client.download_artifact(50, self.root / 'download.zip')
        self.assertEqual(allowed.requests[0].get_header('Authorization'), 'Bearer workflow-token')
        self.assertIsNone(allowed.requests[1].get_header('Authorization'))
        client.opener = RedirectingOpener('https://attacker.invalid/archive')
        with self.assertRaises(Refused):
            client.download_artifact(50, self.root / 'blocked.zip')
        self.assertFalse((self.root / 'blocked.zip').exists())

    def test_published_release_is_never_overwritten(self):
        client = FakeGitHub(self.raw)
        client.existing = {'target_commitish': SHA, 'prerelease': True, 'draft': False}
        self.assertEqual(publish(client, 123), client.existing)
        self.assertFalse(any(method in ('POST', 'PATCH') for method, _, _ in client.calls))
        # An interrupted draft resumes only when retained assets match exact bytes.
        client.existing = {'id': 22, 'target_commitish': SHA, 'prerelease': True, 'draft': True,
                           'upload_url': f'https://uploads.github.com/repos/{REPO}/releases/22/assets{{?name,label}}'}
        client.prior_assets = [{'name': 'installer-50-'+self.installer.name, 'size': self.installer.stat().st_size,
                                'digest': 'sha256:' + self.meta['sha256']}]
        publish(client, 123)
        self.assertNotIn('installer-50-'+self.installer.name, client.uploaded)
        client.prior_assets[0]['digest'] = 'sha256:' + '0'*64
        with self.assertRaises(Refused):
            publish(client, 123)


if __name__ == '__main__':
    unittest.main()
