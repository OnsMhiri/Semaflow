<div align="center">
  <h2>Semaflow: Backend API Engine</h2>
</div>

## Component Overview
The **Semaflow Backend** is the central nervous system of the platform. Built on top of **FastAPI**, it serves as the control plane that the Streamlit frontend interacts with. 

Instead of directly exposing infrastructure credentials to the UI, this backend securely handles authentication, tracks deployment states in PostgreSQL, and safely orchestrates Ansible playbooks via background threads.

---

The **Semaflow Backend** is a FastAPI-based REST API that serves as the control plane for the Semaflow DevOps automation platform. It orchestrates Ansible playbook executions, manages platform component state, handles user authentication, integrates with GitLab and ArgoCD APIs, and provides real-time job logging — all with per-user multi-tenancy isolation.

---

## Table of Contents

- [Features](#-features)
- [Project Structure](#-project-structure)
- [Core Concepts](#-core-concepts)
- [API Endpoints](#-api-endpoints)
- [Services Overview](#-services-overview)
- [Installation & Running](#-installation--running)
- [Database](#-database)
- [Multi-Tenancy](#-multi-tenancy)
- [Job & Workflow System](#-job--workflow-system)
- [Testing](#-testing)
- [API Reference](#-api-reference)

---

## Features

- ** Ansible Orchestration** — Execute Ansible playbooks in background threads with real-time log streaming
- ** Job & Workflow Management** — Track individual jobs and sequential multi-step workflows
- ** Component State Persistence** — Track deployment status of each platform component (deployed, running, failed, remaining)
- ** Multi-Tenancy** — Full per-user isolation of projects, components, and jobs
- ** Authentication** — User login/signup with PostgreSQL-backed credential storage
- ** GitLab Integration** — Pipeline fetching, branch protection, repository search via GitLab API
- ** ArgoCD Integration** — Application configuration management and deployment trigger
- ** Live Job Logs** — Pollable log streaming with offset-based partial reads
- ** Health Verification** — SSH-based remote health checks for Kubernetes, Longhorn, ArgoCD, SonarQube, and Monitoring
- ** Insights** — Component-specific data retrieval via SSH (Longhorn volumes, ArgoCD apps, etc.)
- ** Project Pipeline Management** — CRUD for projects with auto-issue generation on stage failure
- ** Credentials Retrieval** — Auto-discovered URLs, passwords, and tokens for deployed components

---

## Project Structure

```
backend/
├── README.md                        # This file
├── requirements.txt                 # Python dependencies (pip)
├── __init__.py
│
├── app/
│   ├── __init__.py
│   ├── main.py                      # FastAPI app — all route definitions
│   ├── models.py                    # Pydantic models (request/response schemas)
│   │
│   └── services/
│       ├── __init__.py
│       ├── ansible_service.py       # Ansible playbook execution orchestration
│       ├── job_manager.py           # Background job & workflow lifecycle management
│       ├── state_service.py         # Platform component state persistence (JSON + DB)
│       ├── inventory_service.py     # Ansible inventory file read/write
│       ├── health_service.py        # Remote health checks via SSH
│       ├── insights_service.py      # Component-specific data retrieval via SSH
│       ├── argocd_service.py        # ArgoCD app configuration management
│       ├── gitlab_service.py        # GitLab API client (PAT, pipelines, branches)
│       └── auth_service.py          # User authentication (login, signup, password hashing)
│
├── db/
│   └── init.sql                     # PostgreSQL schema (users table)
│
├── data/
│   ├── state.json                   # Persistent component state (survives restarts)
│   ├── state.json.backup            # Automatic backup of state
│   └── job_logs/                    # Job log files written to disk
│
└── tests/
    ├── test_main.py                 # API endpoint tests
    └── test_multi_tenancy.py        # Multi-tenancy isolation tests
```

---

## Core Concepts

### Job
A **Job** represents a single execution of an `ansible-playbook` command in a specific Ansible directory (e.g., `ansible-gitlab`, `ansible-k8s`). Jobs are executed in background threads and follow this lifecycle:

```
queued → running → success | failed
```

Key properties:
- **ID** — UUID string for tracking
- **Component** — Which platform component is being deployed
- **Folder** — The Ansible directory path
- **Logs** — Accumulated stdout+stderr lines (also written to disk)
- **Return Code** — Exit code from the playbook process
- **Timestamps** — `started_at`, `finished_at`

### Workflow
A **Workflow** is a sequential chain of jobs (e.g., `bootstrap → preflight → k8s`). Workflows stop at the first failed job and provide step-by-step progress tracking.

### Component State
Each platform component (Kubernetes, GitLab, ArgoCD, etc.) has a persistent state:
- `remaining` — Not yet deployed
- `running` — Deployment in progress
- `deployed` — Successfully deployed
- `failed` — Deployment failed

States are persisted in `data/state.json` and survive backend restarts.

### Project / Pipeline
A **Project** represents a tracked GitLab repository with:
- Repository URL and branch
- Pipeline stages (build, test, deploy)
- Auto-generated issues when stages fail (with remediation suggestions)
- Branch protection status (synced with GitLab)
- Optional ArgoCD deployment configuration

---

## API Endpoints

### General
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | API banner + detected repository root |
| `GET` | `/health` | Basic health check |
| `GET` | `/system/ansible` | Ansible version and installation info |

### Authentication
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/auth/login` | Authenticate user, return session info |
| `POST` | `/auth/signup` | Create new user account |

### Inventory (Cluster Configuration)
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/inventory` | Get current Ansible inventory (raw YAML + parsed) |
| `POST` | `/inventory` | Generate/overwrite inventory from structured form |
| `POST` | `/inventory/node-assignment` | Assign a component to a specific worker node |

### Cluster Creation Workflow
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/cluster/create` | Start workflow (bootstrap → preflight → k8s) |
| `GET` | `/workflows/{workflow_id}` | Get workflow status + job list |
| `GET` | `/cluster/verify` | SSH health check (containerd, Calico) |
| `GET` | `/cluster/nodes` | Kubernetes node list with resource usage |

### Component Deployment
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/deploy/{component}` | Deploy a component (bootstrap, k8s, gitlab, argocd, longhorn, sonarqube, monitoring, reset) |
| `POST` | `/deploy/reset` | Reset all components for a user |

### Job Tracking (Live Logs)
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/jobs` | List jobs (filterable by component and owner) |
| `GET` | `/jobs/{job_id}` | Get full job detail with all logs |
| `GET` | `/jobs/{job_id}/logs` | Get logs from offset (for lightweight polling) |

### Platform Status
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/platform/status` | Deployed vs remaining components summary |
| `GET` | `/components` | Detailed state of all components |
| `GET` | `/components/{name}` | State of a specific component |

### Health Gates & Verification
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health/gates` | Health gate unlock status |
| `GET` | `/health/{component}` | Run health check for a component |
| `POST` | `/health/{component}/verify` | Run and persist health verification |

### Projects & Pipelines
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/projects` | List projects (filterable by owner) |
| `POST` | `/projects` | Create a new project |
| `GET` | `/projects/{project_id}` | Get project detail (pipeline + issues) |
| `PATCH` | `/projects/{project_id}/stages/{stage_name}` | Update stage status (auto-generates issues on failure) |
| `POST` | `/projects/{project_id}/deploy` | Deploy project to Kubernetes via ArgoCD |
| `GET` | `/projects/{project_id}/url` | Get live NodePort URL for deployed app |

### GitLab Integration
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/projects/{project_id}/gitlab-pipelines` | Fetch latest GitLab pipeline jobs |
| `GET` | `/gitlab/branches` | Fetch branches for a repository URL |
| `POST` | `/projects/{project_id}/protect-branch` | Toggle branch protection |
| `GET` | `/projects/{project_id}/verify-branch-protection` | Verify actual GitLab protection status |

### Credentials
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/credentials/{component}` | Auto-discovered URL, username, password, token |

### Insights
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/insights/{component}` | Component-specific data (volumes, apps, projects, etc.) |

### ArgoCD
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/argocd/apps` | List all ArgoCD app configurations |
| `GET` | `/argocd/apps/{app_name}` | Get specific app configuration |

---

## 🏗 Services Overview

### `ansible_service.py`
Core orchestration service that:
- Resolves the correct Ansible directory for each component
- Constructs and executes `ansible-playbook` commands in background threads
- Captures stdout/stderr line-by-line for real-time log streaming
- Supports custom extra arguments (e.g., `-e` vars for ArgoCD deployment)
- Triggers `on_done` callbacks when playbooks complete

### `job_manager.py`
Manages the lifecycle of all background jobs and workflows:
- **Job creation** — UUID generation, status tracking, log accumulation
- **Workflow orchestration** — Sequential job execution with failure rollback
- **Log persistence** — Writes logs to `data/job_logs/{job_id}.log`
- **Thread safety** — Uses locks for concurrent access
- **Cleanup** — Automatic removal of completed jobs after configurable TTL

### `state_service.py`
Persistent state management for platform components:
- **JSON persistence** — Reads/writes `data/state.json`
- **Component tracking** — Status, last job ID, timestamps, verification state
- **Per-user isolation** — All state is scoped by `owner` field
- **Gate management** — Health gate unlock/verify tracking
- **Project CRUD** — Full project lifecycle with pipeline and issue management
- **Branch protection** — Syncs protection status with GitLab

### `inventory_service.py`
Manages the Ansible inventory file (`inventory/hosts.yml`):
- **Read** — Parses YAML into structured Python dicts
- **Write** — Generates YAML from structured form data
- **Validation** — Ensures required fields (control-plane, workers, SSH config)
- **Tool assignment** — Maps platform tools to specific worker nodes

### `health_service.py`
Remote health verification via SSH to the control-plane node:
- **K8s health** — Checks containerd service and Calico pod status
- **Longhorn health** — Verifies Longhorn manager and UI pods
- **ArgoCD health** — Checks ArgoCD server and Dex pods
- **SonarQube health** — Verifies SonarQube pod readiness
- **Monitoring health** — Checks Prometheus and Grafana pod status

### `insights_service.py`
Retrieves component-specific data via SSH:
- **Longhorn** — Volume list, node disk status, replica counts
- **ArgoCD** — Application list, sync status, health
- **SonarQube** — Project list, quality gate status
- **GitLab** — Project list, pipeline counts
- **Monitoring** — Alertmanager status, configured alert rules

### `argocd_service.py`
Manages ArgoCD application configurations:
- **App config CRUD** — Create, read, list, delete app configurations
- **K8s manifest generation** — Generates Deployment, Service, and Ingress YAML
- **Deployment vars** — Generates Ansible extra vars for the ArgoCD playbook
- **JSON persistence** — Stores app configs in `data/argocd_apps.json`

### `gitlab_service.py`
GitLab API integration:
- **PAT management** — Reads PAT from `/tmp/gitlab_pat_token.txt`
- **Host resolution** — Resolves GitLab host from Ansible inventory
- **Pipeline fetching** — Gets latest pipeline and job status
- **Branch management** — Lists branches, protects/unprotects branches
- **Project search** — Finds GitLab projects by repository name

### `auth_service.py`
User authentication:
- **Password hashing** — Uses bcrypt for secure password storage
- **Login** — Validates credentials against PostgreSQL
- **Signup** — Creates new users with validation (duplicate check)
- **PostgreSQL** — All user data stored in the `users` table

---

## Installation & Running

### Prerequisites
- Python 3.11+
- PostgreSQL 16 (via docker-compose or standalone)
- Ansible installed on the host machine
- SSH access to target VMs (for deployment and health checks)

### 1. Start the Database

```bash
# From the project root
docker compose up -d
# PostgreSQL on port 5433, pgAdmin on port 5050
```

### 2. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

Or using uv:

```bash
cd backend
uv pip install -r requirements.txt
```

### 3. Run the Backend

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API is now available at **`http://localhost:8000`** with auto-generated interactive docs at **`http://localhost:8000/docs`**

---

## 🗄 Database

### PostgreSQL Schema (`db/init.sql`)

The database is used exclusively for user authentication:

```sql
CREATE TABLE IF NOT EXISTS users (
    id          SERIAL PRIMARY KEY,
    username    VARCHAR(100) UNIQUE NOT NULL,
    email       VARCHAR(255) UNIQUE NOT NULL,
    full_name   VARCHAR(255) NOT NULL,
    password    VARCHAR(255) NOT NULL,  -- bcrypt hash
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Connection
- **Host:** `localhost:5433` (via docker-compose)
- **Database:** `semaflow_db`
- **User:** `semaflow`
- **Password:** `semaflow_secret`

Configured via environment variables:
- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST`, `POSTGRES_PORT`

---

## Multi-Tenancy

The backend implements per-user isolation at multiple levels:

### Component State
- Every component state record includes an `owner` field
- All `/components` and `/platform/status` endpoints require an `owner` query parameter
- Users only see their own component states

### Projects
- Projects are created with an `owner` field
- `GET /projects?owner=username` filters by owner
- Users only see and manage their own projects

### Jobs
- Jobs are associated with components, which are owned by users
- `GET /jobs?owner=username` filters jobs to those belonging to the user's components

### Authentication
- Login/signup required for all operations
- Session-based authentication with bcrypt password hashing

---

## ⚙ Job & Workflow System

### Job Lifecycle

```
1. Client calls POST /deploy/{component}
2. Backend creates a Job (status: queued)
3. Job is added to the execution queue
4. Worker thread picks up the job (status: running)
5. ansible-playbook executes, logs are captured line-by-line
6. On completion: status → success or failed
7. on_done callback updates component state
8. Client polls GET /jobs/{id}/logs?offset=N for live logs
```

### Workflow Lifecycle

```
1. Client calls POST /cluster/create with workflow steps
2. Backend creates a Workflow with sequential job IDs
3. Jobs execute one at a time
4. If a job fails, the workflow stops (status: failed)
5. If all jobs succeed, the workflow completes (status: success)
6. Client polls GET /workflows/{id} for step-by-step progress
```

### Log Streaming
- Logs are accumulated in memory and written to disk (`data/job_logs/{job_id}.log`)
- Clients can poll with an `offset` parameter to get only new lines
- This enables lightweight polling every 1-2 seconds without re-downloading the entire log

---

## Testing

```bash
# Run all tests
cd backend
uv run pytest tests/ -v

# Run specific test file
uv run pytest tests/test_multi_tenancy.py -v

# Run with coverage
uv run pytest tests/ -v --cov=app
```

### Test Coverage
- **`test_main.py`** — API endpoint functionality tests
- **`test_multi_tenancy.py`** — Multi-tenancy isolation tests (verifies users cannot access each other's data)

---

## API Reference

Full interactive API documentation is auto-generated by FastAPI and available at:

- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`

### Request/Response Examples

#### Create a Project
```json
POST /projects
{
    "name": "my-app",
    "repo_url": "http://gitlab.example.com/root/my-app.git",
    "branch": "main",
    "protect_branch": true,
    "owner": "jane",
    "deployment": {
        "enabled": true,
        "namespace": "default",
        "port": 8000,
        "target_port": 5000,
        "replicas": 2
    }
}
```

#### Deploy a Component
```json
POST /deploy/gitlab?owner=jane
{
    "id": "abc123",
    "component": "gitlab",
    "status": "queued",
    "folder": "ansible-gitlab",
    "line_count": 0
}
```

#### Poll Job Logs
```
GET /jobs/abc123/logs?offset=42
{
    "job_id": "abc123",
    "status": "running",
    "offset": 42,
    "lines": ["TASK [gitlab_ce : Install GitLab] ****", "ok: [worker1]"],
    "total_lines": 44
}
```

---

## Security Notes

- Passwords are hashed with bcrypt before storage
- CORS is open (`allow_origins=["*"]`) for local development — restrict in production
- GitLab PAT is read from a local file (`/tmp/gitlab_pat_token.txt`) — secure this in production
- SSH keys are used for remote health checks — ensure proper key management
- All multi-tenancy filtering is enforced server-side

---

**Version:** 0.2.0  
**Last Updated:** 2026-07-28

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
