# Issue #28: AIDE initialization and pending baselines

Related issue: https://github.com/karlg100/UBUNTU20-STIG/issues/28

Controls: **UBTU-20-010450**. Base: `devel` at `7ab2d4b0f79102235cb76986d52e12734d332fc4`. Validation date: 2026-12-10.

The unchanged role skipped both initialization and copying when only aide.db.new existed, then printed the initialized message. The fix rejects this state with explicit review/recovery instructions and leaves the pending database untouched. An arbitrary existing pending database is not automatically accepted as trusted.

When neither database exists, initialization uses native aideinit, failures remain visible, and the active database is ensured through Ansible copy. Existing active databases are preserved. In Focal's aide-common 0.16.1-1ubuntu0.1, aideinit itself creates the active database on this clean path; the following copy correctly reports unchanged when it already matches.

The fixed tests passed pending-database rejection without mutation, clean initialization plus native `aide.wrapper --check`, both-databases and active-only repeats with 0 changes, disabled execution with 0 changes, and visible initialization failure on invalid AIDE configuration. The database covers a small controlled fixture; this does not establish a whole-host integrity baseline or separately inject a copy I/O failure.

## Environment and evidence

- Ubuntu 20.04.6, Python 3.8.10, native Ubuntu packages; exact package versions are recorded in [fixed-result.json](fixed-result.json).
- Controller: ansible-core 2.16.3 / Python 3.12.3; containers.podman 1.11.0, community.general 8.3.0, ansible.posix 1.5.4.
- Separate labelled rootless Podman container, no mounts, native systemd. No host package/service/sysctl changes or full-role run.
- [Baseline reproduction](baseline-result.json), [fixed result](fixed-result.json), and [reproducible test](../../tests/issue28/test_aide.py).
- The test imports the actual role's `fix-cat2` tasks and selects the affected tag. It does not copy the remediation implementation into a mock test task.

Repository static checks are recorded separately by the integration review.
