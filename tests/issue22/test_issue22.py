#!/usr/bin/env python3
"""Run only against a labelled, mount-free disposable Ubuntu 20.04 container."""
import argparse
import configparser
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
PARSER = argparse.ArgumentParser()
PARSER.add_argument('--container', required=True)
PARSER.add_argument('--task-label', required=True)
PARSER.add_argument('--baseline-role', type=Path)
ARGS = None


def run(*args, data=None, success=True):
    result = subprocess.run(args, input=data, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if success and result.returncode:
        raise AssertionError(result.stdout)
    return result


def inside(*args, data=None, success=True):
    return run('podman', 'exec', '-i', ARGS.container, *args, data=data, success=success)


def read(path):
    return inside('cat', path).stdout


def write(path, value):
    inside('python3', '-c', 'from pathlib import Path; import sys; Path(sys.argv[1]).write_text(sys.stdin.read())', path, data=value)


def guard(issue):
    info = json.loads(run('podman', 'inspect', ARGS.container).stdout)[0]
    assert info['Config']['Labels'].get('task') == ARGS.task_label
    assert info['Config']['Labels'].get('issue') == str(issue)
    assert not info['Mounts'], 'Refuse a container with host mounts'
    assert 'VERSION_ID="20.04"' in read('/etc/os-release')
    print(run('ansible-playbook', '--version').stdout.splitlines()[0])
    print(inside('dpkg-query', '-W', 'python3', 'libpam-runtime', 'sssd').stdout)


def control(cat, tag, variables, changed=None, failure=None, baseline=False, check=False):
    role = ARGS.baseline_role if baseline else ROOT
    assert role is not None
    variables = dict(variables, ansible_connection='containers.podman.podman', ansible_python_interpreter='/usr/bin/python3')
    with tempfile.TemporaryDirectory(prefix='u20-issue-test-') as directory:
        play = Path(directory) / 'play.json'
        play.write_text(json.dumps([dict(hosts='all', gather_facts=False, tasks=[
            {'name': 'Run the actual role control', 'ansible.builtin.import_role': {'name': str(role), 'tasks_from': cat}}
        ])]))
        command = ['ansible-playbook', '-i', ARGS.container + ',', str(play), '--tags', tag, '-e', json.dumps(variables)]
        if check:
            command.append('--check')
        result = run(*command, success=False)
    if failure:
        assert result.returncode != 0 and failure in result.stdout, result.stdout
    else:
        assert result.returncode == 0, result.stdout
        if changed is not None:
            assert re.search(r'changed=%s\s+unreachable=0\s+failed=0' % changed, result.stdout), result.stdout
    return result.stdout


class NullPasswordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard(22)
        if inside('test', '-e', '/tmp/issue22-pam-baseline.tar', success=False).returncode == 0:
            inside('tar', '-xf', '/tmp/issue22-pam-baseline.tar', '-C', '/')
        inside('tar', '-cf', '/tmp/issue22-pam-baseline.tar', '-C', '/', 'etc/pam.d', 'usr/share/pam-configs', 'var/lib/pam', 'var/cache/debconf', 'usr/sbin/pam-auth-update')
        cls.generator = hashlib.sha256(read('/usr/sbin/pam-auth-update').encode()).hexdigest()
        print('stock pam-auth-update SHA256:', cls.generator)

    def setUp(self):
        inside('rm', '-f', '/usr/share/pam-configs/faillockpre', '/usr/share/pam-configs/faillockmain', '/usr/share/pam-configs/faillockpost')
        inside('tar', '-xf', '/tmp/issue22-pam-baseline.tar', '-C', '/')
        self.assertEqual(hashlib.sha256(read('/usr/sbin/pam-auth-update').encode()).hexdigest(), self.generator)

    def apply(self, enabled=True, **kwargs):
        return control('fix-cat1', 'UBTU-20-010463', {'ubtu_20_010463': enabled}, **kwargs)

    def state(self):
        return inside('python3', '-c', "import hashlib,json; from pathlib import Path; print(json.dumps({str(p):hashlib.sha256(p.read_bytes()).hexdigest() for root in ['/etc/pam.d','/usr/share/pam-configs','/var/lib/pam'] for p in Path(root).iterdir() if p.is_file()},sort_keys=True))").stdout

    def selections(self):
        return inside('debconf-communicate', 'libpam-runtime', data='GET libpam-runtime/profiles\n').stdout

    def update(self):
        return inside('env', 'DEBIAN_FRONTEND=noninteractive', 'pam-auth-update', '--package').stdout

    def assert_secure(self):
        for name in ('common-auth', 'common-password'):
            self.assertNotRegex(read('/etc/pam.d/' + name), r'(?m)^[^#\n]*\bnullok(?:_secure)?\b')

    def test_baseline_reproduces_common_auth_gap(self):
        if not ARGS.baseline_role:
            self.skipTest('Provide --baseline-role to reproduce the unfixed source')
        self.apply(baseline=True, changed=0)
        self.assertRegex(read('/etc/pam.d/common-auth'), r'\bnullok\b')

    def test_faillock_and_null_password_controls_converge_in_both_orders(self):
        for null_first in (True, False):
            with self.subTest(null_first=null_first):
                self.setUp()
                if null_first:
                    self.apply(changed=1)
                control('fix-cat3', 'UBTU-20-010072', {'ubtu_20_010072': True}, changed=1)
                self.apply(changed=0 if null_first else 1)
                control('fix-cat3', 'UBTU-20-010072', {'ubtu_20_010072': True}, changed=0)
                self.update()
                self.assert_secure()
                self.apply(changed=0)
                control('fix-cat3', 'UBTU-20-010072', {'ubtu_20_010072': True}, changed=0)

    def test_native_convergence_regeneration_and_repeat(self):
        selection = self.selections()
        self.apply(changed=1)
        self.assert_secure()
        self.assertEqual(self.selections(), selection)
        stable = self.state()
        self.apply(changed=0)
        self.update()
        self.assertEqual(self.state(), stable)
        self.apply(changed=0)

    def test_disabled_and_check_mode_preserve_files(self):
        initial = self.state()
        self.apply(enabled=False, changed=0)
        self.assertEqual(self.state(), initial)
        self.apply(check=True, changed=1)
        self.assertEqual(self.state(), initial)

    def test_password_stack_and_complete_option_tokens(self):
        profile = read('/usr/share/pam-configs/unix')
        profile = profile.replace('pam_unix.so nullok', 'pam_unix.so nullok_secure nullok')
        profile = profile.replace('pam_unix.so obscure', 'pam_unix.so nullok obscure')
        write('/usr/share/pam-configs/unix', profile)
        self.update()
        self.apply(changed=1)
        self.assert_secure()
        self.assertNotIn('_secure', read('/usr/share/pam-configs/unix'))
        self.update()
        self.assert_secure()
        self.apply(changed=0)

    def test_local_edits_are_preserved_on_declined_generation(self):
        write('/etc/pam.d/common-auth', read('/etc/pam.d/common-auth').replace('# here are the per-package modules (the "Primary" block)', '# here are the per-package modules (the "Primary" block)\nauth required pam_issue22_fixture.so'))
        initial = self.state()
        self.apply(failure='reconcile local PAM edits')
        self.assertEqual(self.state(), initial)

    def test_generator_failure_rolls_back(self):
        write('/usr/sbin/pam-auth-update', '#!/bin/sh\nexit 42\n')
        initial = self.state()
        self.apply(failure='declined or failed regeneration')
        self.assertEqual(self.state(), initial)

    def test_native_merge_preserves_custom_module_options(self):
        write('/etc/pam.d/common-auth', read('/etc/pam.d/common-auth').replace('pam_unix.so nullok', 'pam_unix.so nullok debug'))
        self.apply(changed=1)
        self.assertIn('debug', read('/etc/pam.d/common-auth'))
        self.assert_secure()
        self.apply(changed=0)

    def test_local_entries_outside_managed_block_are_preserved(self):
        write('/etc/pam.d/common-auth', read('/etc/pam.d/common-auth') + 'auth optional pam_permit.so\n')
        self.apply(changed=1)
        self.assertTrue(read('/etc/pam.d/common-auth').endswith('auth optional pam_permit.so\n'))
        self.apply(changed=0)

    def test_compliant_local_stack_with_override_is_a_noop(self):
        self.apply(changed=1)
        write('/etc/pam.d/common-auth', read('/etc/pam.d/common-auth') + 'auth optional pam_permit.so\n')
        inside('debconf-communicate', 'libpam-runtime', data='SET libpam-runtime/override true\n')
        initial = self.state()
        self.apply(changed=0)
        self.assertEqual(self.state(), initial)

    def test_generated_only_drift_does_not_overwrite_local_policy(self):
        self.apply(changed=1)
        write('/etc/pam.d/common-auth', read('/etc/pam.d/common-auth').replace('pam_unix.so', 'pam_unix.so nullok', 1))
        initial = self.state()
        self.apply(failure='reconcile local edits with their profile owners')
        self.assertEqual(self.state(), initial)


if __name__ == '__main__':
    ARGS = PARSER.parse_args()
    unittest.main(argv=['test_issue22'], verbosity=2)
