# Issue #24: Graphical banner activation

Related issue: https://github.com/karlg100/UBUNTU20-STIG/issues/24

Controls: **UBTU-20-010002 and UBTU-20-010003**. Base: `devel` at `7ab2d4b0f79102235cb76986d52e12734d332fc4`. Validation date: 2026-12-10.

The unchanged role wrote the banner but reported zero changes and did not invoke either handler. The fix retains the module's change/failure results, orders dconf before GDM activation, and uses an actual gdm3 service restart.

The fixed tests compile the role-written banner with native dconf, read back `banner-message-text`, and verify that a deliberately minimal gdm3 test unit activates only after the compiled database exists. Changed execution reported 3 changes, the repeat reported 0, disabled/non-desktop execution reported 0, and a file-edit failure was surfaced.

The official Focal gdm3 package 3.36.3-0ubuntu0.20.04.4 was separately inspected: its native service runs `/usr/share/gdm/generate-config` at startup. The test unit does **not** run a real GDM display or user session; desktop display/login acceptance remains pending.

## Environment and evidence

- Ubuntu 20.04.6, Python 3.8.10, native Ubuntu packages; exact package versions are recorded in [fixed-result.json](fixed-result.json).
- Controller: ansible-core 2.16.3 / Python 3.12.3; containers.podman 1.11.0, community.general 8.3.0, ansible.posix 1.5.4.
- Separate labelled rootless Podman container, no mounts, native systemd. No host package/service/sysctl changes or full-role run.
- [Baseline reproduction](baseline-result.json), [fixed result](fixed-result.json), and [reproducible test](../../tests/issue24/test_banner.py).
- The test imports the actual role's `fix-cat2` tasks and selects the affected tag. It does not copy the remediation implementation into a mock test task.

Repository static checks are recorded separately by the integration review.
