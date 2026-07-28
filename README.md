# Semaflow — DevOps Automation Platform

**Semaflow** is a full-stack DevOps operations platform that provides a unified web dashboard for provisioning, managing, and monitoring a complete on-premises Kubernetes-based infrastructure stack. It automates the deployment of Kubernetes clusters, GitLab CI/CD, ArgoCD GitOps, SonarQube code quality, Longhorn distributed storage, and Prometheus/Grafana monitoring — all through Ansible playbooks orchestrated by a FastAPI backend and controlled via a Streamlit frontend.

---

## 🏗️ Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Frontend (Streamlit)                         │
│  ┌─────────┬──────────┬────────┬────────┬────────┬──────────────┐  │
│  │Overview │Bootstrap │  K8s   │ GitLab │ArgoCD  │   Projects   │  │
│  │ SonarQube │Longhorn │Monitoring │Settings │          │  │
│  └─────────┴──────────┴────────┴────────┴────────┴──────────────┘  │
│                          │ HTTP REST API                           │
├──────────────────────────┼──────────────────────────────────────────┤
│                    Backend (FastAPI)                                │
│  ┌──────────┬───────────┬──────────┬───────────┬────────────────┐   │
│  │Ansible   │ Job/      │State     │Inventory  │  ArgoCD /      │   │
│  │Service   │Workflow   │Service   │Service    │  GitLab / Auth │   │
│  │          │ Manager   │          │           │  Services      │   │
│  └──────────┴───────────┴──────────┴───────────┴────────────────┘   │
│                          │ spawn                                    │
├──────────────────────────┼──────────────────────────────────────────┤
│               Ansible Playbooks (8 components)                      │
│  ┌──────┬──────┬────┬──────┬──────┬──────┬──────┬──────┐           │
│  │Boot  │ K8s  │GL  │ Argo │ SQ   │ LH   │ Mon  │Reset │           │
│  └──────┴──────┴────┴──────┴──────┴──────┴──────┴──────┘           │
│                          │ SSH                                     │
├──────────────────────────┼──────────────────────────────────────────┤
│                    Target VMs (Bare-metal / VMs)                    │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Control-Plane    Worker-1    Worker-2    Worker-N           │   │
│  │  (K8s CP + tools) (apps)      (storage)    (monitoring)      │   │
│  └──────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📂 Repository Structure

```
semaflow/
├── README.md                          # This file
├── docker-compose.yml                 # PostgreSQL + pgAdmin for persistence
├── Vagrantfile                        # Vagrant VM provisioning for local dev
├── pyproject.toml                     # Python project config (uv)
├── uv.lock                            # Locked dependencies
├── kubernetes-state-verification-guide.md
│
├── inventory/                         # Ansible inventory (auto-generated)
│   └── hosts.yml
│
├── backend/                           # FastAPI REST API
│   ├── app/
│   │   ├── main.py                    # API entry point, all routes
│   │   ├── models.py                  # Pydantic schemas
│   │   └── services/
│   │       ├── ansible_service.py     # Ansible playbook orchestration
│   │       ├── job_manager.py         # Background job/workflow execution
│   │       ├── state_service.py       # Platform component state persistence
│   │       ├── inventory_service.py   # Ansible inventory file management
│   │       ├── health_service.py      # Remote health checks via SSH
│   │       ├── insights_service.py    # Component data insights via SSH
│   │       ├── argocd_service.py      # ArgoCD app config management
│   │       ├── gitlab_service.py      # GitLab API integration
│   │       └── auth_service.py        # User authentication
│   ├── db/init.sql                    # PostgreSQL schema
│   ├── data/                          # State persistence (JSON + job logs)
│   └── tests/                         # Pytest test suite
│
├── frontend/                          # Streamlit dashboard
│   ├── app.py                         # Entry point, auth, routing
│   ├── config.py                      # Configuration management
│   ├── theme.py                       # CSS + visual theming
│   ├── components/                    # Reusable UI components
│   │   ├── badges.py, cards.py, charts.py
│   │   ├── console.py, headers.py
│   │   ├── node_selector.py, tables.py
│   ├── page_modules/                  # Page rendering modules
│   │   ├── overview.py, bootstrap.py, cluster.py
│   │   ├── gitlab.py, sonarqube.py, argocd.py
│   │   ├── longhorn.py, monitoring.py
│   │   ├── projects.py, settings.py
│   └── utils/                         # API client, session, validation
│       ├── api_client.py, session.py
│       ├── formatters.py, status.py, validators.py
│
├── ansible-bootstrap/                 # Ansible: OS pre-flight checks
├── ansible-k8s/                       # Ansible: Kubernetes cluster setup
├── ansible-longhorn/                  # Ansible: Longhorn storage deploy
├── ansible-gitlab/                    # Ansible: GitLab CE + Runner deploy
├── ansible-argocd/                    # Ansible: ArgoCD deploy + app sync
├── ansible-sonarqube/                 # Ansible: SonarQube deploy
├── ansible-monitoring/                # Ansible: Prometheus + Grafana deploy
└── ansible-reset/                     # Ansible: Full platform teardown
```

