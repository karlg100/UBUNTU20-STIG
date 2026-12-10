#!/usr/bin/python
# Copyright (c) 2026 Ubuntu 20.04 STIG community contributors
# SPDX-License-Identifier: MIT
"""Apply explicit short-lived account deadlines without renewing accounts."""

DOCUMENTATION = r'''
---
module: ubtu20_account_expiry
short_description: Preserve or shorten a temporary account deadline
description:
  - Internal role module. Never extends an existing account expiration.
  - A missing or excessive deadline requires an explicit provisioning deadline.
options:
  name:
    type: str
    required: true
    description: Existing local account name.
  deadline:
    type: str
    required: false
    description: Explicit absolute expiration date in YYYY-MM-DD form.
author:
  - Ubuntu 20.04 STIG community contributors
'''
EXAMPLES = r'''
- ubtu20_account_expiry:
    name: temporary_account
    deadline: "2026-12-13"
'''
RETURN = r'''
expiration:
  description: Effective expiration as a UTC calendar date.
  returned: success
  type: str
'''

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re

from ansible.module_utils.basic import AnsibleModule

EPOCH = date(1970, 1, 1)


def main():
    module = AnsibleModule(
        argument_spec=dict(name=dict(type='str', required=True), deadline=dict(type='str')),
        supports_check_mode=True,
    )
    name = module.params['name']
    # Avoid option-like usernames and do not expose password hashes in results.
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_.-]*[$]?', name):
        module.fail_json(msg='Expected an existing local account name')
    try:
        entries = [line.split(':') for line in Path('/etc/shadow').read_text().splitlines()
                   if line.split(':', 1)[0] == name]
        if len(entries) != 1 or len(entries[0]) < 8:
            raise ValueError('Expected exactly one local shadow entry for %s' % name)
        value = entries[0][7]
        existing = EPOCH + timedelta(days=int(value)) if value and int(value) >= 0 else None
        today = datetime.now(timezone.utc).date()
        maximum = today + timedelta(days=3)
        requested = module.params['deadline']
        if requested:
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', requested):
                raise ValueError('deadline must use YYYY-MM-DD')
            desired = date.fromisoformat(requested)
            if desired > maximum:
                raise ValueError('deadline must not be more than 72 hours from today; use the original provisioning deadline')
            if existing is not None:
                desired = min(existing, desired)
        elif existing is not None and existing <= maximum:
            desired = existing
        else:
            raise ValueError('Account %s has no acceptable existing deadline; set its absolute provisioning deadline in ubtu20stig_account_expiration_dates' % name)
    except (OSError, ValueError, OverflowError) as error:
        module.fail_json(msg=str(error))
    changed = existing != desired
    if changed and not module.check_mode:
        rc, stdout, stderr = module.run_command(['chage', '-E', desired.isoformat(), name])
        if rc:
            module.fail_json(msg='Unable to set account expiration', rc=rc, stderr=stderr)
    module.exit_json(changed=changed, expiration=desired.isoformat())


if __name__ == '__main__':
    main()
