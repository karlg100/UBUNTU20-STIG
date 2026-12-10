# Issue #31 container validation

Validated December 10, 2026 against baseline `7ab2d4b0f79102235cb76986d52e12734d332fc4`
and this branch's working source on Ubuntu 20.04.6 LTS (amd64).

Controller: ansible-playbook [core 2.16.3]; target Python 3.8.10;
Podman 4.9.3 rootless. The runtime selected community.general 11.4.1 and
containers.podman 1.20.1. Native package versions:

```text
sudo	1.8.31-1ubuntu1.5
```

The unchanged baseline reproduced the reported bug. All fixed cases passed:

- empty list corrected and repeat unchanged
- literal names and username boundaries
- disabled control unchanged
- multiple files valid and repeat unchanged
- multiple NOPASSWD tags corrected in one run with an unchanged repeat

Each enabled convergence was followed by a repeat with zero changed tasks.
The scripts import the real role tasks with the issue's control tags.
The test executes the actual tagged control and validates the resulting files with stock Focal visudo. It covers empty and literal username exemptions, leading whitespace, comments, username boundaries, disabled control, multiple files, and unchanged repeats. Interactive sudo authentication was not exercised.