---

## 🚀 Features

### Cluster Provisioning
- **Inventory Management** — Define control-plane and worker nodes, SSH credentials, and tool-to-node assignments via a structured form
- **Workflow Orchestration** — Execute sequential Ansible playbooks (`bootstrap → preflight → k8s`) as a single workflow with automatic rollback on failure
- **Live Job Logs** — Poll real-time `ansible-playbook` stdout/stderr line-by-line during execution

### Infrastructure Components
| Component | Description | Ansible Role |
|-----------|-------------|-------------|
| **Kubernetes** | K8s cluster with Calico CNI, Metrics Server, Helm | `ansible-k8s` |
| **Longhorn** | Distributed block storage for K8s | `ansible-longhorn` |
| **GitLab** | GitLab CE + GitLab Runner with CI/CD | `ansible-gitlab` |
| **ArgoCD** | GitOps continuous delivery controller | `ansible-argocd` |
| **SonarQube** | Code quality and security analysis | `ansible-sonarqube` |
| **Monitoring** | Prometheus + Grafana stack | `ansible-monitoring` |

### CI/CD Pipeline Management
- **Project Registration** — Track GitLab repositories with branch detection
- **Live Pipeline Monitoring** — View real-time GitLab CI/CD pipeline jobs and statuses
- **Branch Protection** — Toggle and verify branch protection via GitLab API
- **Auto-Issue Detection** — Automatic issue generation when pipeline stages fail, with remediation suggestions

### GitOps Deployment
- **ArgoCD Integration** — Deploy user applications to Kubernetes via ArgoCD with one click
- **K8s Manifest Generation** — Automatic generation of Deployment, Service, and Ingress manifests
- **Live App URLs** — Resolve and display NodePort URLs for deployed applications

### Multi-Tenancy
- **User Isolation** — Each user sees and manages only their own projects and components
- **Authentication** — Login/signup with session persistence
- **Per-User State** — Platform component states are isolated per owner

### Health & Verification
- **Health Gates** — Component health checks (containerd, Calico, Longhorn, ArgoCD, etc.) with verification status
- **Cluster Node View** — Real-time Kubernetes node status, resource usage, and capacity metrics
- **SSH-Based Checks** — Remote health verification via SSH to the control-plane node

---

## 🛠️ Technology Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Python 3.11+, Streamlit, Plotly, Pandas |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic |
| **Orchestration** | Ansible (playbooks per component) |
| **Container Runtime** | Docker, containerd |
| **Orchestrator** | Kubernetes (kubeadm-based) |
| **Database** | PostgreSQL 16 (via docker-compose) |
| **CI/CD** | GitLab CE + GitLab Runner |
| **GitOps** | ArgoCD |
| **Code Quality** | SonarQube |
| **Storage** | Longhorn |
| **Monitoring** | Prometheus, Grafana |
| **CNI** | Calico |
| **Virtualization** | Vagrant (local dev), KVM/libvirt (prod) |
| **Package Manager** | uv (Python) |

---

## 🔧 Quick Start

### Prerequisites
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- Target VMs with SSH access (or Vagrant for local dev)
- Docker and docker-compose (for PostgreSQL)

### 1. Clone and Install Dependencies

```bash
git clone <repo-url> && cd semaflow

# Install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Sync all dependencies (reads pyproject.toml)
uv sync
```

