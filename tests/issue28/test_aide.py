#!/usr/bin/env python3
"""Exercise the real tagged control only in an explicitly labelled Focal container."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ISSUE = 28
P = argparse.ArgumentParser()
P.add_argument('--container', required=True)
P.add_argument('--task-label', required=True)
P.add_argument('--role', type=Path, default=Path(__file__).resolve().parents[2])
P.add_argument('--baseline', action='store_true')
P.add_argument('--output', type=Path, required=True)
A = P.parse_args()
A.output.mkdir(parents=True, exist_ok=True)
CASES = []

def container(*args, data=None, check=True):
    p = subprocess.run(['podman', 'exec', '-i', A.container, *args], input=data,
                       text=True, capture_output=True)
    if check and p.returncode:
        raise AssertionError(p.stdout + p.stderr)
    return p

def py(code, value=None):
    return container('python3', '-c', 'import json,sys,os,shutil\nfrom pathlib import Path\n' + code,
                     data=json.dumps(value)).stdout

def write(path, content):
    py('p,s=json.load(sys.stdin); p=Path(p); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(s)', [path, content])

def read(path):
    return container('cat', path).stdout

def exists(path):
    return py('print(Path(json.load(sys.stdin)).exists())', path).strip() == 'True'

def rm(*paths):
    py('for p in json.load(sys.stdin):\n p=Path(p)\n if p.is_dir() and not p.is_symlink(): shutil.rmtree(p)\n elif p.exists() or p.is_symlink(): p.unlink()\n', paths)

def run(name, variables, expected=0):
    play = [{'name': 'Exercise actual role control', 'hosts': 'all', 'gather_facts': False,
             'vars': dict({'ansible_python_interpreter': '/usr/bin/python3'}, **variables),
             'tasks': [{'name': 'Import the tagged role implementation',
                        'ansible.builtin.import_role': {'name': str(A.role.resolve()), 'tasks_from': 'fix-cat2'}}]}]
    with tempfile.TemporaryDirectory(prefix='ubuntu20-control-') as temp:
        path = Path(temp) / 'play.json'
        path.write_text(json.dumps(play))
        env = dict(os.environ, ANSIBLE_NOCOLOR='1', ANSIBLE_LOCAL_TEMP=temp + '/ansible-local',
                   ANSIBLE_REMOTE_TEMP='/tmp/ansible-control-test', ANSIBLE_RETRY_FILES_ENABLED='false')
        p = subprocess.run(['ansible-playbook', '-i', A.container + ',', '-c', 'containers.podman.podman',
                            '--tags', TAG, str(path)], text=True, capture_output=True, env=env)
    (A.output / (name + '.log')).write_text(p.stdout + p.stderr)
    assert (p.returncode == 0) == (expected == 0), p.stdout + p.stderr
    changes = sum(int(x) for x in re.findall(r'changed=(\d+)', p.stdout))
    CASES.append({'case': name, 'returncode': p.returncode, 'changed': changes})
    return p.stdout, changes

info = json.loads(subprocess.check_output(['podman', 'inspect', A.container], text=True))[0]
assert info['Config']['Labels'].get('codex.task') == A.task_label
assert info['Config']['Labels'].get('codex.issue') == str(ISSUE)
assert not info['Mounts'], 'Refusing any container with host/data mounts'
assert 'VERSION_ID="20.04"' in read('/etc/os-release')
assert container('systemctl', 'is-system-running', check=False).stdout.strip() in ['running', 'degraded']

TAG = 'UBTU-20-010450'
PACKAGES = ['aide', 'aide-common', 'sudo']
SCOPE = 'Actual tagged control with native Focal aideinit/aide.wrapper on a minimal controlled database; no whole-container integrity baseline claim.'
V = {'ubtu_20_010450': True, 'ansible_facts': {'packages': {'aide': []}}}
rm('/etc/aide/aide.conf.d')
py('Path("/etc/aide/aide.conf.d").mkdir()')
write('/etc/aide/aide.conf', 'database=file:/var/lib/aide/aide.db\ndatabase_out=file:/var/lib/aide/aide.db.new\ngzip_dbout=no\nreport_url=stdout\n/tmp/aide-control-fixture p+i+n+u+g+s+sha256\n')
write('/tmp/aide-control-fixture', 'trusted fixture\n')
rm('/var/lib/aide/aide.db', '/var/lib/aide/aide.db.new')
write('/var/lib/aide/aide.db.new', 'pending unapproved fixture baseline\n')
if A.baseline:
    text, changes = run('baseline-pending-database', V)
    assert not exists('/var/lib/aide/aide.db') and 'currently initialized' in text
else:
    text, changes = run('pending-database-rejected', V, expected=1)
    assert not exists('/var/lib/aide/aide.db')
    assert read('/var/lib/aide/aide.db.new') == 'pending unapproved fixture baseline\n'
    assert 'Review and explicitly approve' in text and 'currently initialized' not in text
    rm('/var/lib/aide/aide.db.new')
    _, changes = run('fresh-initialization', V)
    assert changes > 0 and exists('/var/lib/aide/aide.db')
    container('aide.wrapper', '--check')
    original = read('/var/lib/aide/aide.db')
    _, changes = run('repeat-both-databases', V)
    assert changes == 0 and read('/var/lib/aide/aide.db') == original
    rm('/var/lib/aide/aide.db.new')
    _, changes = run('existing-active-only', V)
    assert changes == 0 and read('/var/lib/aide/aide.db') == original
    rm('/var/lib/aide/aide.db')
    _, changes = run('disabled', dict(V, ubtu_20_010450=False))
    assert changes == 0 and not exists('/var/lib/aide/aide.db') and not exists('/var/lib/aide/aide.db.new')
    write('/etc/aide/aide.conf', 'this is invalid aide configuration\n')
    text, changes = run('initialization-error', V, expected=1)
    assert not exists('/var/lib/aide/aide.db') and 'currently initialized' not in text

result = {'issue': ISSUE, 'baseline_reproduction': A.baseline, 'cases': CASES,
          'controller': subprocess.check_output(['ansible-playbook', '--version'], text=True).splitlines()[0],
          'os': read('/etc/os-release'), 'packages': container('dpkg-query', '-W', *PACKAGES).stdout,
          'image': info['Image'], 'mounts': info['Mounts'], 'scope': SCOPE}
(A.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
