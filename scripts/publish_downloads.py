"""Publish only verified Windows Desktop installers as immutable preview releases.

The publisher runs trusted repository code only. Artifact ZIPs are never extracted
into the workspace, executed, imported, or used to set runner environment values.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile

TRUSTED_BRANCHES = frozenset(('main',))
DESKTOP_ARTIFACT = 'ai-writing-office-windows-x64-research-preview'
MAX_ARCHIVE = 512 * 1024 * 1024
MAX_TOTAL = 1536 * 1024 * 1024


class Refused(ValueError):
    pass


def validate_run(run, repository, *, build_job=None, jobs=()):
    if (run.get('name') != 'Windows Desktop Preview'
            or run.get('path', '.github/workflows/windows-desktop.yml') != '.github/workflows/windows-desktop.yml'
            or (run.get('head_repository') or {}).get('full_name') != repository
            or run.get('repository', {}).get('full_name', repository) != repository
            or run.get('event') not in ('push', 'workflow_dispatch')
            or run.get('head_branch') not in TRUSTED_BRANCHES
            or not re.fullmatch('[a-f0-9]{40}', str(run.get('head_sha', '')))
            or type(run.get('id')) is not int or run['id'] < 1
            or type(run.get('run_attempt')) is not int or run['run_attempt'] < 1):
        raise Refused('Only same-repository successful builds on explicitly trusted branches may publish')
    if build_job:
        if build_job != 'windows-x64' or not any(j.get('name') == build_job and j.get('conclusion') == 'success'
                                               and j.get('status') == 'completed' for j in jobs):
            raise Refused('Required Windows build job has not succeeded')
        if run.get('status') not in ('in_progress', 'completed'):
            raise Refused('Build run unavailable')
        if run.get('status') == 'completed' and run.get('conclusion') != 'success':
            raise Refused('Build run failed')
    elif run.get('status') != 'completed' or run.get('conclusion') != 'success':
        raise Refused('Failed or incomplete workflow cannot publish')
    return f'build-{run["id"]}-{run["run_attempt"]}-{run["head_sha"][:12]}'


def safe_name(value, limit=80):
    return re.sub('[^A-Za-z0-9._-]+', '-', str(value)).strip('.-')[:limit] or 'artifact'


def inspect_archive(path):
    """Validate paths/budgets; identify installer bytes and bounded build metadata."""
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        if len(entries) > 20000 or sum(e.file_size for e in entries) > MAX_TOTAL:
            raise Refused('Artifact expanded size or entry count exceeds publishing budget')
        seen, installers, metadata = set(), [], []
        for entry in entries:
            name = entry.filename
            p = PurePosixPath(name)
            if (name in seen or p.is_absolute() or '\\' in name or '\x00' in name or ':' in name
                    or any(c in ('', '.', '..') for c in name.rstrip('/').split('/'))
                    or entry.flag_bits & 1 or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                raise Refused('Unsafe artifact archive member')
            seen.add(name)
            if entry.is_dir():
                continue
            if entry.file_size > MAX_ARCHIVE or entry.file_size > max(1, entry.compress_size) * 1000:
                raise Refused('Artifact member exceeds size/ratio budget')
            if p.suffix.lower() in ('.exe', '.msi'):
                if entry.file_size < 100000:
                    raise Refused('Installer too small')
                installers.append(entry)
            elif p.name == 'desktop-build.json':
                if entry.file_size > 16000:
                    raise Refused('Installer metadata exceeds budget')
                try:
                    item = json.loads(z.read(entry))
                except (ValueError, UnicodeError):
                    raise Refused('Invalid desktop metadata') from None
                if not isinstance(item, dict):
                    raise Refused('Invalid desktop metadata')
                metadata.append(item)
        if len(installers) > 8 or len(metadata) > 1:
            raise Refused('Unexpected number of installers or metadata files')
        return [e.filename for e in installers], metadata[0] if metadata else None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GitHub:
    def __init__(self, repository, token):
        if not re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
            raise Refused('Invalid repository')
        self.repository, self.token = repository, token
        self.opener = urllib.request.build_opener(NoRedirect)

    def request(self, method, path, data=None, *, raw=False):
        if path.startswith('https://'):
            url = path
            if urllib.parse.urlsplit(url).hostname != 'uploads.github.com':
                raise Refused('Unexpected upload host')
        else:
            if not path.startswith('/repos/' + self.repository + '/'):
                raise Refused('Unexpected GitHub API path')
            url = 'https://api.github.com' + path
        headers = {'Authorization': 'Bearer ' + self.token,
                   'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28',
                   'User-Agent': 'AI-Writing-Office-download-publisher'}
        if data is not None:
            headers['Content-Type'] = 'application/octet-stream' if raw else 'application/json'
            if not raw:
                data = json.dumps(data).encode()
        with self.opener.open(urllib.request.Request(url, data=data, headers=headers, method=method), timeout=120) as response:
            return json.load(response)

    def list(self, path, key):
        records = []
        for page in range(1, 21):
            data = self.request('GET', path + ('&' if '?' in path else '?') + f'per_page=100&page={page}')
            chunk = data[key] if key else data
            records.extend(chunk)
            if len(chunk) < 100:
                return records
        raise Refused('GitHub listing exceeds publisher page budget')

    def download_artifact(self, artifact_id, output):
        path = f'/repos/{self.repository}/actions/artifacts/{artifact_id}/zip'
        request = urllib.request.Request('https://api.github.com' + path,
                    headers={'Authorization': 'Bearer ' + self.token, 'Accept': 'application/vnd.github+json',
                             'User-Agent': 'AI-Writing-Office-download-publisher'})
        try:
            response = self.opener.open(request, timeout=60)
        except urllib.error.HTTPError as error:
            if error.code not in (301, 302, 303, 307, 308):
                raise
            location = error.headers.get('Location', '')
            host = urllib.parse.urlsplit(location).hostname or ''
            if (urllib.parse.urlsplit(location).scheme != 'https'
                    or not any(host.endswith(suffix) for suffix in ('.blob.core.windows.net', '.githubusercontent.com', '.amazonaws.com', '.actions.githubusercontent.com'))):
                raise Refused('Unexpected artifact download redirect')
            # The scoped GitHub token is never forwarded to signed storage URLs.
            response = self.opener.open(urllib.request.Request(location), timeout=120)
        count = 0
        with response, output.open('xb') as target:
            while chunk := response.read(1024 * 1024):
                count += len(chunk)
                if count > MAX_ARCHIVE:
                    raise Refused('Artifact archive exceeds download budget')
                target.write(chunk)
        return count


def digest_file(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def collect_artifacts(client, run, output):
    artifacts = client.list(f'/repos/{client.repository}/actions/runs/{run["id"]}/artifacts', 'artifacts')
    assets, total = [], 0
    for artifact in artifacts:
        if artifact.get('name') != DESKTOP_ARTIFACT or artifact.get('expired') is not False:
            continue
        artifact_id = artifact.get('id')
        if type(artifact_id) is not int or artifact_id < 1:
            raise Refused('Invalid artifact identity')
        if artifact.get('workflow_run', {}).get('head_sha', run['head_sha']) != run['head_sha']:
            raise Refused('Artifact commit mismatch')
        if not 1 <= artifact.get('size_in_bytes', 0) <= MAX_ARCHIVE:
            raise Refused('Artifact size outside publishing budget')
        name = f'artifact-{artifact_id}-{safe_name(artifact.get("name"))}.zip'
        archive = output / name
        total += client.download_artifact(artifact_id, archive)
        if total > MAX_TOTAL:
            raise Refused('Combined artifacts exceed publishing budget')
        sha = digest_file(archive)
        expected = artifact.get('digest')
        if expected and expected != 'sha256:' + sha:
            raise Refused('GitHub artifact SHA256 mismatch')
        installers, metadata = inspect_archive(archive)
        if len(installers) != 1 or metadata is None:
            raise Refused('Exactly one Desktop installer and verified metadata required')
        with zipfile.ZipFile(archive) as z:
            for member in installers:
                filename = f'installer-{artifact_id}-{safe_name(PurePosixPath(member).name)}'
                destination = output / filename
                with z.open(member) as source, destination.open('xb') as target:
                    while chunk := source.read(1024 * 1024):
                        target.write(chunk)
                item = {'name': filename, 'kind': 'installer', 'platform': None,
                        'artifact_id': artifact_id, 'size': destination.stat().st_size,
                        'sha256': digest_file(destination), 'signed': False,
                        'clean_machine_verified': False}
                if metadata:
                    if (metadata.get('schema') != 'office.desktop-build.v1'
                            or metadata.get('commit_sha') != run['head_sha']
                            or metadata.get('repository') != client.repository
                            or metadata.get('branch') != run['head_branch']
                            or metadata.get('platform') != 'windows-x64'
                            or metadata.get('run_id') != run['id']
                            or metadata.get('run_attempt') != run['run_attempt']
                            or metadata.get('installer') != PurePosixPath(member).name
                            or metadata.get('size') != item['size']
                            or metadata.get('sha256') != item['sha256']):
                        raise Refused('Installer metadata does not match actual bytes and workflow')
                    version = metadata.get('version')
                    if not isinstance(version, str) or not re.fullmatch(r'\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?', version):
                        raise Refused('Invalid installer version')
                    item['version'] = version
                    item['platform'] = 'windows-x64'
                assets.append(item)
    if len(assets) > 1:
        raise Refused('Multiple Desktop installers; refuse ambiguous release')
    return assets


def publish(client, run_id, *, build_job=None):
    root = f'/repos/{client.repository}'
    run = client.request('GET', f'{root}/actions/runs/{run_id}')
    jobs = client.list(f'{root}/actions/runs/{run_id}/attempts/{run.get("run_attempt", 1)}/jobs', 'jobs') if build_job else []
    tag = validate_run(run, client.repository, build_job=build_job, jobs=jobs)
    try:
        existing = client.request('GET', f'{root}/releases/tags/{tag}')
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        existing = None
    if existing:
        if existing.get('target_commitish') != run['head_sha'] or existing.get('prerelease') is not True:
            raise Refused('Existing release tag is not this preview build')
        if not existing.get('draft'):
            print('This exact build already has an immutable published download release')
            return existing
    with tempfile.TemporaryDirectory(prefix='office-downloads-') as directory:
        output = Path(directory)
        assets = collect_artifacts(client, run, output)
        if not assets:
            print('No non-expired artifacts to publish')
            return None
        release = existing or client.request('POST', root + '/releases', {
            'tag_name': tag, 'target_commitish': run['head_sha'],
            'name': f'Build {run["id"]}.{run["run_attempt"]} · {run["head_sha"][:12]}',
            'body': ('Verified Windows Desktop installer from ' + run['html_url']
                     + '\n\nCommit: `' + run['head_sha'] + '`'
                     + '\n\nPreview build; Windows installers are unsigned and have not passed clean-machine acceptance.'),
            'draft': True, 'prerelease': True, 'make_latest': 'false'})
        download_root = f'https://github.com/{client.repository}/releases/download/{tag}/'
        for asset in assets:
            asset['url'] = download_root + urllib.parse.quote(asset['name'])
        catalog = {'schema': 'office.downloads.v1', 'repository': client.repository,
                   'commit_sha': run['head_sha'], 'branch': run['head_branch'],
                   'run_id': run['id'], 'run_attempt': run['run_attempt'],
                   'workflow_name': run.get('name', 'Build'), 'workflow_url': run['html_url'],
                   'built_at': run.get('run_started_at') or run.get('created_at') or run.get('updated_at'),
                   'prerelease': True, 'tag': tag, 'assets': assets}
        (output / 'downloads.json').write_text(json.dumps(catalog, indent=2) + '\n', encoding='utf-8')
        files = [output / a['name'] for a in assets] + [output / 'downloads.json']
        checksums = '\n'.join(f'{digest_file(p)}  {p.name}' for p in files) + '\n'
        (output / 'SHA256SUMS.txt').write_text(checksums, encoding='ascii')
        files.append(output / 'SHA256SUMS.txt')
        upload_url = release['upload_url'].split('{', 1)[0]
        prior_assets = client.list(f'{root}/releases/{release["id"]}/assets', None) if existing else []
        prior = {a.get('name'): a for a in prior_assets}
        if len(prior) != len(prior_assets) or set(prior) - {p.name for p in files}:
            raise Refused('Interrupted draft contains unexpected assets; no existing asset will be replaced')
        for file in files:
            if file.name in prior:
                previous = prior[file.name]
                if previous.get('size') != file.stat().st_size or previous.get('digest') != 'sha256:' + digest_file(file):
                    raise Refused('Interrupted draft asset does not match this build; refusing overwrite')
                continue
            with file.open('rb') as stream:
                client.request('POST', upload_url + '?name=' + urllib.parse.quote(file.name), stream.read(), raw=True)
        result = client.request('PATCH', f'{root}/releases/{release["id"]}',
                                {'draft': False, 'prerelease': True, 'make_latest': 'false'})
        print('Published preview download release: ' + result['html_url'])
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', type=int, required=True)
    parser.add_argument('--build-job', choices=('windows-x64',))
    args = parser.parse_args()
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    if not token or args.run_id < 1:
        raise Refused('Workflow-scoped GitHub token and valid run ID required')
    publish(GitHub(os.environ.get('GITHUB_REPOSITORY', ''), token), args.run_id, build_job=args.build_job)


if __name__ == '__main__':
    main()
