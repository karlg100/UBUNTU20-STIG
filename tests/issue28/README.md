# Native Ubuntu 20.04 regression for issue #28

This standalone script exercises the actual tagged role tasks. Run it only on a disposable rootless Podman test host with Ansible and the collections declared by the role. It refuses containers without the supplied task label, the issue label `28`, Ubuntu 20.04, or with any host/data mounts.

Prepare a fresh Ubuntu 20.04 container with `python3 systemd systemd-sysv dbus aide aide-common sudo` installed **inside the container**, commit that disposable setup to a task-owned local image, and start an issue-specific container from it using `/lib/systemd/systemd`. Use `--image-volume=ignore --systemd=always`, no host mounts, and these labels:

```sh
--label codex.task=YOUR_UNIQUE_TASK_LABEL --label codex.issue=28
```

Wait for the container's systemd to finish starting. The script accepts `running` or `degraded`; it separately checks the relevant service behavior. Keep the owning login session alive if the rootless test account does not have lingering enabled. Do not change host lingering or Podman state to run this test.

From the role checkout:

```sh
python3 tests/issue28/test_aide.py \
  --container YOUR_ISSUE_CONTAINER \
  --task-label YOUR_UNIQUE_TASK_LABEL \
  --output /tmp/YOUR_UNIQUE_TASK_DIR/issue-28-fixed
```

For the baseline, export commit `7ab2d4b0f79102235cb76986d52e12734d332fc4` into a separate test directory and pass `--baseline --role /path/to/baseline`. This mode asserts the original defect. The default mode asserts corrected behavior, idempotence, disabled controls, and the additional cases documented in [the validation report](../../validation/issue-28/README.md).

Remove only the exact containers/images and temporary directory created for this test. Never prune shared container resources. The script itself changes only the identified disposable container and its requested local output directory.
