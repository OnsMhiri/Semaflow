<div align="center">
  <h2>Semaflow: SonarQube Quality Automation</h2>
</div>

## Component Overview
The **ansible-sonarqube** component deploys **SonarQube**, providing continuous inspection of code quality and detecting security vulnerabilities.

---

Automated SonarQube deployment on Kubernetes via Helm.

## Structure

```
ansible-sonarqube/
├── ansible.cfg
├── inventory/hosts.yml
├── group_vars/all.yml
├── roles/
│   ├── prerequisites/        sysctl config on worker2 (vm.max_map_count)
│   └── deploy/               Helm install on control-plane
│       ├── tasks/main.yml
│       └── templates/sonarqube-values.yaml.j2
└── site.yml
```

## What it does

1. **prerequisites** (on worker2): Sets `vm.max_map_count=262144` for Elasticsearch
2. **deploy** (on control-plane): Adds SonarQube Helm repo, deploys with NodePort 30090

## Usage

```bash
cd ansible-sonarqube
ansible-playbook site.yml
```

## Access

- **URL:** `http://10.110.188.99:30090`
- **Default credentials:** `admin` / `admin` (change password on first login)

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
