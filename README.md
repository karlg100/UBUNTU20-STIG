# Ubuntu 20.04 DISA STIG — Community Fork

This repository is a community-maintained fork of [ansible-lockdown/UBUNTU20-STIG](https://github.com/ansible-lockdown/UBUNTU20-STIG). MindPoint Group no longer maintains the Ubuntu 20.04 role. Maintenance and contributions continue independently in [karlg100/UBUNTU20-STIG](https://github.com/karlg100/UBUNTU20-STIG).

The original work by MindPoint Group / Ansible Lockdown and its contributors remains credited. The [MIT license and original copyright notice](LICENSE) are preserved.

## Remediate Ubuntu 20.04 against the [DISA STIG](https://public.cyber.mil/stigs/downloads/)

### Based on [ Ubuntu 20.04 DISA STIG Version 1, Rel 7 released on Jan 26, 2023 ](https://dl.dod.cyber.mil/wp-content/uploads/stigs/zip/U_CAN_Ubuntu_20-04_LTS_V1R7_STIG.zip)

---

[![Stars](https://img.shields.io/github/stars/karlg100/UBUNTU20-STIG?label=Repo%20Stars&style=social)](https://github.com/karlg100/UBUNTU20-STIG)
[![Issues Open](https://img.shields.io/github/issues-raw/karlg100/UBUNTU20-STIG?label=Open%20Issues)](https://github.com/karlg100/UBUNTU20-STIG/issues)
[![Pull Requests](https://img.shields.io/github/issues-pr/karlg100/UBUNTU20-STIG?label=Pull%20Requests)](https://github.com/karlg100/UBUNTU20-STIG/pulls)
[![License](https://img.shields.io/github/license/karlg100/UBUNTU20-STIG?label=License)](LICENSE)

---

## Community support

Use [this repository's issues](https://github.com/karlg100/UBUNTU20-STIG/issues) for questions, bug reports, and feature requests. Submit proposed changes as [pull requests](https://github.com/karlg100/UBUNTU20-STIG/pulls) targeting this repository's `devel` branch. See [SUPPORT.md](SUPPORT.md) for reporting and contribution guidance.

---

## Caution(s)

This role **will make changes to the system** which may have unintended consequences. This is not an auditing tool but rather a remediation tool to be used after an audit has been conducted.

Full-role check mode is not supported and is not a substitute for testing remediation on an Ubuntu 20.04 test system.

This role was developed against a clean install of the Ubuntu 20 operating system. If you are implementing to an existing system please review this role for any site specific changes that are needed.

### Reboot handling

`ubtu20_skip_reboot` defaults to `true`. After handlers finish, a normal role run checks Ubuntu's `/var/run/reboot-required` marker and the role's `/run/ubtu20stig-reboot-required` marker. It reboots only when a marker is present and automatic reboot is allowed. A skipped reboot produces an informational message without reporting a configuration change. Containers, chroots, and check mode never trigger an automatic reboot.

The role records successful GRUB updates and deferred changes to an immutable running audit configuration in its own marker. The marker remains pending across repeat runs until reboot clears `/run`; the role does not remove Ubuntu's marker. Immutable audit rules are assembled on disk for the next boot, without attempting a live load or restart. An unchanged audit configuration does not create a reboot request. Tagged runs that omit post-processing can leave a pending marker for a later full run.

Community fixes land in this fork's [devel branch](https://github.com/karlg100/UBUNTU20-STIG/tree/devel). See [releases](https://github.com/karlg100/UBUNTU20-STIG/releases) for published versions. Use a reviewed commit from this repository when pinning a deployment.

---

## Selecting STIG categories

The category switches `ubtu20stig_cat1_patch`, `ubtu20stig_cat2_patch`, and `ubtu20stig_cat3_patch` enable CAT I, CAT II, and CAT III tasks. All three default to `true`. Use these switches to select categories while retaining the role's supporting tasks. Individual control switches and task conditions also apply; review [defaults/main.yml](defaults/main.yml) for the complete configuration.

The category imports also provide the case-sensitive tags `cat1`, `cat2`, and `cat3`. Individual tasks may carry uppercase category tags, but those are not consistent selectors for an entire category. Selecting tags can omit prerequisite tasks, so validate the selected task sequence before applying it.

## Updating an existing deployment

Review the [changelog](ChangeLog.md), changed tasks, and variable defaults before adopting another revision. Validate the chosen role and dependency versions on a representative test system, including a repeat run with the same inputs.

## Auditing

This role performs remediation and includes manual-review warnings. It does not include an OpenSCAP report workflow or a standalone compliance scanner. Validate compliance separately against the benchmark used by your organization.

## Documentation

- [Community support and reporting problems](SUPPORT.md)
- [Requirements](#requirements)
- [Role variables and customization](#role-variables), with available settings in [defaults/main.yml](defaults/main.yml)
- [Control selection with tags](#tags)
- [Contributing changes](CONTRIBUTING.rst)
- [Issues](https://github.com/karlg100/UBUNTU20-STIG/issues) and [pull requests](https://github.com/karlg100/UBUNTU20-STIG/pulls)
- [Change history](ChangeLog.md)

## Requirements

- An Ubuntu 20.04 target. The role asserts the Ubuntu distribution and major version; it has no `skip_os_check` override.
- An Ansible controller, an inventory, connectivity to the target, and privilege escalation for remediation. See the official [installation guide](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html) and [getting-started guide](https://docs.ansible.com/projects/ansible/latest/getting_started/index.html).
- Python versions supported by your chosen Ansible and collection versions on the controller and target. The inherited role minimum in [metadata](meta/main.yml) and [the version assertion](vars/main.yml) is 2.10.1; this is not a tested compatibility matrix for every later release.
- The `community.general`, `community.crypto`, and `ansible.posix` collections declared in [meta/main.yml](meta/main.yml). See [Distribution](#distribution) for installation and [Testing](#testing) for the separate static-check environment.

Review the tasks and site-specific settings before applying the role. Authentication, networking, packages, and reboot behavior can affect access to an existing system.

## Role Variables

Use [defaults/main.yml](defaults/main.yml) as the configuration reference. Override values in inventory, `group_vars`, `host_vars`, or play variables so deployment settings stay separate from role source changes. Review individual control switches as well as the category switches; enabling a category does not make every control automatic. `ubtu20stig_disruption_high` defaults to `false` and enables tasks gated by that setting when changed to `true`.

### APT cache freshness

`ubtu20stig_apt_cache_valid_time` is the maximum age of cached APT metadata in seconds. It defaults to `7200` (two hours), matching the freshness interval used by the Ubuntu 22.04 and 24.04 roles. Set a non-negative integer; `0` requests a refresh on every run. The role preserves the APT module's change and failure reporting, so an expired cache can legitimately report a change and repository/signature errors still fail.

### Audit log ownership

`ubtu_20_010124` enforces the V1R7 STIG's root group policy: it sets one active `log_group = root` declaration in `/etc/audit/auditd.conf` and sets the configured audit log directory and its regular log files to group `root`. Configuration changes notify a SIGHUP reload of auditd. This daemon configuration reload is independent of kernel audit rule loading and does not require a reboot when the rules are immutable.

`ubtu_20_010123` separately controls file owner remediation. Disabling either control leaves that control's settings alone. With `ubtu_20_010122` also enabled, excessive log permissions are restricted while already compliant modes, including rotated logs at `0400`, are preserved. Validate ownership and permissions after daemon reload and log rotation on a test system, then repeat the role with the same inputs.

### PAM faillock ownership and legacy migration

With `ubtu_20_010072: true`, the role owns the `faillockpre`, `faillockmain`, and
`faillockpost` profiles as one family. It selects all three with stock
`pam-auth-update`, using selected-profile names and cached provenance instead of
searching for literal generated lines. A competing selected faillock family is
an error; the role does not assume that another profile's `requisite` control
has the same behavior as its own `required` control.

With `ubtu_20_010072: false` and the default empty migration list, the control
does no work, including on systems retaining legacy selections. Disabling a
control alone does not establish that another working lockout stack exists.

For an explicit migration, first install, select, and verify the replacement
profiles through their owning role. Then disable this control and name that
complete, already selected family, for example:

```yaml
ubtu_20_010072: false
ubtu20stig_faillock_migrate_to_profiles:
  - faillock-preauth
  - faillock
  - faillock-resetcounter
```

Those names are examples; use the actual profiles in your deployment. The list
is an explicit migration request, not an instruction to install or activate
external profiles. Keep CAT III processing enabled and select the
`UBTU-20-010072` tag when targeting this migration. It must not be combined with
an enabled `ubtu_20_010072` control.

The migration requires exactly one retained `preauth`, `authfail`, and `authsucc`
authentication entry. Supported external controls are `required` or `requisite`
for preauth, `[default=die]` for authfail, and `sufficient` for authsucc, with
preauth before and authfail after the other Primary authentication entries,
and authsucc in the Additional block. Choosing the external owner explicitly retains its control flags and
options; it does not convert or certify their authentication semantics. Other
layouts require review rather than automatic migration. The external owner is
responsible for its policy settings and authentication acceptance.

After validating the definitions, selections, cache, and generated faillock
entries, the role uses Focal's `--remove` to retire only its three unchanged
legacy profiles, then removes those definitions. Unrelated and retained profiles
are preserved. Customized legacy profiles, incomplete targets, mismatched
provenance, unseen default profiles, and conflicting declarations cause a
failure requiring review. Regeneration never uses `--force` or the nonstandard
`--disable` extension. A failed/refused regeneration restores the affected PAM
files, profile definitions, and selection values. Check mode validates and
predicts changes without applying them.

Review the generated stack and test the deployment's actual login and lockout
behavior in a disposable system before applying the migration to real hosts.
The [native regression tests](tests/pam/README.md) verify generation and
idempotence, not login acceptance.

## Tags

Control tasks carry tags for STIG identifiers, severity, and the affected system component. Tags are case-sensitive and do not override task conditions. Use `ansible-playbook --list-tasks --tags <tag> -i <inventory> site.yml` to inspect the selected tasks before execution.

Below is an example of the tag section from a control within this role. Using this example if you set your run to skip all controls with the tag CCI-002824, this task will be skipped. The opposite can also happen where you run only controls tagged with CCI-002824.

```yaml
tags:
      - UBTU-20-010448
      - CAT2
      - CCI-002824
      - SRG-OS-000433-GPOS-00193
      - SV-238369r853446_rule
      - V-238369
      - kernel
```

## Community Contribution

Contributions to this community fork are welcome. See [CONTRIBUTING.rst](CONTRIBUTING.rst) for the workflow and Developer's Certificate of Origin.

- Work in a separate branch and submit pull requests to `karlg100/UBUNTU20-STIG:devel`.
- GPG-sign and sign off commits intended for merge.
- Link the relevant fork issue and describe the problem, fix, and validation performed.
- Record the checks that passed and any test-system validation still pending. For behavior changes, include an appropriate functional test and repeat-run results when available.

## Firewall activation

`ubtu_20_010434` or `ubtu_20_010454` enables UFW's firewall policy as well as
its boot service. Before activation, `ubtu20stig_ufw_management_rules` adds
management access rules. The default permits rate-limited TCP on `ansible_port`
(or port 22 when unset). Set `from_ip` to restrict the source, or replace the
list with the management ports and networks required by the site. Rules default
to `limit`, so they do not bypass the role's later SSH rate-limit policy. Set
`rule: allow` explicitly for an unrestricted exception or a UDP rule:

```yaml
ubtu20stig_ufw_management_rules:
    - port: '2222'
      proto: tcp
      from_ip: 192.0.2.0/24
```

Existing UFW rules and policies are preserved. An empty list adds no management
exceptions; use it only when the necessary access rules are already configured
or management occurs through a console. Changing this list adds the requested
rules but does not delete previously configured rules.

## Testing

[Community CI](.github/workflows/ci.yml) runs on pull requests and pushes to `devel` and `main`, and can be started manually. It runs YAML lint (including workflows), GitHub Actions validation with actionlint, an Ansible syntax check, and Ansible lint on a GitHub-hosted Ubuntu runner. It uses read-only repository permissions and requires no AWS credentials, private infrastructure repository, or self-hosted runner.

CI also exercises UBTU-20-010072 with stock Ubuntu 20.04 PAM tooling in a disposable Docker container. It tests profile ownership, explicit legacy migration, selection preservation, regenerated-stack stability, failure handling, and repeated Ansible execution. See [the native PAM tests](tests/pam/README.md). It does not run the full role, test login/lockout behavior, or establish production acceptance. Full-role convergence, audit service behavior, and reboot handling still require representative Ubuntu 20.04 system testing.

From the repository root, reproduce the Python-based checks with Python 3.12:

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r .ci/requirements.txt
export ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections"
export ANSIBLE_LOCAL_TEMP="$PWD/.ansible/tmp"
ansible-galaxy collection install -r .ci/collections.yml
yamllint --strict .
ansible-playbook --syntax-check -i localhost, site.yml
ansible-lint --offline site.yml
```

The CI workflow also validates its own syntax with actionlint; its version and checksum are recorded in the workflow. CI dependencies are pinned in `.ci/` and are separate from the role's runtime collection requirements. Commit signatures and sign-off are reviewed by maintainers.

## Distribution

Install this community role directly from [this Git repository](https://github.com/karlg100/UBUNTU20-STIG), selecting a reviewed commit or release. Role versions are identified by Git tags and are separate from the DISA benchmark revision. For example, this Ansible Galaxy requirements entry pins this community release:

```yaml
roles:
  - name: ubuntu20_stig
    src: https://github.com/karlg100/UBUNTU20-STIG.git
    scm: git
    version: "1.3.1"
```

Run `ansible-galaxy role install -r requirements.yml`. Install the required collections separately; see the official [collection installation guide](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html). From a checkout of this role, the inherited collection manifest can be installed with:

```sh
ansible-galaxy collection install -r collections/requirements.yml
```

That manifest uses public collection Git repositories without version pins. For repeatable deployments, use your own collection requirements file with versions validated on your Ubuntu 20.04 test system. The pins in `.ci/collections.yml` define static CI checks and do not establish runtime compatibility.

The metadata identifies this fork as `karlg100.ubuntu20_stig`; that does not imply it has been published to Galaxy. The inherited automatic Galaxy publishing workflow has been removed. Any future Galaxy publication requires a verified community-owned namespace and an explicitly configured release process.

## Optional local hooks

After installing [pre-commit](https://pre-commit.com), run the configured hooks from the repository root:

```sh
pre-commit run --all-files
```

These include additional secret and formatting checks. They are separate from the checks run by Community CI.

### Null-password PAM policy

`ubtu_20_010463` removes complete `nullok` and `nullok_secure` options from
`pam_unix.so` entries in selected `pam-auth-update` profiles, then regenerates
using stock `pam-auth-update --package`. Both generated authentication and
password stacks are verified. Profile selections and unrelated PAM entries
are preserved. Unselected profiles are not changed; rerun the role after
changing selections or upgrading PAM profile packages.

The control never forces regeneration over local stack edits. If PAM refuses
regeneration, if profile selections would change, or if unrelated entries would
change, it restores its files and reports the conflict. Reconcile custom PAM
changes with their owning profiles before retrying. The disabled control is a
no-op. Existing faillock profile ownership and migration behavior are unchanged.

### Temporary and emergency account deadlines

`ubtu20_temp_account` and `ubtu20_emergency_account` continue to accept account
names. Their expiration is never extended by a role run. Existing earlier or
expired deadlines are preserved. An account with no expiration, or with one more
than three UTC calendar days away, requires an explicit original provisioning
or activation deadline in `ubtu20stig_account_expiration_dates`:

```yaml
ubtu20_temp_account: [temporary_user]
ubtu20stig_account_expiration_dates:
    temporary_user: '2026-12-13'
```

Use an absolute date within the account's authorized lifetime, not a template
that recalculates three days from each run. Linux account expiry uses calendar
days; the role accepts a deadline no later than three days after the current UTC
date. This does not establish when an existing account was created. The operator
must supply that lifecycle information when the existing deadline is absent or
unacceptable. Renewing an account requires a separate authorized provisioning
action; this role will retain its earlier deadline. Failed `chage` operations
now fail the control rather than being hidden.

### SSSD cached authentication expiry

`ubtu_20_010441` requires an existing, provisioned `/etc/sssd/sssd.conf`.
The role sets `offline_credentials_expiration = 1` in `[pam]`, removes misplaced
instances from other sections, and normalizes existing instances in supported
nonhidden `conf.d/*.conf` snippets, including symlinks that SSSD follows.
Snippets without that setting are preserved.
This prevents a later snippet from overriding the policy while retaining other
site configuration. Files edited by the control are owned by root with mode
`0600`. Changes validate with `sssctl config-check` before restarting SSSD;
validation failure stops activation. The role installs `sssd-tools` for this
check. Disable the control when its smartcard/cached-authentication requirement
is not applicable; the role does not provision an identity domain for a host.

### Maximum password lifetime

`ubtu20stig_pass_max_days` defaults to 60, the Ubuntu20 V2R4 maximum. An explicit
180-day ceiling is outside this legacy benchmark limit; it is not a new STIG default.

`ubtu20stig_pass_max_days` is a ceiling, not a command to normalize every host to
that value. A single valid positive local `PASS_MAX_DAYS` at or below the ceiling
is left byte-for-byte unchanged. A larger value or exact `-1` (unlimited) is
tightened to the ceiling. A missing directive gets an active entry; commented
entries are preserved. A missing whole file retains the existing failure behavior.

The selected variable must be a canonical positive decimal integer no greater than
2147483647. Normal inventory/group/host and extra-vars precedence applies; the task
never rewrites this public variable from the observed file. Native decimal, optional
plus, octal and hexadecimal file tokens are interpreted using their actual bases
(for example, `030` means 24). Zero, duplicate active directives, empty/malformed
values, inline comments, NUL bytes, unsupported negative values and integer overflow fail
with a diagnostic before any file write. Raw LF lines and complete ASCII directive
syntax are validated before interpreting a token; Unicode comments remain allowed.
Zero can force expiry and is not raised.

The existing category/rule/tag gates and audit exports are retained. This task changes
new-account defaults only; it does not modify existing accounts' password-age fields.
Use the native variable for an operator policy override; do not change the benchmark
identity just to choose a password lifetime. The external audit applies its own
release-specific checks independently.

### Changed-character policy (UBTU-20-010053)

`ubtu20stig_pwquality_difok` remains 8 by default. That default is a minimum:
the control preserves a stronger effective value loaded from pwquality snippets
and the main file. Snippets are read in filename order before the main file;
the last active assignment wins. The control reconciles active main-file duplicates
into one assignment and leaves snippet files, standalone comments, unrelated settings, and
existing file ownership and permissions intact. The main file must already exist
through the pwquality package or the role's prerequisite controls. The installed
`libpwquality.so.1` library is required to read native policy; selecting CATIII alone
does not install missing CATII package prerequisites. Missing prerequisites fail
before writing. Existing native defaults and snippet parsing come from this library.

Non-default values are explicit operator policy and are written exactly, including
0 as an intentional exception that disables most old/new password similarity checks.
Native integer or decimal integer string values from -2147483647 through 2147483646
are accepted, retaining native signed-integer overrides. Malformed
inputs or an invalid native configuration fail before writing. An explicitly supplied 8
has the same preservation behavior as the default; the role cannot distinguish the
origin of an Ansible variable with that value. Values below 8 are not STIG compliant.

PAM module arguments can override this file policy. This control does not rewrite
PAM stacks or remove deliberate PAM overrides. Check the actual password-change
service and use an ordinary user supplying both old and new passwords when
validating enforcement. A root password reset does not establish difok enforcement.
