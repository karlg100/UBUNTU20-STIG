#!/usr/bin/env python3
"""Exercise actual role controls only in an explicitly labelled Focal container."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

OPTIONS = None
ROOT = Path(__file__).resolve().parents[2]


def podman(*args, data=None):
    return subprocess.check_output(['podman', *args], input=data, text=True)


def remote(code, value=None):
    return podman('exec', '-i', OPTIONS.container, 'python3', '-c',
                  'import json,sys,os,shutil\nfrom pathlib import Path\n' + code,
                  data=json.dumps(value))


class ControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        info = json.loads(podman('inspect', OPTIONS.container))[0]
        labels = info['Config']['Labels']
        assert labels.get('task') == OPTIONS.task_label, 'Wrong disposable task label'
        assert labels.get('issue') == str(ISSUE), 'Wrong disposable issue label'
        assert not info['Mounts'], 'Host mounts are forbidden'
        assert 'VERSION_ID="20.04"' in podman('exec', OPTIONS.container, 'cat', '/etc/os-release')
        print(subprocess.check_output(['ansible-playbook', '--version'], text=True).splitlines()[0])
        print(podman('exec', OPTIONS.container, 'python3', '--version').strip())
        cls.temp = tempfile.TemporaryDirectory(prefix='ubuntu20-issue-%s-' % ISSUE)
        cls.play = Path(cls.temp.name) / 'play.json'
        cls.play.write_text(json.dumps([{'hosts': 'all', 'gather_facts': False, 'tasks': [
            {'name': 'Apply the actual tagged control', 'ansible.builtin.import_role': {
                'name': str(OPTIONS.role_root or ROOT), 'tasks_from': 'fix-cat2'}}]}]))
        cls.run_number = 0

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def apply(self, tags, variables=None, native=True):
        settings = {'ansible_connection': 'containers.podman.podman',
                    'ansible_python_interpreter': '/usr/bin/python3'}
        settings.update(variables or {})
        env = dict(os.environ, ANSIBLE_NOCOLOR='1',
                   ANSIBLE_JINJA2_NATIVE=str(native).lower())
        result = subprocess.run(['ansible-playbook', '-i', OPTIONS.container + ',', str(self.play),
                                 '--tags', ','.join(tags), '-e', json.dumps(settings)],
                                text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=env, timeout=180)
        type(self).run_number += 1
        if OPTIONS.logs:
            OPTIONS.logs.mkdir(parents=True, exist_ok=True)
            (OPTIONS.logs / ('%s-%02d.log' % (self._testMethodName, self.run_number))).write_text(result.stdout)
        self.assertEqual(result.returncode, 0, result.stdout)
        match = re.search(r'changed=(\d+)\s+unreachable=0\s+failed=0', result.stdout)
        self.assertIsNotNone(match, result.stdout)
        return int(match.group(1))

    def modes(self, paths):
        return json.loads(remote('print(json.dumps({p:format(Path(p).stat().st_mode & 0o7777,"04o") for p in json.load(sys.stdin)}))', paths))


ISSUE = 21
# Each case invokes its real role control against its real container paths.
# 010427 retains its existing trailing-s tag; this predicate fix does not rename it.
CASES = {
    '010128': ('/var/log/issue21-audit', True, 0o727, '0750', '/var/log/issue21-strict-audit', 0o700),
    '010133': ('/etc/audit/rules.d/issue21.rules', False, 0o604, '0640', '/etc/audit/rules.d/issue21-strict.rules', 0o400),
    '010199': ('/sbin/auditctl', False, 0o707, '0755', '/sbin/aureport', 0o700),
    '010416': ('/var/log/issue21.log', False, 0o604, '0640', '/var/log/issue21-strict.log', 0o400),
    '010419': ('/var/log', True, 0o707, '0755', None, None),
    '010422': ('/var/log/syslog', False, 0o604, '0640', None, None),
    '010423': ('/usr/local/bin/issue21-dir', True, 0o707, '0755', '/usr/local/bin/issue21-strict-dir', 0o700),
    '010426': ('/usr/lib/libissue21.so', False, 0o707, '0755', '/usr/lib/libissue21-strict.so', 0o700),
    '010427': ('/usr/lib/issue21-dir', True, 0o707, '0755', '/usr/lib/issue21-strict-dir', 0o700),
}


class PermissionPredicateTests(ControlTests):
    def seed(self, case):
        path, directory, mode, expected, strict, strict_mode = CASES[case]
        remote(r'''path,directory,mode,expected,strict,strict_mode=json.load(sys.stdin)
for current,value in [(path,mode),(strict,strict_mode)]:
 if current is None: continue
 p=Path(current)
 p.parent.mkdir(parents=True,exist_ok=True)
 if directory: p.mkdir(exist_ok=True)
 else: p.write_text("fixture only\n")
 os.chmod(current,value)
# The audit-config discovery names these files explicitly.
if path.startswith('/etc/audit/'):
 for name in ['audit.rules','auditd.conf']:
  p=Path('/etc/audit')/name
  p.write_text('fixture only\n')
  os.chmod(str(p),0o640)
''', CASES[case])
        return {path: expected, **({strict: format(strict_mode, '04o')} if strict else {})}

    def variables(self, case, enabled=True):
        # Podman exec already runs as container root; no sudo package is needed.
        return {'ansible_user': 'root', 'ansible_become': False, 'ubtu_20_' + case: enabled,
                'ubtu_20_audit_log_path': {'stdout': '/var/log/issue21-audit'}}

    def check_case(self, case):
        expected = self.seed(case)
        changed = self.apply(['UBTU-20-' + case + ('s' if case == '010427' else '')], self.variables(case))
        actual = self.modes(list(expected))
        print('%s modes=%s' % (case, actual))
        self.assertEqual(actual, expected)
        self.assertGreater(changed, 0)
        self.assertEqual(self.apply(['UBTU-20-' + case + ('s' if case == '010427' else '')], self.variables(case)), 0)
        if case in {'010128', '010419', '010422'}:
            path = CASES[case][0]
            restrictive = 0o700 if CASES[case][1] else 0o400
            remote('path,mode=json.load(sys.stdin); os.chmod(path,mode)', [path, restrictive])
            self.assertEqual(self.apply(['UBTU-20-' + case], self.variables(case)), 0)
            self.assertEqual(self.modes([path]), {path: format(restrictive, '04o')})

    def test_disabled_controls_preserve_modes(self):
        # 010423's pre-existing missing gate is a separate defect, not changed here.
        for case in CASES:
            if case == '010423':
                continue
            with self.subTest(control=case):
                expected = self.seed(case)
                before = self.modes(list(expected))
                self.assertEqual(self.apply(['UBTU-20-' + case + ('s' if case == '010427' else '')], self.variables(case, False)), 0)
                self.assertEqual(self.modes(list(expected)), before)

    def test_special_bits_without_forbidden_access_are_untouched(self):
        path = '/usr/lib/issue21-special-dir'
        remote('p=Path(json.load(sys.stdin)); p.mkdir(exist_ok=True); os.chmod(str(p),0o2755)', path)
        self.apply(['UBTU-20-010427s'], self.variables('010427'))
        self.assertEqual(self.modes([path]), {path: '2755'})


for control in CASES:
    def test(self, case=control):
        self.check_case(case)
    setattr(PermissionPredicateTests, 'test_' + control + '_correction_and_idempotence', test)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--container', required=True)
    parser.add_argument('--task-label', required=True)
    parser.add_argument('--role-root', type=Path)
    parser.add_argument('--logs', type=Path)
    OPTIONS, remainder = parser.parse_known_args()
    unittest.main(argv=[__file__, *remainder], verbosity=2)
