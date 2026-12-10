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

ISSUE = 27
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

TAG = 'UBTU-20-010435'
PACKAGES = ['systemd', 'chrony']
SCOPE = 'Actual tagged control, native systemd and chronyd -x (no clock changes). Sources checked through chronyc; no upstream synchronization claim.'
V = {'ubtu_20_010435': True, 'ubtu20stig_dod_timesource': ['127.0.0.10'], 'ubtu20stig_iburst_maxpoll_value': 16}
# Rootless tests must never request host clock changes. -x is chronyd's monitor-only mode.
# Give the native service a PID file in its owned runtime directory.
write('/etc/default/chrony', 'DAEMON_OPTS="-x"\n')
write('/etc/systemd/system/chrony.service.d/container-test.conf', '[Unit]\nConditionCapability=\n[Service]\nPIDFile=/run/chrony/chronyd.pid\n')
write('/etc/chrony/chrony.conf', 'server 127.0.0.11 iburst maxpoll 16\ndriftfile /var/lib/chrony/chrony.drift\npidfile /run/chrony/chronyd.pid\n')
container('systemctl', 'daemon-reload')
container('systemctl', 'restart', 'chrony')
assert '127.0.0.10' not in container('chronyc', '-n', 'sources').stdout
before = container('systemctl', 'show', 'chrony', '-p', 'MainPID', '--value').stdout
_, changes = run('baseline' if A.baseline else 'add-time-source', V)
assert changes > 0 and 'server 127.0.0.10 iburst maxpoll 16' in read('/etc/chrony/chrony.conf')
after = container('systemctl', 'show', 'chrony', '-p', 'MainPID', '--value').stdout
if A.baseline:
    assert before == after and '127.0.0.10' not in container('chronyc', '-n', 'sources').stdout
else:
    assert before != after and '127.0.0.10' in container('chronyc', '-n', 'sources').stdout
    _, changes = run('repeat', V)
    assert changes == 0 and container('systemctl', 'show', 'chrony', '-p', 'MainPID', '--value').stdout == after
    _, changes = run('maxpoll-change', dict(V, ubtu20stig_iburst_maxpoll_value=15))
    assert changes > 0 and 'server 127.0.0.10 iburst maxpoll 15' in read('/etc/chrony/chrony.conf')
    after2 = container('systemctl', 'show', 'chrony', '-p', 'MainPID', '--value').stdout
    assert after2 != after
    text = read('/etc/chrony/chrony.conf')
    _, changes = run('disabled', dict(V, ubtu_20_010435=False))
    assert changes == 0 and read('/etc/chrony/chrony.conf') == text
    assert container('systemctl', 'show', 'chrony', '-p', 'MainPID', '--value').stdout == after2

result = {'issue': ISSUE, 'baseline_reproduction': A.baseline, 'cases': CASES,
          'controller': subprocess.check_output(['ansible-playbook', '--version'], text=True).splitlines()[0],
          'os': read('/etc/os-release'), 'packages': container('dpkg-query', '-W', *PACKAGES).stdout,
          'image': info['Image'], 'mounts': info['Mounts'], 'scope': SCOPE}
(A.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
