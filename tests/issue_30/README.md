# Issue #30 native Ubuntu 20.04 regression

Run `test_container.py` on a Linux controller with Podman, Ansible, and the
`containers.podman` and role dependency collections available. The controller
used for the recorded run was ansible-core 2.16.3. The test requires a disposable
Ubuntu 20.04 container labelled `codex.task=01a26057` and `codex.issue=30`, with
no host bind mounts and no host network. It changes system files inside that
container. Use a unique container name when sharing a host.

Prepare an Ubuntu 20.04 image containing `python3 sudo ufw systemd systemd-sysv dbus iproute2 procps`. For the UFW regression,
install systemd/systemd-sysv/dbus in the image and boot it with `/sbin/init`.
Do not install these test packages on the controller or mount host directories.

```sh
podman run --detach --name YOUR_UNIQUE_CONTAINER \
  --label codex.task=01a26057 --label codex.issue=30 \
  --systemd=always --cap-add=NET_ADMIN --cap-add=NET_RAW YOUR_FOCAL_TEST_IMAGE /sbin/init
python3 tests/issue_30/test_container.py --container YOUR_UNIQUE_CONTAINER \
  --role "$PWD" --output /tmp/your-unique-results/fixed/results.json
```

To reproduce the bug, pass a separate checkout of baseline commit
`7ab2d4b0f79102235cb76986d52e12734d332fc4` with `--role` and add `--expect-bug`.
The baseline run succeeds only when it observes the reported defect. The normal
run verifies the corrected behavior and idempotence; detailed Ansible output
is saved beside the result JSON. Remove only the exact test container and
artifacts you created; never prune a shared runtime.

See [VALIDATION.md](VALIDATION.md) for observed results and limits.
