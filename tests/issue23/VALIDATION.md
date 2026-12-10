# Issue #23 validation

Validated on December 10, 2026 against devel base
7ab2d4b0f79102235cb76986d52e12734d332fc4.

- Disposable Ubuntu 20.04 container, rootless Podman 4.9.3, no host mounts.
- Ubuntu image digest: sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214.
- Controller: ansible-core 2.16.3, Python 3.12.3; target Python 3.8.10 (python3 metapackage 3.8.2-0ubuntu2).
- Native packages: libpam-runtime 1.3.1-5ubuntu4.7; sssd 2.2.3-3ubuntu0.13.
- Collections: containers.podman 1.11.0, community.general 8.3.0,
  ansible.posix 1.5.4, community.crypto 2.17.1 from the installed controller.

All 8 native tests in test_issue23.py passed. The exact baseline role tasks,
not a substitute implementation, reset expired temporary and emergency
accounts to the current date plus three days while reporting no change.
The fixed controls set an explicit initial deadline, preserve earlier and
expired deadlines, shorten excessive deadlines, report failed chage commands,
and make repeat/disabled/check-mode runs without unauthorized account changes.
The tests verify actual shadow expiration-day fields, including exact desired
dates, without exposing password hashes.

The role cannot reconstruct the historical creation or activation time of an
existing account. The new absolute deadline map supplies that lifecycle
information when an existing acceptable deadline is absent. Preserving an
existing deadline is not evidence of when the account was created. No test
changed the host clock or any account outside the disposable container.

Pinned static checks passed: ansible-core 2.19.14 full site syntax check,
yamllint 1.37.1, and ansible-lint 25.6.1 against both affected task files.
See static-results.json and container-results.log.

Full-role convergence, login/session behavior at expiry, identity-provider
accounts and production acceptance were not tested.
