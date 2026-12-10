# Issue #26 validation

The unchanged baseline broadened permissions and removed setgid in a disposable Ubuntu 20.04 container. The symbolic sticky-bit correction passed both tests.

| Initial directory mode | Baseline result | Fixed result |
| --- | --- | --- |
| `0703` | `1777` | `1703` |
| `0702` | `1777` | `1702` |
| `0777` | `1777` | `1777` |
| `2703` | `1777` | `3703` |
| `1703` | `1703` | `1703` |

The baseline had one expected failing enabled-control test and one passing disabled-control test. The fixed checkout passed both; a subsequent enabled run reported `changed=0`, and disabled execution preserved all initial bits. Native typing was enabled.

The implementation changes only `mode: '1777'` to `mode: a+t`, retaining discovery and the control gate.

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
