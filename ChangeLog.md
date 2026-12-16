# Changelog

## 1.3.1 — preserve stricter password-age policies — 2026-12-15

This patch release includes all changes in 1.3.0 and the maximum password-age
correction from PR #46.

- Treat `ubtu20stig_pass_max_days` as a ceiling: preserve valid shorter local `PASS_MAX_DAYS` values byte-for-byte, and tighten larger or native-unlimited values.
- Retain the default of 60 days, normal variable precedence, category/rule/tag gates, and check-mode behavior.
- Validate native numeric formats and reject duplicate, malformed, zero, unsupported negative, NUL-containing, or overflowing input before writing.
- Preserve comments and add a missing active directive. This control affects new-account defaults; it does not change existing accounts' password-age fields.

Validation of the fix passed 79 native Ubuntu 20.04.6 cases: 78 candidate cases
and one baseline reproducer. Coverage includes new-account inheritance, preserved
file bytes, overrides, numeric formats, rejected inputs, gates, check mode, and
zero-change repeat runs. Final formatting preserved task semantics and all 78
executed candidate fixtures byte-for-byte. The release retains the existing
stock-Focal PAM regression suite and static CI checks.

Operator overrides above 60 days are not compliant defaults for the documented
60-day benchmark. Full-role/host convergence, scanner results, interactive
login/authentication, and reboot acceptance are outside this focused validation.

## 1.3.0 — remediation correctness and activation — 2026-12-10

This release fixes twelve independently reproduced remediation defects. The
benchmark remains Ubuntu 20.04 DISA STIG V1R7.

