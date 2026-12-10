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


ISSUE = 20
COMMAND = '/usr/local/bin/issue20-command'
OWNER_COMMAND = '/usr/local/bin/issue20-owner-command'
APT = '/etc/apt/apt.conf.d/50unattended-upgrades'
TAGS = ['UBTU-20-010449', 'UBTU-20-010456']


class PermissionModesTests(ControlTests):
    def setUp(self):
        remote(r'''for p in ["/usr/local/bin/issue20-command", "/usr/local/bin/issue20-owner-command"]:
 Path(p).write_text("fixture only\n")
 os.chown(p,0,0)
 os.chmod(p,0o777 if p.endswith("/issue20-command") else 0o755)
os.chown("/usr/local/bin/issue20-owner-command",1,0)
p=Path("/etc/apt/apt.conf.d/50unattended-upgrades")
p.write_text('Unattended-Upgrade::Remove-Unused-Kernel-Packages "false";\nUnattended-Upgrade::Remove-Unused-Dependencies "false";\n')
os.chmod(str(p),0o644)
''')

    def check_modes(self, native):
        changed = self.apply(TAGS, native=native)
        self.assertGreater(changed, 0)
        actual = self.modes([COMMAND, OWNER_COMMAND, APT])
        print('native=%s modes=%s' % (native, actual))
        self.assertEqual(actual, {COMMAND: '0755', OWNER_COMMAND: '0755', APT: '0644'})
        self.assertEqual(self.apply(TAGS, native=native), 0, 'Repeat changed converged configuration')

    def test_native_modes_and_idempotence(self):
        self.check_modes(True)

    def test_non_native_modes_and_idempotence(self):
        self.check_modes(False)

    def test_disabled_controls_preserve_modes(self):
        before = self.modes([COMMAND, OWNER_COMMAND, APT])
        self.assertEqual(self.apply(TAGS, {'ubtu_20_010449': False, 'ubtu_20_010456': False,
                                         'ubtu_20_010457': False, 'ubtu_20_010458': False}), 0)
        self.assertEqual(self.modes(list(before)), before)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--container', required=True)
    parser.add_argument('--task-label', required=True)
    parser.add_argument('--role-root', type=Path)
    parser.add_argument('--logs', type=Path)
    OPTIONS, remainder = parser.parse_known_args()
    unittest.main(argv=[__file__, *remainder], verbosity=2)
