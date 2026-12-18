#!/usr/bin/python
# Copyright (c) 2026 Ubuntu 20.04 STIG community contributors
# SPDX-License-Identifier: MIT
"""Reconcile the changed-character setting without weakening the default policy."""

DOCUMENTATION = r'''
---
module: ubtu20_pwquality_difok
short_description: Reconcile the native changed-character policy
description:
  - Internal role module for an existing pwquality.conf file.
  - The default value eight preserves a stronger effective file requirement.
  - Other configured values are explicit policy, including zero as an exception.
  - The installed libpwquality reads effective file policy, including snippets.
  - Requires libpwquality.so.1 from the pwquality package prerequisites.
  - PAM arguments remain operator policy and can override file settings.
options:
  value:
    type: raw
    required: true
    description: Native integer or decimal integer string, from -2147483647 through 2147483646.
  path:
    type: path
    default: /etc/security/pwquality.conf
    description: Existing main configuration file, with optional adjacent .d directory.
author:
  - Ubuntu 20.04 STIG community contributors
'''
EXAMPLES = r'''
- name: Reconcile the changed-character requirement
  ubtu20_pwquality_difok:
    value: 8
'''
RETURN = r'''
difok:
  description: Resulting explicit main-file value, before any PAM argument override.
  returned: success
  type: int
'''

import ctypes
import os
import re
import stat
import tempfile

from ansible.module_utils.basic import AnsibleModule

ASSIGNMENT = re.compile(br'^[ \t\r\v\f]*difok(?:[ \t\r\v\f=]|$)', re.IGNORECASE)


def integer(value):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError('difok must be an integer or a decimal integer string')
    text = str(value).strip()
    if not re.fullmatch(r'[+-]?[0-9]+', text):
        raise ValueError('difok must be a decimal integer')
    number = int(text)
    if not -2147483647 <= number <= 2147483646:
        raise ValueError('difok must be between -2147483647 and 2147483646')
    return number


def effective_value(path):
    # Use the installed parser so native defaults, snippet selection and ordering agree.
    library = ctypes.CDLL('libpwquality.so.1')
    library.pwquality_default_settings.restype = ctypes.c_void_p
    library.pwquality_read_config.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p]
    library.pwquality_get_int_value.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    library.pwquality_free_settings.argtypes = [ctypes.c_void_p]
    settings = library.pwquality_default_settings()
    if not settings:
        raise ValueError('Unable to allocate native pwquality settings')
    try:
        result = library.pwquality_read_config(settings, os.fsencode(path), None)
        if result:
            raise ValueError('Native pwquality configuration is invalid (error %s); no file was changed' % result)
        value = ctypes.c_int()
        # PWQ_SETTING_DIFF_OK is the public libpwquality API setting 1.
        result = library.pwquality_get_int_value(settings, 1, ctypes.byref(value))
        if result:
            raise ValueError('Unable to read native difok (error %s)' % result)
        return value.value
    finally:
        library.pwquality_free_settings(settings)


def config_lines(data):
    # Only LF ends a native configuration record; other whitespace stays in its record.
    pieces = data.split(b'\n')
    return [piece + b'\n' for piece in pieces[:-1]] + ([pieces[-1]] if pieces[-1] else [])


def assignments(data):
    return [index for index, line in enumerate(config_lines(data))
            if ASSIGNMENT.match(line.split(b'#', 1)[0])]


def reconcile(data, entries, desired):
    lines = config_lines(data)
    indexes = set(entries)
    replacement = ('difok = %s' % desired).encode('ascii')
    if not entries:
        return data + (b'\n' if data and not data.endswith(b'\n') else b'') + replacement + b'\n'
    last = entries[-1]
    original = lines[last]
    comment = original.rstrip(b'\r\n').partition(b'#')[2]
    if comment:
        replacement += b'  #' + comment
    ending = b'\r\n' if original.endswith(b'\r\n') else b'\n' if original.endswith(b'\n') else b''
    return b''.join(replacement + ending if index == last else line
                    for index, line in enumerate(lines) if index not in indexes or index == last)


def main():
    module = AnsibleModule(argument_spec=dict(value=dict(type='raw', required=True),
                                             path=dict(type='path', default='/etc/security/pwquality.conf')),
                           supports_check_mode=True)
    path = module.params['path']
    try:
        requested = integer(module.params['value'])
        if not stat.S_ISREG(os.stat(path).st_mode):
            raise ValueError('pwquality.conf must be an existing regular file')
        with open(path, 'rb') as stream:
            before = stream.read()
        if b'\x00' in before:
            raise ValueError('NUL bytes in the main configuration are not supported; no file was changed')
        existing = effective_value(path)
        entries = assignments(before)
        desired = max(8, existing) if requested == 8 else requested
        after = reconcile(before, entries, desired)
    except (OSError, ValueError) as error:
        module.fail_json(msg=str(error))
    changed = before != after
    if changed and not module.check_mode:
        target = os.path.realpath(path)
        temporary = None
        try:
            handle, temporary = tempfile.mkstemp(dir=module.tmpdir)
            with os.fdopen(handle, 'wb') as stream:
                stream.write(after)
                stream.flush()
                os.fsync(stream.fileno())
            module.atomic_move(temporary, target)
        except OSError as error:
            module.fail_json(msg='Unable to update difok: %s' % error)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
    result = dict(changed=changed, difok=desired)
    if module._diff:
        result['diff'] = dict(before=before.decode('utf-8', 'replace'), after=after.decode('utf-8', 'replace'))
    module.exit_json(**result)


if __name__ == '__main__':
    main()
