# Issue #21 validation

The unchanged baseline missed the seeded forbidden bits in all nine controls on Ubuntu 20.04. The corrected predicates passed all 11 tests, including the eight applicable disabled-control subcases.

| Controls | Initial noncompliant mode | Baseline | Fixed |
| --- | --- | --- | --- |
| 010128, audit log directory | `0727` | `0727` | `0750` |
| 010133, audit configuration | `0604` | `0604` | `0640` |
| 010199, audit tools | `0707` | `0707` | `0755` |
| 010416, generic logs | `0604` | `0604` | `0640` |
| 010419, `/var/log` | `0707` | `0707` | `0755` |
| 010422, `/var/log/syslog` | `0604` | `0604` | `0640` |
| 010423, command directories | `0707` | `0707` | `0755` |
| 010426, library files | `0707` | `0707` | `0755` |
| 010427, library directories | `0707` | `0707` | `0755` |

The baseline had ten expected failing tests (the nine corrections plus a special-bit preservation case) and a passing disabled-control test containing eight subcases. The fixed checkout passed all eleven tests. Each corrected control was repeated with `changed=0`. Restrictive `0400` and `0700` permissions remained unchanged, including direct checks on the single-path audit-log-directory, `/var/log`, and syslog controls. A library directory with `2755` retained its setgid bit; the baseline unnecessarily changed that mode to `0755`.

The implementation tests ordinary prohibited permission bits. It retains the configured remediation mode variables and does not add or remove special bits on objects that have no forbidden ordinary access. Native typing was enabled. The Podman connection runs as container root; `ansible_become: false` avoids requiring sudo inside this minimal test image.

Two pre-existing behaviors remain explicitly outside this fix: UBTU-20-010423 lacks its per-control gate, so its disabled case is excluded; UBTU-20-010427 carries the existing `UBTU-20-010427s` tag, which is used to select the actual task. These limitations are not presented as passing disabled/tag compatibility checks.

## Environment and scope

- Date: 2026-12-10.
- Baseline: fork `devel` at `7ab2d4b0f79102235cb76986d52e12734d332fc4`, verified against GitHub before testing.
- Target: Ubuntu 20.04.6 LTS, x86_64; official `ubuntu:20.04` image digest `sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214`, with the distribution Python package installed.
- Target Python: 3.8.10 (`python3.8` package `3.8.10-0ubuntu1~20.04.18`).
- Controller: ansible-core 2.16.3, Python 3.12.3, Jinja 3.1.2.
- Collections: containers.podman 1.11.0, community.general 8.3.0, community.crypto 2.17.1, ansible.posix 1.5.4.
- Transport: rootless Podman 4.9.3 to a labelled disposable container, with no host mounts. Test fixtures and role changes affected only that container. Source, temporary playbooks, and logs were kept in an isolated controller workspace.
- Tests call the actual role through `import_role`, selecting the affected controls by their existing tags. They do not replace task implementations with test substitutes.

These tests establish the selected filesystem-control behavior in Ubuntu 20.04 userspace. They do not establish complete role convergence, service behavior, login/lockout, reboot behavior, or production acceptance. The repository's newer pinned static-check environment is a separate validation step.
