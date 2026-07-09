# ansible-bootstrap

Verifies SSH connectivity and system requirements on all VMs before installing any tools.

## Structure

```
ansible-bootstrap/
├── ansible.cfg
├── roles/
│   ├── connectivity_check/   Ping + sudo verification
│   └── system_info/          OS, RAM, CPU, disk check
└── site.yml
```

## What it does

1. **connectivity_check** → SSH ping + sudo access test on all nodes
2. **system_info** → Displays OS/RAM/CPU/disk and verifies K8s minimums (2GB RAM, 2 CPUs)

## Usage

Run this **before** any tool installation:

```bash
cd ansible-bootstrap
ansible-playbook site.yml
```

If all nodes pass, you are ready to proceed with `ansible-k8s`.
