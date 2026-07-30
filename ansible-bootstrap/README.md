<div align="center">
  <h2>Semaflow: OS Bootstrap Automation</h2>
</div>

## Component Overview
The **ansible-bootstrap** component connects to the raw VMs and configures the base operating system requirements (SSH hardening, package updates, swap disabling) required before Kubernetes can be installed.

---

Verifies SSH connectivity and system requirements on all VMs before installing any tools.

## Structure

```
ansible-bootstrap/
├── ansible.cfg
├── setup_ssh_keys.sh         Auto SSH key generation & VM deployment script
├── roles/
│   ├── connectivity_check/   Ping + sudo verification
│   └── system_info/          OS, RAM, CPU, disk check
└── site.yml
```

## What it does

1. **Automatic SSH Key Setup (`setup_ssh_keys.sh`)**:
   - Generates PC SSH RSA key pair (`~/.ssh/id_rsa`) if missing.
   - Reads target node IPs from `inventory/hosts.yml`.
   - Copies public key to all VMs (`ssh-copy-id root@<IP>`).
   - Configures target permissions (`chmod 700 /root/.ssh` and `chmod 600 /root/.ssh/authorized_keys`).
   - Enables root SSH access (`PermitRootLogin yes`) and restarts SSH service.
2. **connectivity_check** → SSH ping + sudo access test on all nodes.
3. **system_info** → Displays OS/RAM/CPU/disk and verifies K8s minimums (2GB RAM, 2 CPUs).

## Usage

When you click **Run Bootstrap** in the UI (or run `run_ansible_bootstrap.sh`), SSH setup runs automatically before the Ansible playbook!

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
