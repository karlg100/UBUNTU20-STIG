# Issue #22 container regression tests

Run from a controller with Ansible, the role collections and rootless Podman.
Provide a disposable Ubuntu 20.04 container with Python 3, PAM, passwd, SSSD and
sssd-tools installed. The container must have no host mounts and labels
`issue=22` and `task=<your-test-label>`.

```sh
ANSIBLE_COLLECTIONS_PATH=/usr/share/ansible/collections python3 tests/issue22/test_issue22.py \
  --container YOUR_DISPOSABLE_CONTAINER --task-label YOUR_TEST_LABEL \
  --baseline-role /path/to/unfixed/devel
```

The baseline argument is optional. Tests invoke the actual tagged role tasks;
they do not replace remediation with test-only implementations. Run only in a
disposable container: the suite changes its configuration and uses deliberate
failure fixtures. This is bounded control validation, not full-role acceptance.
