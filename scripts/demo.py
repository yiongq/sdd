"""Offline smoke test for the bundled workflow. Only the temporary copy changes."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def demo(work):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('GIT_', 'GITHUB_', 'SDD_'))}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1', HOME=str(work),
               GIT_TERMINAL_PROMPT='0', PYTHONUTF8='1', CI='1', SDD_NO_GH='1')
    project = work / 'demo'
    shutil.copytree(ROOT / 'examples/invoice-sorter', project, ignore=shutil.ignore_patterns('.git', 'node_modules', '.env*'))
    shutil.copyfile(ROOT / 'scripts/spec-check.py', project / '.sdd/spec-check.py')

    def run(*args, expected=0):
        command = list(args) if args[0] == 'git' else [sys.executable, '.sdd/spec-check.py', *args]
        result = subprocess.run(command, cwd=project, env=env, capture_output=True,
                                encoding='utf-8', timeout=30)
        if result.returncode != expected:
            raise RuntimeError(f'{args[0]} exit {result.returncode}: {result.stdout}{result.stderr}')
        return result.stdout

    run('git', 'init', '-q', '-b', 'main')
    run('git', 'add', '-A')
    run('git', '-c', 'user.name=Example', '-c', 'user.email=demo@example.org',
        'commit', '-qm', 'chore: example')
    fingerprint = run('--fingerprint')
    if fingerprint.count(': clean') != 3 or fingerprint.count('v=' + (ROOT/'VERSION').read_text().strip()) != 3:
        raise RuntimeError(fingerprint)
    report = run('--all', '--report')
    if '拦 0 条 · 警 0 条' not in report:
        raise RuntimeError(report)
    print('1. Clean baseline /', report.strip())
    status = run('--status')
    if '01-summary-archive' not in status or 'owner 验收' not in status:
        raise RuntimeError(status)
    print('2. Awaiting owner acceptance / 01-summary-archive')
    spec = project/'docs/architecture/01-summary-archive/spec.md'
    spec.write_text(spec.read_text(encoding='utf-8').replace('Status: ready', 'Status: implemented'),
                    encoding='utf-8')
    run('git', 'add', '--', str(spec))
    refused = run('--staged', expected=1)
    if '拦 approval' not in refused:
        raise RuntimeError(refused)
    print('3. Missing approval blocked / 缺少验收批准，已拦截')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as directory:
        demo(Path(directory))
