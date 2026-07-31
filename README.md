<div align="center">
  <img src="Images/platform.png" width="150" height="150" alt="Semaflow Logo" />
  <h1>Semaflow Platform</h1>
  <p><strong>Seamlessly Orchestrate Your Engineering Operations</strong></p>
  <p><em>The ultimate technical operations platform designed for the Data Engineering & Semantics Unit.</em></p>
</div>

---

## Table of Contents
1. [Overview & Vision](#-overview--vision)
2. [Platform Architecture](#-platform-architecture)
3. [Technology Stack](#-technology-stack)
4. [Infrastructure & CloudStack Topology](#-infrastructure--cloudstack-topology)
5. [Project Structure & Organization](#-project-structure--organization)
6. [Ansible Automation Engine](#-ansible-automation-engine)
7. [Detailed Installation & Setup](#-detailed-installation--setup)
8. [Operational Guide](#-operational-guide)

---

## Overview & Vision
**Semaflow** is a comprehensive, full-stack internal operations dashboard and infrastructure orchestrator. 

Rather than forcing engineers to jump between multiple CLI tools and cloud consoles, Semaflow provides a **single unified pane of glass**. It abstracts away the complexity of provisioning, configuring, and monitoring a production-grade DevOps lifecycle stack on a Kubernetes foundation.

Through Semaflow, administrators can instantly bootstrap core services—such as CI/CD pipelines, code quality analyzers, GitOps controllers, and observability metrics—directly into their infrastructure with the click of a button.

---

## 🏗 Platform Architecture
Semaflow is built using a modern, decoupled architecture designed for high extensibility and security.

### 1. Frontend Layer (Streamlit)
The user interface is built entirely in **Streamlit** (Python). 
- **Dynamic Routing:** A custom page module system handles navigation between Overview, Bootstrap, Kubernetes, GitLab, ArgoCD, SonarQube, Longhorn, and Monitoring pages.
- **State Management:** Secure session state management ensures users remain authenticated across interactions.

### 2. Backend API Layer (FastAPI)
The core engine of Semaflow is driven by a high-performance **FastAPI** server, backed by a **PostgreSQL** database.
- **RESTful Endpoints:** Provides structured JSON endpoints for the frontend to consume (e.g., fetching cluster status, retrieving active projects, getting component health).
- **Asynchronous Task Execution:** Driven by the `AnsibleService` and `JobManager`, the backend spawns background subprocesses to securely execute local Ansible playbooks, allowing live log streaming back to the frontend without blocking the API.
- **Persistent Storage:** Relies on PostgreSQL (deployed via Docker Compose) to store state, users, and project configurations securely.

### 3. Automation Layer (Ansible)
Semaflow relies on **Ansible** as an idempotent automation engine to configure the Kubernetes cluster and deploy the applications.
- **Modular Playbooks:** Instead of a monolith, every DevOps tool has its own dedicated Ansible directory (`ansible-gitlab`, `ansible-argocd`, `ansible-longhorn`, etc.).

---

## 🛠 Technology Stack
Semaflow deploys and manages the following enterprise tools:
* **Kubernetes (K8s):** The foundational container orchestration platform.
* **Longhorn:** Highly available, distributed block storage for stateful Kubernetes workloads.
* **GitLab CE:** Self-hosted Git repository management and CI/CD pipelines.
* **ArgoCD:** Declarative, GitOps continuous delivery tool for Kubernetes.
* **SonarQube:** Continuous inspection of code quality and security vulnerability detection.
* **Grafana & Prometheus:** Deep observability and metric scraping.

* **PostgreSQL:** Primary relational database for the FastAPI backend, easily spun up via Docker Compose alongside pgAdmin.

---

## ☁ Infrastructure & CloudStack Topology
The physical virtual machine infrastructure backing Semaflow is provisioned via **Apache CloudStack**. 

To balance the resource-heavy requirements of the DevOps stack, the cluster is divided into a 3-node topology with strict workload affinities:

| Node | Role | Specifications | Dedicated Workloads |
| :--- | :--- | :--- | :--- |
| **Node 1** | Control Plane (`cp`) | 8 vCPU / 10 GB RAM | Core Kubernetes API, etcd, scheduler. |
| **Node 2** | Worker 1 (`wr1`) | 8 vCPU / 16 GB RAM | **GitLab CE** (requires high memory for runners and postgres). |
| **Node 3** | Worker 2 (`wr2`) | 8 vCPU / 13 GB RAM | **SonarQube**, **ArgoCD**, **Grafana**, **Prometheus**, and **Longhorn** storage engine. |

*(Note: While the production environment runs on Apache CloudStack, the repository also includes a `Vagrantfile` and `docker-compose.yml` strictly for local testing and development.)*

---

## Project Structure & Organization
The repository is strictly organized to separate concerns between the UI, the API, and individual infrastructure components.

```text
Internship-Devops/
│
├── backend/                       # Core API Engine (FastAPI)
│   ├── app/
│   │   ├── main.py                # API routing and component orchestration
│   │   └── services/              # Ansible, Job, Auth, and State services
│   └── requirements.txt
│
├── frontend/                      # User Interface Dashboard (Streamlit)
│   ├── app.py                     # Main application runner & auth routing
│   └── page_modules/              # Individual dashboard views (landing, overview, etc.)
│
├── ansible-bootstrap/             # Ansible playbooks for base OS & SSH setup
├── ansible-k8s/                   # Ansible playbooks to provision Kubernetes (Containerd/Calico)
├── ansible-longhorn/              # Ansible playbooks for Longhorn distributed storage
├── ansible-gitlab/                # Ansible playbooks for GitLab CE
├── ansible-argocd/                # Ansible playbooks for ArgoCD GitOps
├── ansible-sonarqube/             # Ansible playbooks for SonarQube
├── ansible-monitoring/            # Ansible playbooks for kube-prometheus-stack
├── ansible-reset/                 # Ansible playbooks to wipe and reset the cluster
│
├── inventory/                     # Target environments
│   └── hosts.yml                  # Ansible hosts configuration matching the CloudStack topology
│
├── docker-compose.yml             # Spins up the backend PostgreSQL database and pgAdmin
└── run_bootstrap.sh               # Helper script to manually initialize SSH & base OS
```

---

## ⚙ Ansible Automation Engine
Ansible is the backbone of Semaflow's deployment capabilities.

### Modular Workflows
By separating playbooks into dedicated directories (`ansible-k8s`, `ansible-gitlab`), Semaflow ensures that each component can be deployed, scaled, or debugged completely independently of the others. The backend's `AnsibleService` orchestrates these playbooks sequentially during the cluster bootstrap phase or individually when users deploy tools from the dashboard.

---

## Detailed Installation & Setup

### Prerequisites
- **Python:** Version 3.12 or higher
- **Package Manager:** `uv` (Fast Python package installer and resolver)
- **Infrastructure:** The 3 CloudStack VMs must be provisioned and accessible via SSH.
- **Ansible:** Installed locally (`pip install ansible`)

### Step 1: Database Setup
Before running the backend, initialize the PostgreSQL database and pgAdmin using Docker Compose:
```bash
docker compose up -d
```
*The database will run on port `5433` and pgAdmin on `http://localhost:5050`.*

### Step 2: Environment Preparation
Create a Python virtual environment and install all dependencies using `uv`:
```bash
# This will read uv.lock and instantly install backend & frontend dependencies
uv sync
source .venv/bin/activate
```

### Step 3: Start the FastAPI Backend
The backend must be running for the frontend to trigger deployments.
```bash
cd backend
source ../.venv/bin/activate
uvicorn app.main:app --reload --port 8000
```

### Step 4: Start the Streamlit Frontend
In a separate terminal, activate the virtual environment and start the UI:
```bash
source .venv/bin/activate
streamlit run frontend/app.py --server.port 8501
```

---

## 🖥 Operational Guide

Once both servers are running, navigate to `http://localhost:8501` in your browser.

1. **Authentication:** Sign in via the secure auth portal.
2. **Bootstrap Phase:** Navigate to the **Bootstrap** tab on the sidebar. Semaflow will sequentially execute the `ansible-bootstrap` and `ansible-k8s` playbooks to bring your 3-node CloudStack cluster online.
3. **Tool Deployments:** From the dashboard, deploy Longhorn, GitLab, ArgoCD, SonarQube, and Monitoring with a single click. The backend automatically targets the correct nodes (e.g., routing GitLab to Worker 1, and SonarQube to Worker 2) and streams live Ansible logs back to your browser.
4. **Accessing Components:** Once deployed, Semaflow automatically extracts NodePorts and dynamically generated administrator credentials for each component, presenting them to you in the dashboard.

---
 
## 🔗 SonarQube ↔ GitLab Integration
 
When both GitLab and SonarQube are deployed, Semaflow's `ansible-gitlab` playbook automatically generates a SonarQube user token and registers it in GitLab's CI/CD variables (`SONAR_TOKEN` and `SONAR_HOST_URL`), so pipelines can run code analysis out of the box.
 
### ⚠️ Manual step — create and register the token yourself
 
If the automated integration fails, is skipped (`ignore_errors: yes` is used throughout the role, so failures are silent), or you're integrating SonarQube with a project/group that isn't covered by the global variable, you must create and register the token manually:
 
1. **Create the SonarQube token**
   * Log in to SonarQube (`http://<CONTROL_PLANE_IP>:30090`).
   * Go to **My Account → Security → Generate Tokens**.
   * Give it a name (e.g. `gitlab-pipeline-token`), choose an expiration, and click **Generate**.
   * Copy the token value immediately — it is shown only once.
2. **Add it to GitLab as `SONAR_TOKEN`**
   * In GitLab, go to your **Project → Settings → CI/CD → Variables** (or **Admin Area → Settings → CI/CD** for a global/instance-wide variable, as Semaflow does).
   * Click **Add variable**.
   * Set:
      * **Key:** `SONAR_TOKEN`
      * **Value:** the token you just generated
      * **Type:** Variable
      * **Protect variable:** optional, based on your branch protection policy
      * **Mask variable:** ✅ enabled (required for GitLab to accept it, since it contains no whitespace and is long enough)
   * Save.
   * Also make sure a `SONAR_HOST_URL` variable exists, pointing at your SonarQube instance (e.g. `http://<CONTROL_PLANE_IP>:30090`), if it isn't already set.
3. **Reference it in your `.gitlab-ci.yml`**
```yaml
sonarqube-check:
  stage: test
  image: sonarsource/sonar-scanner-cli:latest
  variables:
    SONAR_USER_HOME: "${CI_PROJECT_DIR}/.sonar"
  script:
    - sonar-scanner -Dsonar.host.url=$SONAR_HOST_URL -Dsonar.token=$SONAR_TOKEN
```
 
Once the variable is set, any pipeline in scope (project-level or instance-wide, depending on where you added it) will pick up `$SONAR_TOKEN` automatically without exposing it in logs or the repository.
 
---
*Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
