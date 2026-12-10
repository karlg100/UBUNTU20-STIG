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


class AccountExpiryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard(23)
        cls.today = datetime.now(timezone.utc).date()
        for name in ('issue23temp', 'issue23emergency'):
            if inside('id', name, success=False).returncode:
                inside('useradd', '-M', '-s', '/usr/sbin/nologin', name)

    def setUp(self):
        for name in ('issue23temp', 'issue23emergency'):
            inside('chage', '-E', '-1', name)

    def expiry(self, name):
        return inside('python3', '-c', "from pathlib import Path; import sys; print(next(line.split(':')[7] for line in Path('/etc/shadow').read_text().splitlines() if line.split(':')[0] == sys.argv[1]))", name).stdout.strip()

    def set_date(self, name, day):
        inside('chage', '-E', day.isoformat(), name)

    def apply(self, emergency=False, accounts=None, dates=None, enabled=True, **kwargs):
        name = 'issue23emergency' if emergency else 'issue23temp'
        tag = 'UBTU-20-010410' if emergency else 'UBTU-20-010000'
        variable = 'ubtu20_emergency_account' if emergency else 'ubtu20_temp_account'
        variables = {variable: [name] if accounts is None else accounts,
                     'ubtu20stig_account_expiration_dates': dates or {},
                     'ubtu_20_' + ('010410' if emergency else '010000'): enabled,
                     'ubtu20stig_passwd': [{'id': name, 'uid': 1000}]}
        return control('fix-cat3' if emergency else 'fix-cat2', tag, variables, **kwargs)

    def test_baseline_extends_existing_and_expired_deadlines(self):
        if not ARGS.baseline_role:
            self.skipTest('Provide --baseline-role to reproduce unfixed source')
        for emergency in (False, True):
            name = 'issue23emergency' if emergency else 'issue23temp'
            self.set_date(name, self.today - timedelta(days=1))
            before = self.expiry(name)
            self.apply(emergency=emergency, baseline=True, changed=0)
            self.assertGreater(int(self.expiry(name)), int(before))
            self.assertEqual(int(self.expiry(name)), (self.today + timedelta(days=3) - datetime(1970, 1, 1).date()).days)

    def test_explicit_first_deadline_and_repeat_both_controls(self):
        for emergency in (False, True):
            name = 'issue23emergency' if emergency else 'issue23temp'
            dates = {name: (self.today + timedelta(days=2)).isoformat()}
            self.apply(emergency=emergency, dates=dates, changed=1)
            self.assertEqual(int(self.expiry(name)), (self.today + timedelta(days=2) - datetime(1970, 1, 1).date()).days)
            self.apply(emergency=emergency, dates=dates, changed=0)
            self.apply(emergency=emergency, changed=0)

    def test_earlier_and_expired_deadlines_are_never_extended(self):
        for delta in (-3, 0, 1):
            self.set_date('issue23temp', self.today + timedelta(days=delta))
            before = self.expiry('issue23temp')
            self.apply(dates={'issue23temp': (self.today + timedelta(days=3)).isoformat()}, changed=0)
            self.assertEqual(self.expiry('issue23temp'), before)

    def test_missing_and_excessive_deadline_fail_actionably(self):
        self.apply(failure='absolute provisioning deadline')
        self.assertEqual(self.expiry('issue23temp'), '')
        self.set_date('issue23temp', self.today + timedelta(days=30))
        before = self.expiry('issue23temp')
        self.apply(failure='absolute provisioning deadline')
        self.assertEqual(self.expiry('issue23temp'), before)
        self.apply(dates={'issue23temp': (self.today + timedelta(days=20)).isoformat()}, failure='72 hours')

    def test_explicit_deadline_shortens_existing_deadline(self):
        self.set_date('issue23temp', self.today + timedelta(days=30))
        self.apply(dates={'issue23temp': (self.today + timedelta(days=1)).isoformat()}, changed=1)
        self.assertEqual(int(self.expiry('issue23temp')), (self.today + timedelta(days=1) - datetime(1970, 1, 1).date()).days)
        self.apply(changed=0)

    def test_invalid_account_and_date_fail(self):
        self.apply(accounts=['missing-issue23'], failure='local shadow entry')
        self.apply(dates={'issue23temp': 'tomorrow'}, failure='YYYY-MM-DD')

    def test_disabled_and_check_mode_do_not_change_accounts(self):
        self.apply(enabled=False, changed=0)
        self.assertEqual(self.expiry('issue23temp'), '')
        self.apply(dates={'issue23temp': self.today.isoformat()}, check=True, changed=1)
        self.assertEqual(self.expiry('issue23temp'), '')

    def test_chage_failure_is_reported(self):
        inside('mv', '/usr/bin/chage', '/usr/bin/chage.issue23-original')
        try:
            write('/usr/bin/chage', '#!/bin/sh\necho fixture-chage-failed >&2\nexit 42\n')
            inside('chmod', '755', '/usr/bin/chage')
            self.apply(dates={'issue23temp': self.today.isoformat()}, failure='fixture-chage-failed')
            self.assertEqual(self.expiry('issue23temp'), '')
        finally:
            inside('mv', '/usr/bin/chage.issue23-original', '/usr/bin/chage')


if __name__ == '__main__':
    ARGS = PARSER.parse_args()
    unittest.main(argv=['test_issue23'], verbosity=2)
