<div align="center">
  <h2>Semaflow: GitLab CI/CD Automation</h2>
</div>

## Component Overview
The **ansible-gitlab** component automates the deployment of a self-hosted **GitLab Community Edition** instance into the Kubernetes cluster.

---

Automated GitLab CE deployment natively on worker1, and GitLab Runner on Kubernetes via Helm.

## Structure

```
ansible-gitlab/
├── ansible.cfg
├── group_vars/all.yml
├── roles/
│   ├── gitlab_ce/            Install GitLab CE on worker1
│   │   └── tasks/main.yml
│   └── gitlab_runner/        Install Runner via Helm on control-plane
│       └── tasks/main.yml
└── site.yml
```

## What it does

1. **gitlab_ce** (on worker1): 
   - Extends LVM if space is available
   - Installs required packages
   - Installs GitLab CE natively (`apt install gitlab-ce`)
   - Sets root password to `Ons*12345678`
   - Generates a Personal Access Token (`pipeline-token`)
2. **gitlab_runner** (on control-plane): 
   - Uses the generated PAT to register a runner via GitLab API
   - Installs GitLab Runner on K8s via Helm

## Usage

```bash
cd ansible-gitlab
ansible-playbook site.yml
```

## Access

- **URL:** `http://<WORKER1_IP>` 
- **Username:** `root`
- **Password:** `Ons*12345678`

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
