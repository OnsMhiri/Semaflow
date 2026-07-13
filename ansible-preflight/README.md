# ansible-preflight

Brings **all VMs to a clean, identical OS baseline** before any tool installation. This is the step that runs **between** `ansible-bootstrap` (connectivity check) and `ansible-k8s` (cluster deployment).

## Structure

```
ansible-preflight/
├── ansible.cfg
├── group_vars/all.yml       Timezone, NTP, SSH config path, hosts_entries list
├── roles/
│   ├── os_baseline/         apt upgrade, base packages, NTP, timezone, hostname, SSH hardening
│   │   ├── tasks/main.yml
│   │   └── handlers/main.yml
│   └── hosts_sync/          Writes all node IPs to /etc/hosts on every VM
│       └── tasks/main.yml
└── site.yml
```

## What it does

1. **os_baseline** (all VMs):
   - `apt update && apt dist-upgrade`
   - Installs essentials: `python3`, `curl`, `gnupg`, `chrony`, `vim`, `net-tools`, etc.
   - Enables and starts `chrony` (NTP time sync)
   - Sets the system timezone (`Africa/Tunis`)
   - Sets hostname from the Ansible inventory name
   - Hardens SSH: `PasswordAuthentication no`, `PermitRootLogin prohibit-password`

2. **hosts_sync** (all VMs):
   - Writes `controlplane`, `worker1`, `worker2` entries into `/etc/hosts`
   - Verifies name resolution with a ping test

## Usage

Run this **after** `ansible-bootstrap` passes and **before** `ansible-k8s`:

```bash
# Step 1 — Verify SSH + resources
cd ansible-bootstrap && ansible-playbook site.yml

# Step 2 — Prepare OS baseline on all VMs  ← THIS MODULE
cd ../ansible-preflight && ansible-playbook site.yml

# Step 3 — Deploy Kubernetes
cd ../ansible-k8s && ansible-playbook site.yml
```

## Idempotency

- `apt upgrade` only runs if packages are outdated (`cache_valid_time: 3600`)
- `lineinfile` tasks are idempotent (regexp-based replace)
- Hostname is set even on re-runs (no-op if already correct)
- SSH handler only fires if a config line actually changed
