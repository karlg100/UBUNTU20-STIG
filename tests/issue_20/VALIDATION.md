# Issue #20 validation

The unchanged baseline produced the reported modes in a disposable Ubuntu 20.04 container. The two-line correction passed all three tests.

| Case | Baseline | Fixed |
| --- | --- | --- |
| Command requiring mode repair, native typing | `1363` | `0755` |
| Command selected solely for owner correction, native typing | `1363` | `0755` |
| Same command cases, non-native typing | `0755` | `0755` |
| APT configuration, both typing settings | `1204` | `0644` |
| Disabled controls | unchanged | unchanged |
| Repeat after correction, both typing settings | not reached after mode assertion failures | `changed=0` |

`ANSIBLE_JINJA2_NATIVE=true` and `false` were tested explicitly. The baseline had two expected failing tests and one passing disabled-control test; the fixed checkout passed all three. The command vulnerability depends on preservation of native types; the APT literal-mode defect reproduces with either setting.

The fixed implementation quotes only the two erroneous decimal values. It preserves public variables, control gates, and discovery behavior.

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
