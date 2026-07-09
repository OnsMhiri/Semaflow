# 🚀 DevOps Automation Platform

A complete, automated CI/CD platform that provisions infrastructure, deploys tools via Kubernetes, and provides a unified dashboard for cluster management.

![Status](https://img.shields.io/badge/Status-In%20Development-yellow)
![Platform](https://img.shields.io/badge/Platform-Kubernetes%20%7C%20Ansible-blue)
![Tools](https://img.shields.io/badge/Tools-GitLab%20%7C%20ArgoCD%20%7C%20SonarQube-brightgreen)

---

## 🎯 Objective

This project aims to build a fully automated DevOps platform that:
1. **Prepares Infrastructure:** Installs and configures all required CI/CD tools on raw VMs via modular Ansible playbooks.
2. **Unified Management:** Provides a web interface to trigger installations, monitor cluster state, and manage the pipeline from a single dashboard.

---

## 🏗️ Architecture

The platform relies on a control-plane architecture where a central controller manages the cluster nodes.

```text
┌──────────────────────────────────────────────────────────────────┐
│                      DevOps Platform (Web UI)                    │
├──────────┬──────────────┬────────────────────────────────┬───────┤
│  Tab 1   │    Tab 2     │           Tab 3                │ Tab 4 │
│  SSH     │  Ansible     │     Tool Installation          │ Repo  │
│  Config  │  Controller  │  [K8s][Longhorn][ArgoCD]...    │ State │
└────┬─────┴──────┬───────┴───────────────┬────────────────┴───┬───┘
     │            │                       │                    │
     ▼            ▼                       ▼                    ▼
  Enter VM    Setup Ansible       Select a tool tab         View repo
  IPs & SSH   on controller       to run its Ansible        status & info
  credentials                     playbook and view logs
```

### 🔄 Tool Installation Pipeline

The tools are designed to be deployed sequentially. Each tool has its own isolated, idempotent Ansible directory:

```text
Step 1       Step 2       Step 3       Step 4       Step 5       Step 6       Step 7
┌───────┐   ┌────────┐   ┌────────┐   ┌────────┐   ┌──────────┐ ┌──────────┐ ┌──────────┐
│ K8s   │──▶│Longhorn│──▶│GitLab &│──▶│ArgoCD  │──▶│Monitoring│▶│SonarQube │▶│ Semantic │
│Cluster│   │Storage │   │Runner  │   │GitOps  │   │Grafana + │ │Code      │ │ Release  │
│       │   │        │   │        │   │        │   │Prometheus│ │Quality   │ │          │
└───────┘   └────────┘   └────────┘   └────────┘   └──────────┘ └──────────┘ └──────────┘
```

---

## ⚙️ Prerequisites & Node Allocation

Before starting, you need **3 Ubuntu/Debian VMs** (1 control plane + 2 workers) provisioned via CloudStack, and SSH access from your controller machine.

| Node | IP Address | Assigned Roles & Tools |
|------|------------|------------------------|
| **controlplane** | `10.110.188.91` | Kubernetes Master |
| **worker1** | `10.110.188.93` | GitLab CE (Native), Longhorn Replica 1 |
| **worker2** | `10.110.188.99` | SonarQube, ArgoCD, Monitoring, Longhorn Replica 2 |

> *Note: Longhorn requires a minimum of 2 replicas spread across the workers for high availability.*

---

## 🚀 Installation Guide

### Step 0: Bootstrap Ansible Controller
Configure the machine that will run the deployments:
```bash
sudo apt update && sudo apt install -y ansible sshpass
ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa -N ""

# Copy keys to all 3 VMs (replace <IP> with 10.110.188.91, 10.110.188.93, 10.110.188.99)
ssh-copy-id root@<IP>
```

### Step 1: Configure Global Inventory
Edit the **single source of truth** inventory file at `inventory/hosts.yml` with your actual IPs. All ansible playbooks will automatically read from this file.

### Step 2: Verify Connectivity (Bootstrap)
Ensure Ansible can reach all VMs and that they meet Kubernetes minimum requirements (2 CPUs, 2GB RAM):
```bash
cd ansible-bootstrap && ansible-playbook site.yml
```

### Step 3: Deploy Kubernetes Cluster
Deploy container runtime, K8s components, Calico CNI, and Helm:
```bash
cd ../ansible-k8s && ansible-playbook site.yml
```

### Step 4: Install CI/CD Tools
Deploy the remaining stack. Each folder contains a detailed `README.md` explaining its specific logic.

*   `cd ../ansible-longhorn && ansible-playbook site.yml` *(Pending)*
*   `cd ../ansible-gitlab && ansible-playbook site.yml` **(Completed)**
*   `cd ../ansible-argocd && ansible-playbook site.yml` **(Completed)**
*   `cd ../ansible-monitoring && ansible-playbook site.yml` **(Completed)**
*   `cd ../ansible-sonarqube && ansible-playbook site.yml` **(Completed)**

---

## 🌐 Services & Access

All web UIs are exposed via **NodePort** services (except GitLab, which is native). Access them using the IP of the assigned worker node.

| Tool | Port | Access URL | Default Credentials |
|------|----------|------------|-------------|
| **GitLab CE** | `80` | `http://10.110.188.93` | `root` / `Ons*12345678` |
| **ArgoCD** | `31253` | `http://10.110.188.99:31253` | `admin` / *(auto-generated)* |
| **SonarQube** | `30090` | `http://10.110.188.99:30090` | `admin` / `admin` |
| **Longhorn** | `30000` | `http://<WORKER_IP>:30000` | *No auth* |
| **Grafana** | `30030` | `http://10.110.188.99:30030` | `admin` / `admin` |
| **Prometheus**| `30091` | `http://10.110.188.99:30091` | *No auth* |

> *Note: All generated passwords and connection details are automatically saved on the control plane under `/etc/devops-platform/` during installation.*

---

## 📂 Repository Structure

```text
Internship-Devops/
├── inventory/hosts.yml       ← SINGLE SOURCE OF TRUTH for all IPs
│
├── ansible-bootstrap/        ← 1. Verifies SSH & system requirements
├── ansible-k8s/              ← 2. Kubernetes cluster (kubeadm + containerd + Calico)
├── ansible-longhorn/         ← 3. Longhorn distributed storage
├── ansible-gitlab/           ← 4. GitLab CE (native) & GitLab Runner (K8s)
├── ansible-argocd/           ← 5. ArgoCD GitOps deployment
├── ansible-monitoring/       ← 6. Grafana + Prometheus monitoring
├── ansible-sonarqube/        ← 7. SonarQube code quality analysis
└── ansible-semantic-release/ ← 8. Semantic versioning & release pipeline
```
