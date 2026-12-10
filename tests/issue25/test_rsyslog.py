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

ISSUE = 25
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

TAG = 'UBTU-20-010403'
PACKAGES = ['systemd', 'rsyslog']
SCOPE = 'Actual tagged role, native GNU grep, rsyslog syntax validation, systemd restart and local auth-facility delivery.'
V = {'ubtu_20_010403': True}

def setup(files):
    rm('/etc/rsyslog.d')
    py('Path("/etc/rsyslog.d").mkdir()')
    write('/etc/rsyslog.conf', 'module(load="imuxsock")\n*.* /var/log/fixture-all.log\n$IncludeConfig /etc/rsyslog.d/*.conf\n')
    for name, content in files.items():
        write('/etc/rsyslog.d/' + name, content)
    container('systemctl', 'restart', 'rsyslog')

seed = 'auth,authpriv.* /var/log/auth.log\ndaemon.* /var/log/messages\n'
if A.baseline:
    setup({'50-default.conf': seed})
    run('baseline-two-lines-one-file', V)
    assert read('/etc/rsyslog.d/50-default.conf') == seed
    assert '\\n' in py('print(repr([str(p) for p in Path("/etc/rsyslog.d").rglob("*") if "\\n" in str(p)]))')
else:
    scenarios = [('no-match', {'10-unrelated.conf': '# preserved\n'}),
                 ('one-match', {'50-default.conf': 'daemon.* /var/log/messages\n'}),
                 ('two-lines-one-file', {'50-default.conf': seed}),
                 ('two-files', {'10-auth.conf': 'auth,authpriv.* /var/log/auth.log\n', '20-daemon.conf': 'daemon.* /var/log/messages\n'})]
    for name, files in scenarios:
        setup(files)
        _, changes = run(name, V)
        assert changes > 0
        targets = ['50-default.conf'] if name in ['no-match', 'one-match', 'two-lines-one-file'] else list(files)
        for target in targets:
            content = read('/etc/rsyslog.d/' + target)
            assert 'auth.*,authpriv.*               /var/log/secure' in content and 'daemon.*                        /var/log/messages' in content
        assert py('print(any("\\n" in str(p) for p in Path("/etc/rsyslog.d").rglob("*")))').strip() == 'False'
        container('rsyslogd', '-N1')
        assert container('systemctl', 'is-active', 'rsyslog').stdout.strip() == 'active'
        before = container('systemctl', 'show', 'rsyslog', '-p', 'MainPID', '--value').stdout
        _, changes = run(name + '-repeat', V)
        assert changes == 0
        assert container('systemctl', 'show', 'rsyslog', '-p', 'MainPID', '--value').stdout == before
    token = 'ubuntu20-issue25-native-auth-delivery'
    container('logger', '-p', 'auth.notice', token)
    for _ in range(50):
        if exists('/var/log/secure') and token in read('/var/log/secure'): break
        time.sleep(.1)
    assert token in read('/var/log/secure')
    setup({'50-default.conf': seed})
    _, changes = run('disabled', {'ubtu_20_010403': False})
    assert changes == 0 and read('/etc/rsyslog.d/50-default.conf') == seed

result = {'issue': ISSUE, 'baseline_reproduction': A.baseline, 'cases': CASES,
          'controller': subprocess.check_output(['ansible-playbook', '--version'], text=True).splitlines()[0],
          'os': read('/etc/os-release'), 'packages': container('dpkg-query', '-W', *PACKAGES).stdout,
          'image': info['Image'], 'mounts': info['Mounts'], 'scope': SCOPE}
(A.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
