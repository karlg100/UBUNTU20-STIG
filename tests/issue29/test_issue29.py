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


def control(cat, tag, variables, changed=None, failure=None, baseline=False, check=False, diff=False, force_handlers=False):
    role = ARGS.baseline_role if baseline else ROOT
    assert role is not None
    variables = dict(variables, ansible_connection='containers.podman.podman', ansible_python_interpreter='/usr/bin/python3')
    with tempfile.TemporaryDirectory(prefix='u20-issue-test-') as directory:
        play = Path(directory) / 'play.json'
        play.write_text(json.dumps([dict(hosts='all', gather_facts=False, force_handlers=force_handlers, tasks=[
            {'name': 'Run the actual role control', 'ansible.builtin.import_role': {'name': str(role), 'tasks_from': cat}}
        ])]))
        command = ['ansible-playbook', '-i', ARGS.container + ',', str(play), '--tags', tag, '-e', json.dumps(variables)]
        if check:
            command.append('--check')
        if diff:
            command.append('--diff')
        result = run(*command, success=False)
    if failure:
        assert result.returncode != 0 and failure in result.stdout, result.stdout
    else:
        assert result.returncode == 0, result.stdout
        if changed is not None:
            assert re.search(r'changed=%s\s+unreachable=0\s+failed=0' % changed, result.stdout), result.stdout
    return result.stdout


CONFIG = '[sssd]\nconfig_file_version = 2\nservices = nss, pam\ndomains = local\n\n[pam]\n\n[domain/local]\nid_provider = files\ncache_credentials = true\n'


class SssdExpiryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        guard(29)

    def setUp(self):
        # Reset only this disposable container's PID namespace between cases.
        # A sleep PID 1 does not reap exited SysV daemon children.
        run('podman', 'restart', '--time', '1', ARGS.container)
        # All old container processes are gone; sleep PID 1 leaves /run intact.
        inside('rm', '-f', '/var/run/sssd.pid')
        inside('sh', '-c', 'rm -f /etc/sssd/conf.d/issue29*.conf /etc/sssd/conf.d/.issue29-hidden.conf; mkdir -p /etc/sssd/conf.d')
        write('/etc/sssd/sssd.conf', CONFIG)
        inside('chmod', '600', '/etc/sssd/sssd.conf')

    def apply(self, enabled=True, **kwargs):
        return control('fix-cat3', 'UBTU-20-010441', {'ubtu_20_010441': enabled}, **kwargs)

    def parsed(self, path='/etc/sssd/sssd.conf'):
        result = configparser.ConfigParser()
        result.read_string(read(path))
        return result

    def test_baseline_reproduces_wrong_section(self):
        if not ARGS.baseline_role:
            self.skipTest('Provide --baseline-role to reproduce unfixed source')
        self.apply(baseline=True, changed=1)
        parsed = self.parsed()
        self.assertFalse(parsed.has_option('pam', 'offline_credentials_expiration'))
        self.assertEqual(parsed['domain/local']['offline_credentials_expiration'], '1')

    def test_correct_section_native_validation_activation_and_repeat(self):
        self.apply()
        self.assertEqual(self.parsed()['pam']['offline_credentials_expiration'], '1')
        inside('sssctl', 'config-check')
        pid = read('/var/run/sssd.pid').strip()
        inside('kill', '-0', pid)
        self.assertNotIn('Z', inside('ps', '-o', 'stat=', '-p', pid).stdout)
        self.apply(changed=0)
        self.assertEqual(read('/var/run/sssd.pid').strip(), pid)

    def test_misplaced_option_and_supported_dropins(self):
        write('/etc/sssd/sssd.conf', CONFIG + 'offline_credentials_expiration = 0\n')
        write('/etc/sssd/conf.d/issue29-override.conf', '[pam]\noffline_credentials_expiration = 9\n')
        write('/etc/sssd/conf.d/issue29-unrelated.conf', '[pam]\npam_verbosity = 1\n')
        write('/etc/sssd/conf.d/.issue29-hidden.conf', '[pam]\noffline_credentials_expiration = 99\n')
        inside('chmod', '600', '/etc/sssd/conf.d/issue29-override.conf', '/etc/sssd/conf.d/issue29-unrelated.conf', '/etc/sssd/conf.d/.issue29-hidden.conf')
        unrelated = read('/etc/sssd/conf.d/issue29-unrelated.conf')
        self.apply()
        self.assertFalse(self.parsed().has_option('domain/local', 'offline_credentials_expiration'))
        self.assertEqual(self.parsed('/etc/sssd/conf.d/issue29-override.conf')['pam']['offline_credentials_expiration'], '1')
        self.assertEqual(read('/etc/sssd/conf.d/issue29-unrelated.conf'), unrelated)
        self.assertIn('99', read('/etc/sssd/conf.d/.issue29-hidden.conf'))
        self.apply(changed=0)

    def test_symlink_override_is_corrected_and_link_preserved(self):
        target = '/etc/sssd/issue29-symlink-target'
        link = '/etc/sssd/conf.d/issue29-link.conf'
        write(target, '[pam]\noffline_credentials_expiration = 9\n')
        inside('chmod', '600', target)
        inside('ln', '-s', target, link)
        self.apply()
        inside('test', '-L', link)
        self.assertEqual(self.parsed(target)['pam']['offline_credentials_expiration'], '1')
        self.apply(changed=0)

    def test_diff_does_not_disclose_sssd_credentials(self):
        secret = 'issue29-private-bind-password'
        write('/etc/sssd/sssd.conf', CONFIG + 'ldap_default_authtok_type = password\nldap_default_authtok = ' + secret + '\n')
        output = self.apply(diff=True)
        self.assertNotIn(secret, output)
        self.assertIn(secret, read('/etc/sssd/sssd.conf'))

    def test_absent_pam_section_is_created(self):
        write('/etc/sssd/sssd.conf', CONFIG.replace('[pam]\n\n', ''))
        self.apply()
        self.assertEqual(self.parsed()['pam']['offline_credentials_expiration'], '1')
        self.apply(changed=0)

    def test_control_tag_installs_validation_prerequisite(self):
        inside('env', 'DEBIAN_FRONTEND=noninteractive', 'apt-get', 'remove', '-y', '-qq', 'sssd-tools')
        variables = {'ubtu_20_010441': True, 'ubtu20stig_cat3_patch': True, 'ansible_facts': {'packages': {}}}
        control('prelim', 'UBTU-20-010441', variables, changed=1)
        inside('test', '-x', '/usr/sbin/sssctl')
        variables['ansible_facts']['packages'] = {'sssd-tools': [{'version': 'fixture-installed'}]}
        control('prelim', 'UBTU-20-010441', variables, changed=0)

    def test_missing_configuration_fails_without_creating_file(self):
        inside('rm', '/etc/sssd/sssd.conf')
        self.apply(failure='Configure SSSD for this system')
        inside('test', '!', '-e', '/etc/sssd/sssd.conf')

    def test_file_modes_and_disabled_control(self):
        inside('chmod', '644', '/etc/sssd/sssd.conf')
        before = read('/etc/sssd/sssd.conf')
        self.apply(enabled=False, changed=0)
        self.assertEqual(read('/etc/sssd/sssd.conf'), before)
        self.assertEqual(inside('stat', '-c', '%a', '/etc/sssd/sssd.conf').stdout.strip(), '644')
        self.apply()
        self.assertEqual(inside('stat', '-c', '%a:%U:%G', '/etc/sssd/sssd.conf').stdout.strip(), '600:root:root')

    def test_invalid_config_stops_before_restart(self):
        write('/etc/sssd/sssd.conf', CONFIG.replace('id_provider = files', 'id_provider = files\nnot_a_valid_sssd_option = true'))
        self.apply(failure='Issues identified by validators', force_handlers=True)
        inside('test', '!', '-e', '/var/run/sssd.pid')


if __name__ == '__main__':
    ARGS = PARSER.parse_args()
    unittest.main(argv=['test_issue29'], verbosity=2)
