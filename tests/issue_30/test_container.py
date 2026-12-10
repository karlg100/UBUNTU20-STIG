#!/usr/bin/env python3
"""Run the actual tagged role against a labelled, disposable Focal Podman container."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile


def command(args, data=None, check=True):
    result = subprocess.run(args, input='' if data is None else data, text=True, capture_output=True)
    if check and result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    return result


ISSUE = 30
TAG = 'UBTU-20-010434'
PACKAGES = ['ufw', 'systemd', 'iptables']

def run_cases():
    target('ufw', '--force', 'reset')
    target('systemctl', 'enable', '--now', 'ufw')
    assert 'inactive' in target('ufw', 'status')
    values = {'ubtu_20_010434': True, 'ubtu_20_010454': False,
              'ubtu20stig_ufw_management_rules': [{'port': '2222', 'proto': 'tcp', 'from_ip': '192.0.2.0/24'}]}
    if args.expect_bug:
        apply('baseline', values)
        assert target('systemctl', 'is-active', 'ufw').strip() == 'active'
        assert 'inactive' in target('ufw', 'status')
        record('systemd_active_but_UFW_inactive', reproduced=True)
        return

    values.update(ubtu_20_010434=False)
    assert apply('disabled', values) == 0
    assert 'inactive' in target('ufw', 'status')
    record('both_disabled_do_not_activate', passed=True)

    target('ufw', 'allow', '5353/udp')
    values.update(ubtu_20_010434=True)
    apply('activate-434', values)
    status = target('ufw', 'status')
    assert 'Status: active' in status and '2222/tcp' in status and '5353/udp' in status, status
    assert any('2222/tcp' in line and 'LIMIT' in line for line in status.splitlines()), status
    rules = target('iptables-save')
    assert '--dport 2222' in rules and '192.0.2.0/24' in rules and '--dport 5353' in rules, rules
    assert target('systemctl', 'is-enabled', 'ufw').strip() == 'enabled'
    assert apply('activate-434-repeat', values) == 0
    record('434_native_UFW_active_existing_rule_preserved_repeat_unchanged', passed=True, status=status)

    target('ufw', '--force', 'reset')
    values = {'ubtu_20_010434': False, 'ubtu_20_010454': True, 'ansible_port': 2223}
    apply('activate-454-default-port', values, tag='UBTU-20-010454')
    status = target('ufw', 'status')
    assert 'Status: active' in status and '2223/tcp' in status, status
    assert any('2223/tcp' in line and 'LIMIT' in line for line in status.splitlines()), status
    assert apply('activate-454-repeat', values, tag='UBTU-20-010454') == 0
    record('454_tag_and_default_management_port', passed=True, status=status)

    target('ufw', '--force', 'reset')
    target('ufw', 'allow', '443/tcp')
    values.update(ubtu20stig_ufw_management_rules=[])
    apply('empty-management-list', values, tag='UBTU-20-010454')
    status = target('ufw', 'status')
    assert 'Status: active' in status and '443/tcp' in status and '2223/tcp' not in status, status
    assert apply('empty-management-repeat', values, tag='UBTU-20-010454') == 0
    record('empty_management_preserves_existing_access', passed=True, status=status)

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--container', required=True)
parser.add_argument('--role', type=Path, default=Path(__file__).resolve().parents[2])
parser.add_argument('--expect-bug', action='store_true')
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
info = json.loads(command(['podman', 'inspect', args.container]).stdout)[0]
assert info['Config']['Labels'].get('codex.task') == '01a26057'
assert info['Config']['Labels'].get('codex.issue') == str(ISSUE)
assert not any(m.get('Type') == 'bind' for m in info.get('Mounts', [])), 'No host bind mounts allowed'
assert info['HostConfig']['NetworkMode'] != 'host'


def target(*argv, data=None):
    return command(['podman', 'exec', '-i', args.container, *argv], data).stdout


def write(path, content):
    encoded = base64.b64encode(content.encode()).decode()
    return target('python3', '-c',
                  'import base64,pathlib; p=pathlib.Path(' + repr(path) + '); '
                  'p.write_bytes(base64.b64decode(' + repr(encoded) + ')); p.chmod(0o440)')


assert 'VERSION_ID="20.04"' in target('cat', '/etc/os-release')
results = {'issue': ISSUE, 'baseline_expected': args.expect_bug, 'cases': [],
           'controller': command(['ansible-playbook', '--version']).stdout.splitlines()[0],
           'ubuntu': target('cat', '/etc/os-release'),
           'packages': target('dpkg-query', '-W', *PACKAGES)}
args.output.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='ubuntu20-issue-' + str(ISSUE) + '-') as temporary:
    temporary = Path(temporary)
    play = temporary / 'play.json'
    play.write_text(json.dumps([{'name': 'Exercise actual role control', 'hosts': 'all',
                                'gather_facts': False, 'tasks': [
                                    {'name': 'Import owning tasks', 'ansible.builtin.import_role':
                                     {'name': str(args.role.resolve()), 'tasks_from': 'fix-cat2'}}]}]))
    inventory = temporary / 'inventory.json'
    inventory.write_text(json.dumps({'all': {'hosts': {args.container: {
        'ansible_connection': 'containers.podman.podman', 'ansible_python_interpreter': '/usr/bin/python3'}}}}))

    def apply(name, values, tag=TAG):
        env = dict(os.environ, ANSIBLE_LOCAL_TEMP=str(temporary / 'ansible-tmp'),
                   ANSIBLE_NOCOLOR='1', ANSIBLE_RETRY_FILES_ENABLED='false')
        run = subprocess.run(['ansible-playbook', '-i', str(inventory), str(play), '--tags', tag,
                              '-e', json.dumps(values)], capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)
        log = run.stdout + run.stderr
        (args.output.parent / (name + '.log')).write_text(log)
        assert run.returncode == 0, log
        matches = re.findall(r'changed=(\d+)', log)
        assert matches, log
        return int(matches[-1])

    def record(name, **values):
        results['cases'].append(dict(name=name, **values))

    run_cases()
args.output.write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps({'issue': ISSUE, 'passed': len(results['cases']), 'baseline_expected': args.expect_bug}))
