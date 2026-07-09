# Internship-Devops

A DevOps platform that automates the full CI/CD pipeline of a project — from infrastructure provisioning to deployment and monitoring.

---

## Objective

Build a platform that:
1. Prepares infrastructure by installing all required tools on VMs via Ansible
2. Provides a web interface to manage the cluster, trigger installations, and monitor project state

---

## Architecture

```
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

### Platform Tabs

| Tab | Purpose |
|-----|---------|
| **SSH Config** | Enter VM IP addresses and SSH credentials to connect to all nodes |
| **Ansible Controller** | Install and configure Ansible on the controller machine |
| **Tool Installation** | Contains **sub-tabs for each tool** (K8s, Longhorn, ArgoCD, Grafana, SonarQube, Semantic Release). Each tool's tab allows you to trigger its Ansible playbook and view detailed real-time logs of the installation. |
| **Repo State & Info** | View repository status, pipeline state, and deployment info |

---

## Tool Installation Pipeline

Each tool has its own Ansible automation folder. They are executed in order:

```
Step 1          Step 2          Step 3          Step 4          Step 5          Step 6
┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│ K8s      │──▶│ Longhorn │──▶│ ArgoCD   │──▶│ Monitoring│──▶│ SonarQube│──▶│ Semantic │
│ Cluster  │   │ Storage  │   │ GitOps   │   │ Grafana + │   │ Code     │   │ Release  │
│          │   │          │   │          │   │ Prometheus│   │ Quality  │   │          │
└──────────┘   └──────────┘   └──────────┘   └──────────┘   └──────────┘   └──────────┘
```

---

## Project Structure

```
Internship-Devops/
│
├── inventory/hosts.yml       ← SINGLE SOURCE OF TRUTH for all IPs
│
├── ansible-bootstrap/        ← Verifies SSH and system requirements
│   ├── ansible.cfg
│   ├── roles/
│   └── site.yml
│
├── ansible-k8s/              ← Kubernetes cluster (kubeadm + containerd + Calico)
│   ├── ansible.cfg
│   ├── group_vars/all.yml
│   ├── roles/
│   │   ├── common/           System prerequisites (swap, modules, sysctl)
│   │   ├── containerd/       Container runtime + runc + CNI plugins
│   │   ├── kube_packages/    kubeadm, kubelet, kubectl
│   │   ├── control_plane/    kubeadm init + kubeconfig
│   │   ├── calico/           CNI network plugin
│   │   ├── helm/             Helm package manager
│   │   └── workers/          kubeadm join
│   └── site.yml
│
├── ansible-longhorn/         ← Longhorn distributed storage        (TODO)
│
├── ansible-argocd/           ← ArgoCD GitOps deployment
│   ├── ansible.cfg
│   ├── group_vars/all.yml
│   ├── roles/
│   │   ├── prerequisites/    Label worker2 with role=argocd
│   │   └── deploy/           Helm install + NodePort patch
│   └── site.yml
│
├── ansible-sonarqube/        ← SonarQube code quality analysis
│   ├── ansible.cfg
│   ├── group_vars/all.yml
│   ├── roles/
│   │   ├── prerequisites/    sysctl on worker2 + node label
│   │   └── deploy/           Helm install + verification
│   └── site.yml
│
├── ansible-monitoring/       ← Grafana + Prometheus monitoring      (TODO)
├── ansible-semantic-release/ ← Semantic versioning & release        (TODO)
│
└── README.md                 ← This file
```

---

## Getting Started

### Prerequisites

- 3 Ubuntu/Debian VMs (1 control plane + 2 workers) provisioned via CloudStack
- SSH access to all VMs from the controller machine

**Node Allocations & Tools:**
*   **controlplane** (`10.110.188.91`): Kubernetes Master
*   **worker1** (`10.110.188.93`): GitLab, Longhorn Replica 1
*   **worker2** (`10.110.188.99`): SonarQube, ArgoCD, Monitoring (Grafana/Prometheus), Longhorn Replica 2

*(Note: Longhorn requires minimum 2 replicas spread across the workers for high availability)*

### Step 0 — Bootstrap Ansible Controller

Before running any playbooks, you must configure the machine that will act as the Ansible controller (the machine running the deployments).

1. **Install Ansible on the controller:**
   ```bash
   sudo apt update
   sudo apt install -y ansible sshpass
   ```

2. **Generate SSH key (if you don't have one):**
   ```bash
   ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa -N ""
   ```

3. **Copy SSH key to all VMs:**
   Replace `<IP>` with the IP of each VM (10.110.188.91, 10.110.188.93, 10.110.188.99) and enter the password when prompted:
   ```bash
   ssh-copy-id root@<IP>
   ```
   *Note: If you are not using `root`, replace it with your sudo user.*

### Step 1 — Configure Global Inventory

Edit the **single source of truth** inventory file at the root: `inventory/hosts.yml`

```yaml
all:
  children:
    k8s_cluster:
      children:
        control_plane:
          hosts:
            controlplane:
              ansible_host: 10.110.188.91
        workers:
          hosts:
            worker1:
              ansible_host: 10.110.188.93
            worker2:
              ansible_host: 10.110.188.99
  vars:
    ansible_user: root
    ansible_ssh_private_key_file: ~/.ssh/id_rsa
    ansible_python_interpreter: /usr/bin/python3
