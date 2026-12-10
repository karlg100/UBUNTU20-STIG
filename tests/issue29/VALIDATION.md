# Issue #29 validation

Validated on December 10, 2026 against devel base
7ab2d4b0f79102235cb76986d52e12734d332fc4.

- Disposable Ubuntu 20.04 container, rootless Podman 4.9.3, no host mounts.
- Ubuntu image digest: sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214.
- Controller: ansible-core 2.16.3, Python 3.12.3; target Python 3.8.10
  (python3 metapackage 3.8.2-0ubuntu2).
- Native SSSD and sssd-tools: 2.2.3-3ubuntu0.13.
- Collections: containers.podman 1.11.0, community.general 8.3.0,
  ansible.posix 1.5.4, community.crypto 2.17.1.

All 10 native tests in test_issue29.py passed. The exact baseline control put
the option under the final domain section. The fixed control sets the PAM
option, removes misplaced copies, normalizes supported overrides (including
symlinks), preserves unrelated and ignored snippets, and enforces root:root
0600 metadata. Tests cover an absent PAM section, absent configuration,
disabled control, and installation of sssd-tools through the control tag.

Native sssctl validation and actual SSSD activation were exercised with a
local files-provider fixture. The suite verifies a live, non-zombie daemon
and unchanged PID on a zero-change repeat. Invalid configuration prevents
restart even with force_handlers enabled. SSSD uses its native SysV init
script in this container; no activation command was stubbed. Each case resets
only the disposable container's PID namespace and removes its stale test
pidfile because its sleep PID 1 does not clean /run or reap daemon children.

Focal sssctl returns 1 for harmless skipped hidden/non-.conf names. A native
case validates the narrowly accepted diagnostic, while a real invalid-option
case still fails. Another case runs --diff with a dummy LDAP bind credential
and confirms the credential is retained in configuration but absent from
Ansible output. No real credential or identity-provider connection is used.

Pinned static checks passed after the final symlink correction: ansible-core
2.19.14 full site syntax check, yamllint 1.37.1, and ansible-lint 25.6.1 for
the affected task and handler files. See static-results.json and
container-results.log. The latter captures the final native execution output.

Full-role convergence, systemd boot behavior, smartcard login, domain-backed
authentication, offline credential aging, and production acceptance were not
tested. The role requires an already provisioned SSSD identity configuration.
