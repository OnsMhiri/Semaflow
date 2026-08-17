<div align="center">
  <img src="Images/platform.png" width="150" height="150" alt="Semaflow Logo" />
  <h1>Semaflow Platform</h1>
  <p><strong>Seamlessly Orchestrate Your Engineering Operations</strong></p>
  <p><em>A full-stack DevOps orchestration platform for the Data Engineering &amp; Semantics Unit — deploy, manage, and monitor your entire Kubernetes infrastructure from a single pane of glass.</em></p>

  ![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)
  ![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?style=flat-square&logo=fastapi&logoColor=white)
  ![Streamlit](https://img.shields.io/badge/Streamlit-1.35+-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
  ![Ansible](https://img.shields.io/badge/Ansible-2.15+-EE0000?style=flat-square&logo=ansible&logoColor=white)
  ![Kubernetes](https://img.shields.io/badge/Kubernetes-1.29+-326CE5?style=flat-square&logo=kubernetes&logoColor=white)
  ![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
</div>

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [Architecture](#architecture)
3. [Infrastructure Topology](#infrastructure-topology)
4. [Technology Stack](#technology-stack)
5. [Project Structure](#project-structure)
6. [Part 1 — Semaflow Platform](#part-1--semaflow-platform)
   - [What it does](#what-it-does)
   - [Prerequisites](#prerequisites)
   - [Installation & Setup](#installation--setup)
   - [Running the Platform](#running-the-platform)
   - [Using the Dashboard](#using-the-dashboard)
7. [Part 2 — Semaphore Local Setup](#part-2--semaphore-local-setup)
   - [What is Semaphore?](#what-is-semaphore)
   - [Prerequisites](#prerequisites-1)
   - [Installation & Setup](#installation--setup-1)
   - [Configuring Semaphore](#configuring-semaphore)
   - [Running Playbooks from Semaphore](#running-playbooks-from-semaphore)
8. [Ansible Automation Engine](#ansible-automation-engine)
9. [SonarQube — GitLab Integration](#sonarqube--gitlab-integration)
10. [Quick Reference](#quick-reference)
11. [Conclusion](#conclusion)

---

## Project Overview

**Semaflow** is a comprehensive, full-stack internal operations dashboard and infrastructure orchestrator built during an internship at the Data Engineering & Semantics Unit.

Rather than forcing engineers to jump between multiple CLI tools and cloud consoles, Semaflow provides a **single unified pane of glass** that abstracts away the complexity of provisioning, configuring, and monitoring a production-grade DevOps lifecycle stack on a Kubernetes foundation.

This project is split into **two complementary parts**:

| # | Part | Purpose |
|---|------|---------|
| **1** | **Semaflow Platform** | A custom-built web dashboard (FastAPI + Streamlit) that triggers Ansible playbooks via a REST API. Designed for the production CloudStack environment. |
| **2** | **Semaphore Local** | An open-source Ansible UI (Semaphore) running locally via Docker, providing a simpler GUI to run the same playbooks independently — without the custom backend. |

Both parts target the same infrastructure goals. However, `Semaphore_Part/` contains its **own copies** of the Ansible playbooks — this is intentional:

| Reason | Explanation |
|--------|-------------|
| **Self-contained** | `Semaphore_Part/` can be used completely independently, without cloning or understanding the rest of the project. |
| **Extended bootstrap** | The Semaphore bootstrap adds Phase 0 & 1 (password-based SSH key deployment via `sshpass`) that the Semaflow version does not need — Semaflow manages SSH setup differently. |
| **Semaphore-specific plays** | Each `site.yml` in `Semaphore_Part/` includes extra info and summary plays at the start and end, providing richer log output inside the Semaphore UI. |

The core Ansible roles (tasks, handlers, templates) are shared in structure — only `site.yml` entry points and the bootstrap differ.

---

## Architecture

Semaflow is built using a modern, decoupled three-layer architecture:

```
┌─────────────────────────────────────────────────────────┐
│                  Browser / User                         │
└─────────────────────────┬───────────────────────────────┘
                          │ HTTP :8501
┌─────────────────────────▼───────────────────────────────┐
│             Frontend Layer (Streamlit)                  │
│  app.py → page_modules/  (overview, bootstrap,          │
│           gitlab, argocd, sonarqube, longhorn,          │
│           monitoring, cluster, projects, settings)      │
└─────────────────────────┬───────────────────────────────┘
                          │ REST HTTP :8000
┌─────────────────────────▼───────────────────────────────┐
│              Backend API Layer (FastAPI)                 │
│  main.py  →  services/                                  │
│    ├── ansible_service.py  (subprocess Ansible calls)   │
│    ├── job_manager.py      (async job queue + logs)     │
│    ├── auth_service.py     (session / auth)             │
│    ├── state_service.py    (cluster state persistence)  │
│    ├── health_service.py   (component health checks)    │
│    ├── gitlab_service.py   (GitLab API integration)     │
│    ├── argocd_service.py   (ArgoCD API integration)     │
│    ├── insights_service.py (analytics & metrics)        │
│    └── inventory_service.py(dynamic inventory writer)   │
└──────┬──────────────────────┬───────────────────────────┘
       │ SQL                  │ subprocess
┌──────▼──────┐    ┌──────────▼───────────────────────────┐
│ PostgreSQL  │    │          Automation Layer (Ansible)   │
│  (Docker)   │    │  ansible-bootstrap/   ansible-k8s/    │
│  port 5433  │    │  ansible-gitlab/      ansible-argocd/ │
│             │    │  ansible-sonarqube/   ansible-longhorn/│
│  pgAdmin    │    │  ansible-monitoring/  ansible-reset/  │
│  port 5050  │    └──────────────────────────────────────┘
└─────────────┘               │ SSH
                    ┌─────────▼─────────────────┐
                    │  Kubernetes Cluster (3-node)│
                    │  ┌────────┐ ┌────────────┐ │
                    │  │  CP    │ │  Worker 1  │ │
                    │  │(etcd)  │ │ (GitLab)   │ │
                    │  └────────┘ └────────────┘ │
                    │  ┌────────────────────────┐ │
                    │  │       Worker 2          │ │
                    │  │(SonarQube/ArgoCD/       │ │
                    │  │ Grafana/Longhorn)        │ │
                    │  └────────────────────────┘ │
                    └────────────────────────────┘
```

---

## Infrastructure Topology

The production infrastructure runs on **Apache CloudStack** with a 3-node Kubernetes cluster:

| Node | Role | vCPU | RAM | Dedicated Workloads |
|------|------|------|-----|---------------------|
| **controlplane** | Control Plane | 8 | 10 GB | Kubernetes API server, etcd, scheduler, controller-manager |
| **worker1** | Worker 1 | 8 | 16 GB | **GitLab CE** (high memory for runners + embedded Postgres) |
| **worker2** | Worker 2 | 8 | 13 GB | **SonarQube**, **ArgoCD**, **Grafana**, **Prometheus**, **Longhorn** |

---

## Technology Stack

### Application Stack (Semaflow Platform)

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **UI / Frontend** | [Streamlit](https://streamlit.io/) | 1.35+ | Interactive Python web dashboard |
| **API / Backend** | [FastAPI](https://fastapi.tiangolo.com/) | 0.110+ | High-performance async REST API |
| **Database** | [PostgreSQL](https://www.postgresql.org/) | 16 | Persistent state, users & project storage |
| **DB Admin** | [pgAdmin 4](https://www.pgadmin.org/) | latest | Database management UI |
| **Automation** | [Ansible](https://www.ansible.com/) | 2.15+ | Idempotent infrastructure provisioning |
| **Package Manager** | [uv](https://github.com/astral-sh/uv) | latest | Ultra-fast Python dependency resolver |
| **Containerization** | [Docker Compose](https://docs.docker.com/compose/) | latest | Spins up PostgreSQL + pgAdmin locally |

### DevOps Tools Deployed on the Cluster

| Tool | Target Node | NodePort | Purpose |
|------|------------|----------|--------|
| **Kubernetes** (kubeadm) | All nodes | — | Container orchestration platform |
| **Containerd** | All nodes | — | OCI-compliant container runtime |
| **Calico** | All nodes | — | CNI network plugin (pod networking) |
| **Longhorn** | Workers | — | Distributed block storage for K8s |
| **GitLab CE** | Worker 1 | `30080` | Self-hosted Git + CI/CD pipelines |
| **ArgoCD** | Worker 2 | `31253` | GitOps continuous delivery controller |
| **SonarQube** | Worker 2 | `30090` | Code quality & security analysis |
| **Prometheus** | Worker 2 | — | Metrics scraping & alerting |
| **Grafana** | Worker 2 | `30091` | Observability dashboards |

### Part 2 — Local / Alternative Stack

| Tool | Purpose |
|------|---------|
| **Semaphore UI** (Docker) | Open-source Ansible GUI — standalone alternative to Semaflow |
| **SQLite** | Semaphore's embedded database (zero external dependencies) |
| **sshpass** | Allows Semaphore bootstrap to push SSH keys via password auth |

---

## Project Structure

```text
Semaflow/
│
├── backend/                          # FastAPI Backend
│   ├── app/
│   │   ├── main.py                   # All API routes & endpoint definitions
│   │   ├── models.py                 # SQLAlchemy ORM models
│   │   └── services/
│   │       ├── ansible_service.py    # Subprocess Ansible execution
│   │       ├── job_manager.py        # Async job queue + live log streaming
│   │       ├── auth_service.py       # Authentication & session management
│   │       ├── state_service.py      # Cluster deployment state persistence
│   │       ├── health_service.py     # Component health check probes
│   │       ├── gitlab_service.py     # GitLab REST API integration
│   │       ├── argocd_service.py     # ArgoCD REST API integration
│   │       ├── insights_service.py   # Analytics & infrastructure metrics
│   │       └── inventory_service.py  # Dynamic Ansible inventory writer
│   ├── db/
│   │   └── init.sql                  # Database schema initialization
│   └── requirements.txt
│
├── frontend/                         # Streamlit Frontend
│   ├── app.py                        # Main runner & auth routing
│   ├── config.py                     # API client config & constants
│   ├── theme.py                      # Custom theming & CSS injection
│   └── page_modules/
│       ├── landing.py                # Login / landing page
│       ├── overview.py               # Cluster overview dashboard
│       ├── bootstrap.py              # Bootstrap & Kubernetes provisioning
│       ├── gitlab.py                 # GitLab management page
│       ├── argocd.py                 # ArgoCD management page
│       ├── sonarqube.py              # SonarQube management page
│       ├── longhorn.py               # Longhorn storage management
│       ├── monitoring.py             # Grafana/Prometheus monitoring
│       ├── cluster.py                # Cluster node management
│       ├── projects.py               # Projects & pipeline view
│       └── settings.py               # Platform settings
│
├── ansible-bootstrap/                # Phase 0: OS prep, SSH key setup
├── ansible-k8s/                      # Phase 1: Kubernetes + Containerd + Calico
├── ansible-longhorn/                 # Phase 2: Longhorn distributed storage
├── ansible-gitlab/                   # Phase 3: GitLab CE deployment
├── ansible-argocd/                   # Phase 4: ArgoCD GitOps controller
├── ansible-sonarqube/                # Phase 5: SonarQube code analysis
├── ansible-monitoring/               # Phase 6: kube-prometheus-stack
├── ansible-reset/                    # Utility: wipe & reset the cluster
│
├── Semaphore_Part/                   # Part 2: Fully self-contained Semaphore setup
│   │                                 # NOTE: playbook folders are intentional copies —
│   │                                 # site.yml files add Semaphore info/summary plays,
│   │                                 # and the bootstrap extends Phase 0+1 for password-
│   │                                 # based SSH key deployment (not needed in Part 1).
│   ├── ansible-bootstrap/            # Extended bootstrap: adds sshpass + SSH key push
│   ├── ansible-k8s/                  # site.yml extended with info + summary plays
│   ├── ansible-gitlab/               # site.yml extended with info + summary plays
│   ├── ansible-argocd/               # site.yml extended with info + summary plays
│   ├── ansible-longhorn/             # site.yml extended with info + summary plays
│   ├── ansible-monitoring/           # site.yml extended with info + summary plays
│   ├── ansible-sonarqube/            # site.yml extended with info + summary plays
│   ├── ansible-reset/
│   ├── inventory/
│   │   └── hosts.yml                 # Inventory for Semaphore runs
│   └── docker-compose.yaml           # Launches the Semaphore UI container
│
├── inventory/
│   └── hosts.yml                     # Main Ansible inventory (CloudStack IPs)
│
├── docker-compose.yml                # PostgreSQL + pgAdmin for the backend
├── pyproject.toml                    # Python project metadata & dependencies
└── uv.lock                           # Locked dependency tree (uv)
```

---

## Part 1 — Semaflow Platform

The **Semaflow Platform** is the primary custom-built solution: a web dashboard where administrators can deploy, monitor, and manage the entire Kubernetes infrastructure through a polished UI backed by a FastAPI engine.

### What it does

- **Cluster Bootstrap:** Automatically runs `ansible-bootstrap` + `ansible-k8s` playbooks to bring a 3-node cluster online from scratch.
- **One-click Deployments:** Deploy GitLab, ArgoCD, SonarQube, Longhorn, and the monitoring stack from the UI. The backend automatically targets the correct worker nodes.
- **Live Log Streaming:** Ansible output is streamed in real-time back to the browser so you can follow playbook execution without switching to a terminal.
- **Credential Discovery:** After deployment, Semaflow automatically extracts generated admin passwords and NodePort URLs for each service.
- **Health Monitoring:** Continuous component health checks to surface the status of all deployed services.
- **Project Management:** Browse and manage GitLab projects and CI/CD pipelines directly from the dashboard.

### Prerequisites

| Requirement | Version | Notes |
|-------------|---------|-------|
| Python | 3.12+ | Required for backend & frontend |
| `uv` | latest | Fast Python package manager |
| Docker & Docker Compose | latest | For PostgreSQL + pgAdmin |
| Ansible | 2.15+ | Installed in the virtual environment |
| SSH access | — | Key-based access to the 3 CloudStack VMs |

Install `uv` if you don't have it:
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Installation & Setup

**Step 1 — Clone the repository**
```bash
git clone <repository-url>
cd Semaflow
```

**Step 2 — Start the database**

Start PostgreSQL and pgAdmin using Docker Compose:
```bash
docker compose up -d
```

| Service | URL | Default Credentials |
|---------|-----|---------------------|
| PostgreSQL | `localhost:5433` | user: `semaflow` / pass: `semaflow_secret` |
| pgAdmin | `http://localhost:5050` | email: `admin@semaflow.dev` / pass: `admin_secret` |

**Step 3 — Install Python dependencies**
```bash
# uv reads uv.lock and installs everything for backend + frontend
uv sync
source .venv/bin/activate
```

**Step 4 — Configure your inventory**

Edit `inventory/hosts.yml` and replace the placeholder IPs with your actual CloudStack VM IPs:
```yaml
all:
  children:
    k8s_cluster:
      children:
        control_plane:
          hosts:
            controlplane:
              ansible_host: <YOUR_CONTROL_PLANE_IP>
        workers:
          hosts:
            worker1:
              ansible_host: <YOUR_WORKER1_IP>
            worker2:
              ansible_host: <YOUR_WORKER2_IP>
  vars:
    ansible_user: root
    ansible_ssh_private_key_file: ~/.ssh/id_rsa
    ansible_python_interpreter: /usr/bin/python3
```

### Running the Platform

Both the backend and frontend must be running simultaneously. Open **two terminals**:

**Terminal 1 — Start the FastAPI Backend**
```bash
source .venv/bin/activate
cd backend
uvicorn app.main:app --reload --port 8000
```
The API will be available at `http://localhost:8000`. Interactive docs at `http://localhost:8000/docs`.

**Terminal 2 — Start the Streamlit Frontend**
```bash
source .venv/bin/activate
streamlit run frontend/app.py --server.port 8501
```
The dashboard will open at `http://localhost:8501`.

### Using the Dashboard

1. **Login** — Authenticate via the landing page.
2. **Overview** — View the real-time status of all cluster components.
3. **Bootstrap** — Navigate to the **Bootstrap** tab and click **Run Bootstrap** to:
   - Verify SSH connectivity to all nodes
   - Set up SSH keys automatically
   - Gather system information
4. **Deploy Kubernetes** — From the **Cluster** page, trigger the `ansible-k8s` playbook to install Containerd, kubeadm, and Calico networking.
5. **Deploy Tools** — Use the sidebar to navigate to each tool (GitLab, ArgoCD, SonarQube, Longhorn, Monitoring) and deploy them individually with a single click.
6. **Credentials** — After deployment, the dashboard automatically surfaces the NodePort URLs and generated admin credentials for each service.

> **Tip:** Ansible logs stream live to the dashboard. You can watch the playbook execute line by line without opening a terminal.

---

## Part 2 — Semaphore Local Setup

The **Semaphore Part** (`Semaphore_Part/`) is a fully self-contained setup that lets you run all the same Ansible playbooks using **Semaphore UI** — an open-source Ansible web interface — launched locally via Docker. It works completely independently from the Semaflow platform and requires only Docker to get started.

### What is Semaphore?

Semaphore UI is an open-source Ansible UI that lets you:
- Run Ansible playbooks from a graphical interface
- Define inventories, repositories, and environment variables
- View detailed task logs and history
- Schedule recurring playbook runs

In this project, Semaphore runs locally via Docker with an **SQLite** database (no external database required).

### Prerequisites

| Requirement | Notes |
|-------------|-------|
| Docker & Docker Compose | Required to run the Semaphore container |
| Git | To provide the playbook repository to Semaphore |
| SSH key pair | `~/.ssh/id_rsa` — used by Semaphore to connect to VMs |

### Installation & Setup

**Step 1 — Navigate to the Semaphore directory**
```bash
cd Semaphore_Part
```

**Step 2 — Start the Semaphore container**
```bash
docker compose up -d
```

The `docker-compose.yaml` launches:
- **Semaphore UI** on port **`3001`** → `http://localhost:3001`
- **SQLite database** stored in a Docker volume (`semaphore_test_data`)
- The entire `Semaphore_Part/` directory is mounted inside the container at `/opt/semaflow` so Semaphore can access the playbooks directly.

**Step 3 — Verify the container is running**
```bash
docker compose ps
```
You should see `semaphore_test` in the `Up` state.

**Step 4 — Open the Semaphore UI**

Navigate to `http://localhost:3001` in your browser.

Default login credentials:

| Field | Value |
|-------|-------|
| **Username** | `admin` |
| **Password** | `admin` |

### Configuring Semaphore

Once logged in, follow these steps to configure Semaphore to run your playbooks:

#### 1. Create a New Project

- Click **+ New Project**
- Give it a name (e.g., `Semaflow Infrastructure`)
- Click **Create**

#### 2. Add a Key Store (SSH Key)

Semaphore needs your SSH private key to connect to the VMs.

- Go to **Key Store** in the left sidebar
- Click **+ Add Key**
- Choose **SSH Key**
- Give it a name (e.g., `Cluster SSH Key`)
- Paste the contents of `~/.ssh/id_rsa` (your private key)
- Click **Save**

#### 3. Add the Repository

- Go to **Repositories** in the left sidebar
- Click **+ Add Repository**
- Fill in:
  - **Name:** `Semaflow Playbooks`
  - **URL:** `/opt/semaflow` (local path inside the container — already mounted)
  - **Branch:** `main` (or your branch)
  - **Access Key:** Select **None** (local path, no auth needed)
- Click **Save**

#### 4. Add the Inventory

The inventory tells Semaphore which servers to target.

- Go to **Inventory** in the left sidebar
- Click **+ Add Inventory**
- Choose **File**
- Fill in:
  - **Name:** `Cluster Inventory`
  - **SSH Key:** Select the key you created in step 2
  - **Path:** `inventory/hosts.yml`
- Click **Save**

> **Important for Semaphore Bootstrap:** The `Semaphore_Part/ansible-bootstrap/site.yml` has an extended Phase 0 and Phase 1 that automatically deploy SSH keys to the VMs using password authentication. You must add `ansible_password` to your `Semaphore_Part/inventory/hosts.yml` before running the bootstrap.
>
> **Option 1 — Same password for all VMs:** Add `ansible_password` under the global `vars` block:
> ```yaml
> all:
>   vars:
>     ansible_user: root
>     ansible_password: "your_vm_password_here"
>     ansible_ssh_private_key_file: ~/.ssh/id_rsa
>     ansible_python_interpreter: /usr/bin/python3
> ```
>
> **Option 2 — Different password per VM:** Add `ansible_password` inline under each host:
> ```yaml
> all:
>   children:
>     k8s_cluster:
>       children:
>         control_plane:
>           hosts:
>             controlplane:
>               ansible_host: 10.110.188.142
>               ansible_password: "controlplane_password"
>         workers:
>           hosts:
>             worker1:
>               ansible_host: 10.110.188.143
>               ansible_password: "worker1_password"
>             worker2:
>               ansible_host: 10.110.188.145
>               ansible_password: "worker2_password"
>   vars:
>     ansible_user: root
>     ansible_ssh_private_key_file: ~/.ssh/id_rsa
>     ansible_python_interpreter: /usr/bin/python3
> ```

#### 5. Add Environment Variables (Optional)

If your playbooks need extra variables:

- Go to **Environment** in the left sidebar
- Click **+ Add Environment**
- Define any key-value pairs your playbooks expect

### Running Playbooks from Semaphore

#### Create Task Templates

Each playbook you want to run needs a **Task Template**:

- Go to **Task Templates** in the left sidebar
- Click **+ Add Template**
- Fill in:

| Field | Example Value |
|-------|--------------|
| **Name** | `Bootstrap Cluster` |
| **Playbook** | `ansible-bootstrap/site.yml` |
| **Inventory** | `Cluster Inventory` |
| **Repository** | `Semaflow Playbooks` |
| **Environment** | *(select if needed)* |

- Click **Save**

#### Recommended Task Templates

Create one template per playbook, in this order:

| # | Template Name | Playbook Path | Description |
|---|---------------|--------------|-------------|
| 1 | `Bootstrap` | `ansible-bootstrap/site.yml` | SSH setup + connectivity checks |
| 2 | `Kubernetes` | `ansible-k8s/site.yml` | Install K8s, Containerd, Calico |
| 3 | `Longhorn` | `ansible-longhorn/site.yml` | Deploy Longhorn storage |
| 4 | `GitLab` | `ansible-gitlab/site.yml` | Deploy GitLab CE on Worker 1 |
| 5 | `ArgoCD` | `ansible-argocd/site.yml` | Deploy ArgoCD on Worker 2 |
| 6 | `SonarQube` | `ansible-sonarqube/site.yml` | Deploy SonarQube on Worker 2 |
| 7 | `Monitoring` | `ansible-monitoring/site.yml` | Deploy Prometheus + Grafana |
| ! | `Reset Cluster` | `ansible-reset/site.yml` | Wipe and reset everything — **destructive** |

#### Run a Task

1. Go to **Task Templates**
2. Click the **Run** button next to the template you want
3. Optionally override variables for this specific run
4. Click **Run**
5. Watch the live log output in the **Task** view

### Workflows

Workflows let you chain multiple Task Templates together into a sequential pipeline, so you can automate the full cluster setup with a single click.

#### Create a Workflow

- Go to **Workflows** in the left sidebar
- Click **+ New Workflow** and give it a meaningful name (e.g. `Full Cluster Setup`)
- In the workflow editor, drag a **Task node** onto the canvas
- Select the desired **Task Template** from the dropdown on that node
- Repeat for each step of your pipeline — drag additional **Task node**, assign their templates, and **link them** by connecting the output of one node to the input of the next
- Once all nodes are connected in the correct order, click **Run** to execute the entire workflow

> **Tip:** Follow the same order as the [Recommended Task Templates](#recommended-task-templates) table above to ensure dependencies are respected during a full cluster provisioning run.

---

#### Stop Semaphore

```bash
# Stop without removing data
docker compose down

# Stop and remove all stored data (task history, config)
docker compose down -v
```

---

## Ansible Automation Engine

Both parts of the project rely on the same modular Ansible structure. Each tool has its own dedicated directory so components can be deployed, scaled, or debugged completely independently.

### Playbook Execution Order

For a full cluster setup from scratch, run playbooks in this order:

| # | Playbook | What it does |
|---|----------|-------------|
| 1 | `ansible-bootstrap` | SSH keys, connectivity verification, system info |
| 2 | `ansible-k8s` | Kubernetes (kubeadm), Containerd, Calico CNI |
| 3 | `ansible-longhorn` | Longhorn distributed storage (requires Worker disks) |
| 4 | `ansible-gitlab` | GitLab CE (deployed to Worker 1) |
| 5 | `ansible-argocd` | ArgoCD GitOps controller (Worker 2) |
| 6 | `ansible-sonarqube` | SonarQube Community Edition (Worker 2) |
| 7 | `ansible-monitoring` | kube-prometheus-stack: Prometheus + Grafana (Worker 2) |

### Bootstrap Phases

The extended bootstrap (`Semaphore_Part/ansible-bootstrap/site.yml`) runs 5 phases to work correctly from Semaphore:

| Phase | Name | Description |
|-------|------|-------------|
| **0** | Prerequisites | Checks/installs `sshpass` on the controller, reads SSH public key |
| **1** | SSH Key Deployment | Uses password auth to push SSH keys to all VMs for future keyless access |
| **2** | Local SSH Setup | Generates key pair on controller, scans and trusts host keys |
| **3** | Connectivity Verification | Pings all nodes using key-based auth to confirm setup |
| **4** | System Info Gathering | Collects OS, CPU, memory, and disk info from all nodes |

---

## SonarQube — GitLab Integration

After deploying both SonarQube and GitLab, integrate them for automatic code quality analysis on every push:

### Step 1 — Generate a SonarQube Token

1. Log into SonarQube at `http://<CONTROL_PLANE_IP>:30090`
2. Go to **My Account → Security → Generate Tokens**
3. Enter a name (e.g., `SONAR_TOKEN`), choose an expiration, click **Generate**
4. **Copy the token immediately** — it is shown only once

### Step 2 — Add the Token to GitLab

1. In GitLab, go to your **Project → Settings → CI/CD → Variables**
2. Click **Add variable** and configure:

| Field | Value |
|-------|-------|
| **Key** | `SONAR_TOKEN` |
| **Value** | The token from Step 1 |
| **Type** | Variable |
| **Mask variable** | Enabled |

3. Also add a `SONAR_HOST_URL` variable: `http://<CONTROL_PLANE_IP>:30090`

### Step 3 — Configure `.gitlab-ci.yml`

Add this stage to your project's `.gitlab-ci.yml`:

```yaml
sonarqube-check:
  stage: test
  image: sonarsource/sonar-scanner-cli:latest
  variables:
    SONAR_USER_HOME: "${CI_PROJECT_DIR}/.sonar"
  script:
    - sonar-scanner -Dsonar.host.url=$SONAR_HOST_URL -Dsonar.token=$SONAR_TOKEN
  only:
    - main
    - merge_requests
```

Every pipeline run will now automatically push code analysis results to SonarQube.

---

## Quick Reference

| Service | URL | Default Credentials |
|---------|-----|---------------------|
| **Semaflow Dashboard** | `http://localhost:8501` | Configured at first run |
| **FastAPI Docs** | `http://localhost:8000/docs` | — |
| **pgAdmin** | `http://localhost:5050` | `admin@semaflow.dev` / `admin_secret` |
| **Semaphore UI** | `http://localhost:3001` | `admin` / `admin` |
| **GitLab** (deployed) | `http://<CP_IP>:30080` | `root` / auto-generated |
| **ArgoCD** (deployed) | `http://<CP_IP>:31253` | `admin` / auto-generated |
| **SonarQube** (deployed) | `http://<CP_IP>:30090` | `admin` / `admin` |
| **Grafana** (deployed) | `http://<CP_IP>:30091` | `admin` / auto-generated |

---

## Conclusion

This project successfully establishes a robust, highly-available Kubernetes infrastructure foundation coupled with a complete, fully-automated DevOps lifecycle stack. By providing dual interfaces—a custom-built **Semaflow Platform** for comprehensive, integrated management, and a standalone **Semaphore UI** for independent Ansible playbook execution—this solution bridges the gap between infrastructure deployment and operational oversight.

The automated provisioning of critical services like GitLab, ArgoCD, SonarQube, and monitoring components ensures that engineering teams can rapidly onboard, securely deploy, and continuously monitor applications without the overhead of manual cluster configuration. Ultimately, this orchestrator delivers a scalable, resilient, and developer-friendly environment tailored for modern data engineering and semantics workflows.

---

*Developed by Ons Mhiri and Ahmad Chakcha — Data Engineering & Semantics Unit.*