- Fix ambiguous decimal permission modes ([PR #32](https://github.com/karlg100/UBUNTU20-STIG/pull/32); [issue #20](https://github.com/karlg100/UBUNTU20-STIG/issues/20)).
- Detect forbidden permission bits independently ([PR #33](https://github.com/karlg100/UBUNTU20-STIG/pull/33); [issue #21](https://github.com/karlg100/UBUNTU20-STIG/issues/21)).
- Disable null passwords through selected PAM profiles ([PR #34](https://github.com/karlg100/UBUNTU20-STIG/pull/34); [issue #22](https://github.com/karlg100/UBUNTU20-STIG/issues/22)).
- Preserve temporary and emergency account deadlines ([PR #35](https://github.com/karlg100/UBUNTU20-STIG/pull/35); [issue #23](https://github.com/karlg100/UBUNTU20-STIG/issues/23)).
- Activate changed graphical login banners ([PR #36](https://github.com/karlg100/UBUNTU20-STIG/pull/36); [issue #24](https://github.com/karlg100/UBUNTU20-STIG/issues/24)).
- Remediate each discovered rsyslog configuration path ([PR #37](https://github.com/karlg100/UBUNTU20-STIG/pull/37); [issue #25](https://github.com/karlg100/UBUNTU20-STIG/issues/25)).
- Preserve directory permissions when adding the sticky bit ([PR #38](https://github.com/karlg100/UBUNTU20-STIG/pull/38); [issue #26](https://github.com/karlg100/UBUNTU20-STIG/issues/26)).
- Activate changed chrony server configuration ([PR #39](https://github.com/karlg100/UBUNTU20-STIG/pull/39); [issue #27](https://github.com/karlg100/UBUNTU20-STIG/issues/27)).
- Handle incomplete AIDE initialization explicitly ([PR #40](https://github.com/karlg100/UBUNTU20-STIG/pull/40); [issue #28](https://github.com/karlg100/UBUNTU20-STIG/issues/28)).
- Configure cached authentication expiry in SSSD PAM sections ([PR #41](https://github.com/karlg100/UBUNTU20-STIG/pull/41); [issue #29](https://github.com/karlg100/UBUNTU20-STIG/issues/29)).
- Activate UFW with management access and rate limiting ([PR #42](https://github.com/karlg100/UBUNTU20-STIG/pull/42); [issue #30](https://github.com/karlg100/UBUNTU20-STIG/issues/30)).
- Honor empty and literal sudo exemption lists ([PR #43](https://github.com/karlg100/UBUNTU20-STIG/pull/43); [issue #31](https://github.com/karlg100/UBUNTU20-STIG/issues/31)).

### Upgrade notes

- Pin installations to the `1.3.0` Git tag and validate runtime collections separately.
- Temporary and emergency accounts retain earlier or expired deadlines. Accounts without an acceptable expiration require an absolute date in `ubtu20stig_account_expiration_dates`; see the [lifecycle guidance](README.md#temporary-and-emergency-account-deadlines).
- Review `ubtu20stig_ufw_management_rules` before enabling firewall remediation. The default permits rate-limited TCP access on the configured Ansible SSH port before UFW is enabled; existing firewall rules are preserved.
- A preexisting pending AIDE database now requires explicit review instead of being silently trusted. Reconcile customized PAM stacks with their selected profile owners when regeneration reports a conflict.
- SSSD expiry configuration is section-aware, validates before activation, preserves supported snippet symlinks, and suppresses diffs that might expose configuration secrets.

### Validation scope

The fixes include focused Ubuntu 20.04 container regressions using the actual
role tasks, plus the existing 20 stock-Focal faillock cases. Validation exercises
PAM profile generation, account expiry, permission modes, SSSD activation, UFW
and iptables, rsyslog message delivery, chronyd activation, and AIDE initialization.
GDM activation uses a test service with native dconf compilation/readback;
chronyd runs with clock adjustment disabled inside its container.

These checks do not establish full-role VM convergence, real graphical login,
production authentication or lockout acceptance, remote SSH reachability after
firewall changes, or reboot acceptance. See the release PR and published release
for the final combined-source results and CI checks.

## 1.2.0 — first community release — 2026-10-15

The first release maintained in this community fork includes the changes below
since the inherited `1.1.2` tag. The benchmark remains Ubuntu 20.04 DISA STIG
V1R7; the role release number does not change the benchmark revision.

- Continue maintenance and contributions in [karlg100/UBUNTU20-STIG](https://github.com/karlg100/UBUNTU20-STIG), with support and review hosted in this repository.
- Correct audit-rule reporting so unchanged rules do not report changes ([PR #6](https://github.com/karlg100/UBUNTU20-STIG/pull/6)).
- Honor the UBTU-20-010072 disable flag ([PR #9](https://github.com/karlg100/UBUNTU20-STIG/pull/9)).
- Gate automatic reboots on persistent reboot requirements and preserve pending requests when reboot is skipped ([PR #10](https://github.com/karlg100/UBUNTU20-STIG/pull/10)).
- Refresh APT metadata only when its configurable cache age expires; the default is two hours ([PR #11](https://github.com/karlg100/UBUNTU20-STIG/pull/11)).
- Restrict excessive audit-log permissions while preserving already compliant modes ([PR #12](https://github.com/karlg100/UBUNTU20-STIG/pull/12)).
- Complete UBTU-20-010124 remediation for auditd's configured log group, log directory, and log files, with an independent daemon configuration reload ([PR #15](https://github.com/karlg100/UBUNTU20-STIG/pull/15)).
- Reconcile the role's three faillock PAM profiles as one family and support explicit migration to selected external profiles, with conflict checks and rollback on generation failure ([PR #17](https://github.com/karlg100/UBUNTU20-STIG/pull/17)).
- Replace inherited infrastructure-dependent CI with GitHub-hosted static checks and remove automatic Galaxy publishing.
- Add 20 regression tests exercising the actual faillock control with stock Ubuntu 20.04 PAM tooling in a disposable container.
- Update contributor, installation, configuration, and testing guidance for the independent community fork.

### Upgrade notes

- Pin role installations to the `1.2.0` Git tag. Install and validate runtime collections separately as described in [Distribution](README.md#distribution).
- A disabled faillock control remains a no-op by default. Existing deployments that need to remove legacy role profiles must explicitly configure `ubtu20stig_faillock_migrate_to_profiles`; read [the migration guidance](README.md#pam-faillock-ownership-and-legacy-migration) before enabling it.
- An expired APT cache can legitimately report a change. Skipped reboots remain pending until a reboot occurs.

### Validation scope

The earlier audit and idempotence fixes passed a real-host repeat run with
`ok=208 changed=0 unreachable=0 failed=0`. The subsequent faillock migration
change is covered by 20 native PAM configuration regression tests, including
repeat runs. Those tests do not establish login/lockout acceptance or full-role
convergence with the migration enabled. Validate the release and site-specific
settings on a representative Ubuntu 20.04 system before deployment.

## Inherited Ansible Lockdown history

The entries below describe the original project. References to its releases, issue numbers, and support channels are historical; current support is documented in [SUPPORT.md](SUPPORT.md).

### Based on Stig v1r7 - Jan 2023

- ansible version updated to 2.10.1 minimum
- updates to pre-commit config
- gitignore updated

### Release 0.9.1

- yamllint update
- ansible-lint updated
- linting
- workflow
- readme layout
- discord link
- precommit added

Issues

- thanks to @kfiresmith
  - [ansible-lockdown/UBUNTU20-STIG#11](https://github.com/ansible-lockdown/UBUNTU20-STIG/issues/11)
  - [ansible-lockdown/UBUNTU20-STIG#12](https://github.com/ansible-lockdown/UBUNTU20-STIG/issues/12)
- thanks to @alex-rowe
  - [ansible-lockdown/UBUNTU20-STIG#13](https://github.com/ansible-lockdown/UBUNTU20-STIG/issues/13)

### Release 0.9.0

### April 2023 Updates

- Ansible-lint Check
- Yamllint Updated File
- Yamllint Check
- Updated Module Names To Full
- Updated License
- Updated Readme To New Format

### Initial Release

- Updated to release V1R7
