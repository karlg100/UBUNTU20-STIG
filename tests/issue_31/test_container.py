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


ISSUE = 31
TAG = 'UBTU-20-010014'
PACKAGES = ['sudo']

def run_cases():
    fixture = '/etc/sudoers.d/u20-regression'
    second = '/etc/sudoers.d/u20-regression-second'
    original = 'alice ALL=(ALL) NOPASSWD: ALL\n  # preserve NOPASSWD comment\n'
    write(fixture, original)
    values = {'ubtu_20_010014': True, 'ubtu20stig_sudoers_exclude_nopasswd_list': []}
    apply('empty-exemptions', values)
    after = target('cat', fixture)
    if args.expect_bug:
        assert after == original, after
        record('empty_list_leaves_NOPASSWD', reproduced=True)
        return
    assert after == original.replace('alice ALL=(ALL) NOPASSWD', 'alice ALL=(ALL) PASSWD'), after
    target('visudo', '-cf', '/etc/sudoers')
    assert apply('empty-repeat', values) == 0
    record('empty_list_corrected_and_repeat_unchanged', passed=True)

    names = ['ec2-user', 'ec2-user-extra', 'build.user', 'buildXuser']
    lines = ''.join('  ' + user + ' ALL=(ALL) NOPASSWD: ALL\n' for user in names)
    write(fixture, lines)
    values['ubtu20stig_sudoers_exclude_nopasswd_list'] = ['ec2-user', 'build.user']
    apply('literal-exemptions', values)
    after = target('cat', fixture)
    for user in names:
        token = 'NOPASSWD' if user in ['ec2-user', 'build.user'] else 'PASSWD'
        assert '  ' + user + ' ALL=(ALL) ' + token + ': ALL' in after, after
    assert apply('literal-repeat', values) == 0
    record('literal_names_and_username_boundaries', passed=True)

    write(fixture, original)
    values['ubtu_20_010014'] = False
    assert apply('disabled', values) == 0
    assert target('cat', fixture) == original
    record('disabled_control_unchanged', passed=True)

    write(second, 'bob ALL=(ALL) NOPASSWD: ALL\n')
    values.update(ubtu_20_010014=True, ubtu20stig_sudoers_exclude_nopasswd_list=[])
    apply('multiple-files', values)
    assert 'bob ALL=(ALL) PASSWD: ALL' in target('cat', second)
    assert 'alice ALL=(ALL) PASSWD: ALL' in target('cat', fixture)
    target('visudo', '-cf', '/etc/sudoers')
    assert apply('multiple-repeat', values) == 0
    record('multiple_files_valid_and_repeat_unchanged', passed=True)

    write(fixture, 'alice ALL=(ALL) NOPASSWD: /usr/bin/id, NOPASSWD: /usr/bin/true\n')
    apply('multiple-tags-one-line', values)
    after = target('cat', fixture)
    assert 'NOPASSWD' not in after and after.count('PASSWD:') == 2, after
    target('visudo', '-cf', '/etc/sudoers')
    assert apply('multiple-tags-repeat', values) == 0
    record('multiple_NOPASSWD_tags_corrected_in_one_run', passed=True)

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