```

*(Note: All other Ansible folders will automatically use this file. If your IPs change, you only update them here once!)*

### Step 2 — Verify Connectivity (Bootstrap)

Before running any installations, verify that Ansible can connect to all VMs and that they meet the minimum requirements (2 CPUs, 2GB RAM):

```bash
cd ansible-bootstrap
ansible-playbook site.yml
```

### Step 3 — Deploy Kubernetes Cluster

```bash
cd ../ansible-k8s
ansible-playbook site.yml
```

This runs 7 roles in order:
1. **common** → disable swap, load kernel modules, configure sysctl
2. **containerd** → install containerd + runc + CNI plugins
3. **kube_packages** → add K8s repo, install kubeadm/kubelet/kubectl
4. **control_plane** → kubeadm init, configure kubectl, generate join command
5. **calico** → deploy Calico CNI
6. **helm** → install Helm package manager on master
7. **workers** → join worker nodes to the cluster

### Step 4 — Install Remaining Tools

Each tool is isolated in its own directory for modularity. Execute their respective playbooks to deploy them:

#### 1. Longhorn (Storage) - *Pending*
```bash
cd ../ansible-longhorn
ansible-playbook site.yml
```

#### 2. SonarQube (Code Quality) - *Completed*
```bash
cd ../ansible-sonarqube
ansible-playbook site.yml
```
**Deployment Details:**
*   **Target Node:** `worker2` (Enforced via Kubernetes `nodeSelector`)
*   **System Prep:** Automatically configures `vm.max_map_count=262144` on `worker2` for Elasticsearch compatibility.
*   **Storage:** Uses Longhorn `StorageClass` with a 10Gi PVC.
*   **Access:** `http://<ANY_WORKER_IP>:30090`
*   **Default Credentials:** `admin` / `admin`

#### 3. ArgoCD (GitOps) - *Completed*
```bash
cd ../ansible-argocd
ansible-playbook site.yml
```
**Deployment Details:**
*   **Target Node:** `worker2` (Enforced via Kubernetes `nodeSelector` with label `role=argocd`)
*   **Service:** Automatically patched from ClusterIP to **NodePort**
*   **Access:** `http://<WORKER_IP>:<NODEPORT>` (NodePort shown in playbook output)
*   **Credentials:** `admin` / auto-generated password (printed at end of playbook run)

#### 4. Monitoring (Grafana + Prometheus) - *Pending*
```bash
cd ../ansible-monitoring
ansible-playbook site.yml
```

---

## Tools Overview — NodePort Access

All web UIs are exposed via **NodePort** services. Access them at `http://<WORKER_IP>:<NodePort>`.

| Tool | NodePort | Access URL | Credentials |
|------|----------|------------|-------------|
| **ArgoCD** | `30080` | `http://<WORKER_IP>:30080` | `admin` / auto-generated |
| **SonarQube** | `30090` | `http://<WORKER_IP>:30090` | `admin` / `admin` |
| **Longhorn** | `30000` | `http://<WORKER_IP>:30000` | No auth |
| **Grafana** | `30030` | `http://<WORKER_IP>:30030` | `admin` / `admin` |
| **Prometheus** | `30090` | `http://<WORKER_IP>:30091` | No auth |

> **Where are these defined?** Each port is a variable in the tool's `group_vars/all.yml`:
> - `ansible-argocd/group_vars/all.yml` → `argocd_nodeport: 30080`
> - `ansible-sonarqube/group_vars/all.yml` → `sonarqube_nodeport: 30090`
> - Future tools will follow the same pattern.

---

## Status

- [x] `ansible-k8s` — Kubernetes cluster deployment
- [ ] `ansible-longhorn` — Longhorn storage
- [x] `ansible-argocd` — ArgoCD GitOps
- [ ] `ansible-monitoring` — Grafana + Prometheus
- [x] `ansible-sonarqube` — SonarQube
- [ ] `ansible-semantic-release` — Semantic Release
- [ ] Platform Web UI