### 2. Start the Database

```bash
docker compose up -d
# Starts PostgreSQL on port 5433, pgAdmin on port 5050
```

### 3. Launch the Backend

```bash
cd backend
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
# API docs: http://localhost:8000/docs
```

### 4. Launch the Frontend

```bash
cd frontend
uv run streamlit run app.py
# Dashboard: http://localhost:8501
```

### 5. Configure the Ansible Inventory

Access the dashboard → **Kubernetes** tab → Use the **Inventory** form to add your control-plane and worker nodes (IPs, SSH user, SSH key path).

### 6. Provision the Cluster

Use the **Bootstrap** tab to run the bootstrap playbook, then the **Kubernetes** tab to trigger the cluster creation workflow (`bootstrap → preflight → k8s`).

### 7. Deploy Platform Tools

Once the cluster is ready, use each component tab (GitLab, ArgoCD, Longhorn, SonarQube, Monitoring) to deploy the corresponding Ansible playbook.

---

## 📖 Page Reference

| Page | Function | Key Features |
|------|----------|-------------|
| **Overview** | Platform status summary | Deployed/remaining components, quick-access cards, health gates |
| **Bootstrap** | OS pre-flight checks | SSH connectivity, system info, bootstrap playbook |
| **Kubernetes** | Cluster provisioning | Inventory form, workflow execution, node view, health verification |
| **Longhorn** | Storage management | Deployment, volumes, insights, health checks |
| **GitLab** | CI/CD management | GitLab CE deploy, Runner config, credentials view, pipeline links |
| **SonarQube** | Code analysis | Deployment, quality gates, project insights |
| **ArgoCD** | GitOps controller | Deployment, app management, sync status |
| **Monitoring** | Observability | Prometheus/Grafana deploy, metrics visualization |
| **Projects** | CI/CD pipeline tracking | Project registration, live pipeline status, branch protection, ArgoCD deployment |
| **Settings** | Platform configuration | Component state management, credentials view |

---

## 🔐 API Endpoints Overview

The FastAPI backend exposes the following endpoint groups:

| Group | Endpoints | Purpose |
|-------|-----------|---------|
| **Health** | `GET /`, `GET /health`, `GET /health/gates`, `GET /health/{component}` | System health and verification |
| **Auth** | `POST /auth/login`, `POST /auth/signup` | User authentication |
| **Inventory** | `GET /inventory`, `POST /inventory`, `POST /inventory/node-assignment` | Ansible inventory management |
| **Workflows** | `POST /cluster/create`, `GET /workflows/{id}` | Cluster creation workflow |
| **Deploy** | `POST /deploy/{component}`, `POST /deploy/reset` | Component deployment |
| **Jobs** | `GET /jobs`, `GET /jobs/{id}`, `GET /jobs/{id}/logs` | Background job tracking |
| **Platform** | `GET /platform/status`, `GET /components`, `GET /components/{name}` | Component state |
| **Projects** | `GET/POST /projects`, `PATCH /projects/{id}/stages/{name}`, `POST /projects/{id}/deploy` | Pipeline management |
| **GitLab** | `GET /projects/{id}/gitlab-pipelines`, `GET /gitlab/branches`, `POST /projects/{id}/protect-branch` | GitLab integration |
| **Credentials** | `GET /credentials/{component}` | Auto-generated credentials |
| **Cluster** | `GET /cluster/verify`, `GET /cluster/nodes` | K8s cluster verification |
| **Insights** | `GET /insights/{component}` | Component-specific insights |
| **ArgoCD** | `GET /argocd/apps`, `GET /argocd/apps/{name}` | ArgoCD app configs |

Full auto-generated docs at `http://localhost:8000/docs` when the backend is running.

---

## 🧪 Testing

```bash
# Backend tests
cd backend && uv run pytest tests/ -v

# Multi-tenancy tests
uv run pytest tests/test_multi_tenancy.py -v
```

---

## 🤝 Contributing

This is an internal platform engineering project. For feature requests or bug reports, contact the platform team.

---

## 📝 License

Internal use — Semaflow Platform Operations

---

**Version:** 0.2.0  
**Last Updated:** 2026-07-28