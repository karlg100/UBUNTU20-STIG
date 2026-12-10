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

ISSUE = 24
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

TAG = 'UBTU-20-010002'
PACKAGES = ['systemd', 'dconf-cli']
SCOPE = 'Native dconf and systemd; a deliberately minimal gdm3 unit checks activation wiring/order. No GDM display/session test.'
V = {'ubtu20stig_desktop_required': True, 'ubtu_20_010002': True, 'ubtu_20_010003': False,
     'ubtu20stig_warning_banner': "'Fixture banner'"}
# The test GDM unit refuses to activate before native dconf has compiled its database.
write('/etc/systemd/system/gdm3.service', '[Unit]\nDescription=Disposable GDM activation fixture\n[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/sh -c "test -f /etc/dconf/db/fixture && echo activated >> /tmp/gdm-activation"\n')
container('systemctl', 'daemon-reload')
rm('/etc/dconf/db/fixture.d/00-banner')
py('Path("/etc/dconf/db/fixture.d").mkdir(parents=True,exist_ok=True); Path("/etc/dconf/db/fixture.d/00-banner").symlink_to("/etc/gdm3/greeter.dconf-defaults")')
write('/etc/dconf/profile/fixture', 'system-db:fixture\n')
rm('/etc/dconf/db/fixture', '/tmp/gdm-activation', '/etc/gdm3/greeter.dconf-defaults')
container('systemctl', 'stop', 'gdm3', check=False)
text, changes = run('baseline' if A.baseline else 'changed-banner', V)
assert 'banner-message-enable=true' in read('/etc/gdm3/greeter.dconf-defaults')
if A.baseline:
    assert changes == 0 and not exists('/tmp/gdm-activation')
else:
    assert changes > 0 and read('/tmp/gdm-activation').splitlines() == ['activated']
    assert container('env', 'DCONF_PROFILE=/etc/dconf/profile/fixture', 'dconf', 'read', '/org/gnome/login-screen/banner-message-text').stdout.strip() == "'Fixture banner'"
    text, changes = run('repeat', V)
    assert changes == 0 and read('/tmp/gdm-activation').splitlines() == ['activated']
    for name, extra in [('disabled', {'ubtu_20_010002': False}), ('non-desktop', {'ubtu20stig_desktop_required': False})]:
        rm('/etc/gdm3/greeter.dconf-defaults')
        _, changes = run(name, dict(V, **extra))
        assert changes == 0 and not exists('/etc/gdm3/greeter.dconf-defaults')
    py('Path("/etc/gdm3/greeter.dconf-defaults").mkdir()')
    run('write-error', V, expected=1)

result = {'issue': ISSUE, 'baseline_reproduction': A.baseline, 'cases': CASES,
          'controller': subprocess.check_output(['ansible-playbook', '--version'], text=True).splitlines()[0],
          'os': read('/etc/os-release'), 'packages': container('dpkg-query', '-W', *PACKAGES).stdout,
          'image': info['Image'], 'mounts': info['Mounts'], 'scope': SCOPE}
(A.output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result, indent=2))
