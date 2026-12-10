# Issue #20 container regression

The suite imports the actual UBTU-20-010449/010456 controls. It verifies APT and command modes with native typing enabled and disabled, a command selected only for incorrect ownership, unchanged repeat runs, and disabled controls.

The runner refuses a container without the exact supplied `task` label, `issue=20`, an Ubuntu 20.04 userspace, or an empty host-mount list. It calls the role through `ansible.builtin.import_role` and `containers.podman.podman`; it does not substitute simplified task implementations. All remediation and fixtures stay inside the disposable container. The controller only writes temporary playbooks and optional logs.

## Run

Use a rootless Podman controller with Ansible and the role's collections installed. The verified environment is recorded in [VALIDATION.md](VALIDATION.md). A minimal target needs Python only:

```sh
podman run --detach --name ubuntu20-issue-20 \
  --label task=ubuntu20-issue-20 --label issue=20 \
  docker.io/library/ubuntu:20.04@sha256:8feb4d8ca5354def3d8fce243717141ce31e2c428701f6682bd2fafe15388214 \
  sleep infinity
podman exec ubuntu20-issue-20 apt-get update -qq
podman exec --env DEBIAN_FRONTEND=noninteractive ubuntu20-issue-20 \
  apt-get install --yes --no-install-recommends python3
python3 tests/issue_20/test_container.py --container ubuntu20-issue-20 \
  --task-label ubuntu20-issue-20 --logs /tmp/ubuntu20-issue-20-logs
podman rm --force ubuntu20-issue-20
```

Run the tests before cleanup, even when a test fails; remove only the named test container. Do not mount host directories or use an existing application container. If the controller uses a login-scoped rootless Podman namespace, keep that login alive for the entire run.

To compare an unchanged baseline checkout, pass `--role-root /path/to/baseline`. The same assertions should fail for the behavior described in the issue. These selected-control tests do not establish full-role, service, authentication, or reboot acceptance.
