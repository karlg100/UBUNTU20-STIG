# Issue #27: Chrony configuration activation

Related issue: https://github.com/karlg100/UBUNTU20-STIG/issues/27

Controls: **UBTU-20-010435**. Base: `devel` at `7ab2d4b0f79102235cb76986d52e12734d332fc4`. Validation date: 2026-12-10.

The unchanged role added the new time source to chrony.conf but kept the old running daemon PID; `chronyc -n sources` did not show the new source. The fix notifies the existing restart handler when server/maxpoll content changes.

The fixed tests verified a changed PID and the new source in native chronyc output, a repeat with 0 changes and no restart, a maxpoll update with a restart, and disabled execution with 0 changes and unchanged service PID.

The native packaged service ran with `DAEMON_OPTS="-x"`, so chronyd never controlled the system clock. The container test gives it a PID file in its owned `/run/chrony` directory and adjusts the unit's PIDFile accordingly. These are test-only adaptations. The addresses are loopback fixtures; successful upstream time synchronization is not claimed.

## Environment and evidence

- Ubuntu 20.04.6, Python 3.8.10, native Ubuntu packages; exact package versions are recorded in [fixed-result.json](fixed-result.json).
- Controller: ansible-core 2.16.3 / Python 3.12.3; containers.podman 1.11.0, community.general 8.3.0, ansible.posix 1.5.4.
- Separate labelled rootless Podman container, no mounts, native systemd. No host package/service/sysctl changes or full-role run.
- [Baseline reproduction](baseline-result.json), [fixed result](fixed-result.json), and [reproducible test](../../tests/issue27/test_chrony.py).
- The test imports the actual role's `fix-cat2` tasks and selects the affected tag. It does not copy the remediation implementation into a mock test task.

Repository static checks are recorded separately by the integration review.
