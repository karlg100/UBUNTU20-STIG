# Issue #22 validation

Validated on December 10, 2026 against devel base
7ab2d4b0f79102235cb76986d52e12734d332fc4.

- Disposable Ubuntu 20.04 containers, rootless Podman 4.9.3, no host mounts.
- Ubuntu image digest: sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214.
- Controller: ansible-core 2.16.3, Python 3.12.3; target Python 3.8.10.
- Native PAM: libpam-runtime and libpam-modules 1.3.1-5ubuntu4.7.
- Stock pam-auth-update SHA256:
  a1ed2132f165223bb7a34cdf490b083023a4d81662068ba0c0c84e961e94abb8.
- Collections: containers.podman 1.11.0, community.general 8.3.0,
  ansible.posix 1.5.4, community.crypto 2.17.1; compatibility transport used
  community.docker 3.7.0.

All 11 native tests in test_issue22.py passed. The exact baseline control left
nullok in common-auth. The fixed control corrects selected profile owners and
both generated stacks, preserves profile selections and unrelated entries,
survives stock regeneration, and reports no change on repeat/disabled runs.
Check mode predicts the change without writes. Tests exercise nullok and
nullok_secure, existing custom module options, unmanaged stack edits,
compliant custom stacks with override=true, generator failure and rollback.
The new null-password control and existing faillock control converge in both
execution orders and remain stable after native regeneration.

The existing, unchanged tests/pam/test_faillock.py also passed all 20 cases on
this branch in a separate disposable container. A private temporary docker
wrapper forwarded CLI calls to rootless podman; no host packages, daemon socket
or host mounts were added. The suite's original container-label guard remained
active. Its native tooling, ownership, migration and failure tests ran without
altering the suite.

Pinned static checks passed: ansible-core 2.19.14 full site syntax check,
yamllint 1.37.1, and ansible-lint 25.6.1 for the affected task file.
See static-results.json, container-results.log and faillock-compat-results.log.

No full hardening role, interactive login/lockout acceptance, package-upgrade
lifecycle, or production deployment was tested. Unselected profiles are not
rewritten; newly selected or package-replaced profiles require a later role run.
Local PAM changes that native regeneration cannot reconcile fail with restored
inputs instead of forcing replacement.
