# Issue #25: Rsyslog path discovery

Related issue: https://github.com/karlg100/UBUNTU20-STIG/issues/25

Controls: **UBTU-20-010403**. Base: `devel` at `7ab2d4b0f79102235cb76986d52e12734d332fc4`. Validation date: 2026-12-10.

The unchanged role interpreted two matching lines in one file as a single newline-containing path, wrote a malformed nested path, and left the intended file untouched. The fix asks grep for filenames, deduplicates them, iterates over real paths and settings, and retains the empty-match fallback. Discovery errors other than the normal no-match status are no longer hidden.

The fixed tests cover no matches, one match, two lines in one file, and matches across two files. Each configuration converged; all four immediate repeats reported 0 changes. Disabled execution reported 0 changes. Native `rsyslogd -N1` passed, the real systemd service remained active, repeat runs did not restart it, and a local auth-facility message reached `/var/log/secure`. No newline-containing paths were created.

## Environment and evidence

- Ubuntu 20.04.6, Python 3.8.10, native Ubuntu packages; exact package versions are recorded in [fixed-result.json](fixed-result.json).
- Controller: ansible-core 2.16.3 / Python 3.12.3; containers.podman 1.11.0, community.general 8.3.0, ansible.posix 1.5.4.
- Separate labelled rootless Podman container, no mounts, native systemd. No host package/service/sysctl changes or full-role run.
- [Baseline reproduction](baseline-result.json), [fixed result](fixed-result.json), and [reproducible test](../../tests/issue25/test_rsyslog.py).
- The test imports the actual role's `fix-cat2` tasks and selects the affected tag. It does not copy the remediation implementation into a mock test task.

Repository static checks are recorded separately by the integration review.
