# Issue #30 container validation

Validated December 10, 2026 against baseline `7ab2d4b0f79102235cb76986d52e12734d332fc4`
and this branch's working source on Ubuntu 20.04.6 LTS (amd64).

Controller: ansible-playbook [core 2.16.3]; target Python 3.8.10;
Podman 4.9.3 rootless. The runtime selected community.general 11.4.1 and
containers.podman 1.20.1. Native package versions:

```text
iptables	1.8.4-3ubuntu2.1
systemd	245.4-4ubuntu3.24
ufw	0.36-6ubuntu1.1
```

The unchanged baseline reproduced the reported bug. All fixed cases passed:

- both disabled do not activate
- 434 native UFW active existing rule preserved repeat unchanged
- 454 tag and default management port
- empty management preserves existing access

Each enabled convergence was followed by a repeat with zero changed tasks.
The scripts import the real role tasks with the issue's control tags.
The UFW container used native systemd PID 1 and its own network namespace with NET_ADMIN/NET_RAW. The fixed task produced active UFW state and native iptables rules, preserving an existing UDP allow rule and rate-limiting the management TCP rules so they do not bypass later SSH limits. No host firewall, host network, or host mount was used. SSH reachability from a separate client and VM reboot persistence were not tested.
