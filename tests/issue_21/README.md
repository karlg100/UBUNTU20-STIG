# Issue #21 container regression

The suite imports each of the nine actual permission controls, seeds forbidden bits under their real container paths, and checks correction, preservation of stricter modes, repeat-run idempotence, and disabled controls. The existing UBTU-20-010423 missing gate is a separate defect, so its disabled case is explicitly excluded. UBTU-20-010427 retains its inherited trailing-s tag; the tests select that real tag without changing it.

The runner refuses a container without the exact supplied `task` label, `issue=21`, an Ubuntu 20.04 userspace, or an empty host-mount list. It calls the role through `ansible.builtin.import_role` and `containers.podman.podman`; it does not substitute simplified task implementations. All remediation and fixtures stay inside the disposable container. The controller only writes temporary playbooks and optional logs.

## Run

Use a rootless Podman controller with Ansible and the role's collections installed. The verified environment is recorded in [VALIDATION.md](VALIDATION.md). A minimal target needs Python only:

```sh
podman run --detach --name ubuntu20-issue-21 \
  --label task=ubuntu20-issue-21 --label issue=21 \
  docker.io/library/ubuntu:20.04@sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214 \
  sleep infinity
podman exec ubuntu20-issue-21 apt-get update -qq
podman exec --env DEBIAN_FRONTEND=noninteractive ubuntu20-issue-21 \
  apt-get install --yes --no-install-recommends python3
python3 tests/issue_21/test_container.py --container ubuntu20-issue-21 \
  --task-label ubuntu20-issue-21 --logs /tmp/ubuntu20-issue-21-logs
podman rm --force ubuntu20-issue-21
```

Run the tests before cleanup, even when a test fails; remove only the named test container. Do not mount host directories or use an existing application container. If the controller uses a login-scoped rootless Podman namespace, keep that login alive for the entire run.

To compare an unchanged baseline checkout, pass `--role-root /path/to/baseline`. The same assertions should fail for the behavior described in the issue. These selected-control tests do not establish full-role, service, authentication, or reboot acceptance.
