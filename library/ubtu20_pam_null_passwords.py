#!/usr/bin/python
# Copyright (c) 2026 Ubuntu 20.04 STIG community contributors
# SPDX-License-Identifier: MIT
"""Remove null-password options through their selected PAM profile owners."""

DOCUMENTATION = r'''
---
module: ubtu20_pam_null_passwords
short_description: Disable null passwords in selected pam-auth-update profiles
description:
  - Internal role module using stock pam-auth-update without forcing local edits.
  - Preserves profile selections and restores its files if regeneration fails.
author:
  - Ubuntu 20.04 STIG community contributors
'''
EXAMPLES = r'''
- ubtu20_pam_null_passwords:
'''
RETURN = r'''
selected_profiles:
  description: Preserved profile selections.
  returned: success
  type: list
  elements: str
'''

import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from ansible.module_utils.basic import AnsibleModule

KINDS = ('auth', 'account', 'password', 'session', 'session-noninteractive')
KEYS = ('libpam-runtime/profiles', 'libpam-runtime/override')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    require(path.is_file() and not path.is_symlink(), 'Expected a regular non-symlink PAM file: %s' % path)
    return path.read_text()


def run(args, data=None):
    return subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, env=dict(os.environ, DEBIAN_FRONTEND='noninteractive'))


def debconf(command):
    result = run(['debconf-communicate', 'libpam-runtime'], command + '\n')
    require(result.returncode == 0 and result.stdout.startswith('0 '), 'Cannot read or update PAM debconf state')
    return result.stdout[2:].strip()


def selected():
    return sorted(filter(None, (item.strip() for item in debconf('GET ' + KEYS[0]).split(','))))


def secure(content):
    lines = []
    for line in content.splitlines(keepends=True):
        code, marker, comment = line.partition('#')
        if re.search(r'(?<!\S)(?:\S*/)?pam_unix\.so(?=\s|$)', code):
            code = re.sub(r'(?<!\S)nullok(?:_secure)?(?=\s|$)', '', code)
        lines.append(code + marker + comment)
    return ''.join(lines)


def entries(content):
    return [' '.join(line.split('#', 1)[0].split()) for line in content.splitlines()
            if line.split('#', 1)[0].strip()]


def main():
    module = AnsibleModule(argument_spec={}, supports_check_mode=True)
    snapshot = None
    saved_debconf = None
    try:
        names = selected()
        require(names and all(re.fullmatch(r'[A-Za-z0-9_.-]+', name) for name in names), 'Invalid or missing PAM profile selections')
        profiles = {Path('/usr/share/pam-configs') / name: read(Path('/usr/share/pam-configs') / name) for name in names}
        common = {Path('/etc/pam.d/common-' + kind): read(Path('/etc/pam.d/common-' + kind)) for kind in KINDS}
        updates = {path: secure(value) for path, value in profiles.items() if secure(value) != value}
        output_changes = {path for path, value in common.items() if secure(value) != value}
        require(updates or not output_changes, 'Null-password options exist only in generated PAM files; reconcile local edits with their profile owners first')
        if not updates or module.check_mode:
            module.exit_json(changed=bool(updates), selected_profiles=names)
        require(debconf('GET ' + KEYS[1]) == 'false', 'Review local PAM modifications and clear the debconf override before running UBTU-20-010463')
        paths = set(updates) | {Path('/var/lib/pam/seen')}
        for kind in KINDS:
            paths.update(Path('/etc/pam.d/common-' + kind + suffix) for suffix in ('', '.pam-new', '.pam-old'))
            paths.update(Path('/var/lib/pam/' + kind + suffix) for suffix in ('', '.new'))
        snapshot = {}
        for path in paths:
            if path.exists() or path.is_symlink():
                read(path)
                snapshot[path] = (path.read_bytes(), path.stat())
            else:
                snapshot[path] = None
        saved_debconf = {key: (debconf('GET ' + key), debconf('FGET %s seen' % key)) for key in KEYS}
        for path, content in updates.items():
            info = path.stat()
            atomic_write(path, content.encode(), stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid)
        result = run(['/usr/sbin/pam-auth-update', '--package'])
        require(result.returncode == 0 and 'not updating' not in result.stderr,
                'pam-auth-update declined or failed regeneration; reconcile local PAM edits before retrying')
        require(selected() == names, 'pam-auth-update changed profile selections; resolve pending profile changes first')
        for path, original in common.items():
            actual = read(path)
            require(secure(actual) == actual, 'A generated PAM stack still permits null passwords')
            require(entries(actual) == entries(secure(original)), 'PAM regeneration changed unrelated entries; resolve profile drift first')
    except (OSError, ValueError) as error:
        if snapshot is not None:
            try:
                for path, saved in snapshot.items():
                    if saved is None:
                        if path.exists():
                            path.unlink()
                    else:
                        data, info = saved
                        atomic_write(path, data, stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid)
                        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
                if saved_debconf:
                    for key, (value, seen) in saved_debconf.items():
                        debconf('SET %s %s' % (key, value))
                        debconf('FSET %s seen %s' % (key, seen))
            except (OSError, ValueError) as rollback:
                module.fail_json(msg='PAM correction failed and rollback is incomplete; review PAM immediately: %s' % rollback, changed=True)
        module.fail_json(msg=str(error), changed=False)
    module.exit_json(changed=True, selected_profiles=names)


def atomic_write(path, data, mode, uid, gid):
    # Stock pam-auth-update ignores #...# files, including one in flight.
    fd, temporary = tempfile.mkstemp(dir=str(path.parent), prefix='#stig-pam-', suffix='#')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fchown(stream.fileno(), uid, gid)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


if __name__ == '__main__':
    main()
