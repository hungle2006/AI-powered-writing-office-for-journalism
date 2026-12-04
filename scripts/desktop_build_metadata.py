"""Record actual installer SHA256 and GitHub build identity; never signs an installer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re


def metadata(installer, config, environ):
    installer = Path(installer)
    if installer.is_symlink() or not installer.is_file() or installer.suffix.lower() not in ('.exe', '.msi'):
        raise ValueError('Regular Windows installer required')
    if not 100000 <= installer.stat().st_size <= 1_000_000_000:
        raise ValueError('Installer size outside supported bounds')
    sha = environ.get('GITHUB_SHA', '')
    repo = environ.get('GITHUB_REPOSITORY', '')
    branch = environ.get('GITHUB_REF_NAME', '')
    run_id = environ.get('GITHUB_RUN_ID', '')
    attempt = environ.get('GITHUB_RUN_ATTEMPT', '')
    if not re.fullmatch('[a-f0-9]{40}', sha) or not re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise ValueError('GitHub repository and full commit identity required')
    if not run_id.isdecimal() or not attempt.isdecimal() or not branch or len(branch) > 200:
        raise ValueError('GitHub workflow identity required')
    version = config.get('version')
    if not isinstance(version, str) or not re.fullmatch(r'\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?', version):
        raise ValueError('Valid application version required')
    with installer.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'schema': 'office.desktop-build.v1', 'version': version,
            'repository': repo, 'commit_sha': sha, 'branch': branch,
            'run_id': int(run_id), 'run_attempt': int(attempt),
            'workflow_url': f'https://github.com/{repo}/actions/runs/{run_id}',
            'platform': 'windows-x64', 'runner_os': environ.get('RUNNER_OS', 'unknown'),
            'runner_arch': environ.get('RUNNER_ARCH', 'unknown'), 'installer': installer.name,
            'size': installer.stat().st_size, 'sha256': digest,
            'signed': False, 'channel': 'preview', 'clean_machine_verified': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--installer', required=True)
    p.add_argument('--config', default='desktop/src-tauri/tauri.conf.json')
    p.add_argument('--output', required=True)
    p.add_argument('--checksums', required=True)
    args = p.parse_args()
    data = metadata(args.installer, json.loads(Path(args.config).read_text(encoding='utf-8')), os.environ)
    Path(args.output).write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    Path(args.checksums).write_text(f'{data["sha256"]}  {data["installer"]}\n', encoding='ascii')
    print(f'Recorded Windows x64 preview installer: {data["size"]} bytes, SHA256 {data["sha256"]}')


if __name__ == '__main__':
    main()
