<div align="center">
  <h2>Semaflow: User Interface (Streamlit)</h2>
</div>

## Component Overview
The **Semaflow Frontend** is a fully interactive, reactive user interface built entirely with **Streamlit** (Python). 

It provides a premium, single pane of glass for engineers to monitor their infrastructure, trigger cluster bootstraps, deploy DevOps tools, and manage their CI/CD projects without ever needing to touch a terminal.

---

The **Semaflow Frontend** is a professional Streamlit-based operations dashboard for managing a complete DevOps infrastructure platform. It provides a unified web interface for provisioning Kubernetes clusters, managing CI/CD pipelines, monitoring code quality, orchestrating GitOps deployments, and observing system metrics — all backed by a FastAPI REST API.

---

## Table of Contents

- [Features](#-features)
- [Project Structure](#-project-structure)
- [Pages Reference](#-pages-reference)
- [Component Library](#-component-library)
- [Utility Modules](#-utility-modules)
- [Installation & Running](#-installation--running)
- [Configuration](#-configuration)
- [Authentication & Session Management](#-authentication--session-management)
- [API Integration](#-api-integration)
- [Theming & Customization](#-theming--customization)
- [Adding a New Page](#-adding-a-new-page)
- [Deployment](#-deployment)
- [Dependencies](#-dependencies)

---

## Features

- ** Authentication** — Login/signup with session persistence across page refreshes
- **☸ Cluster Provisioning** — Full workflow for bootstrapping and deploying a Kubernetes cluster
- ** GitLab Integration** — View CI/CD pipelines, manage repositories, toggle branch protection
- ** SonarQube Analysis** — Code quality metrics, project insights, compliance gates
- ** ArgoCD Controller** — GitOps application management, sync status, deployment triggers
- ** Longhorn Storage** — Distributed block storage volumes, node disk status, insights
- **📈 Monitoring** — Prometheus/Grafana metrics, alerting, and observability
- ** Project Pipeline Management** — Per-user project isolation with live GitLab pipeline monitoring
- ** Branch Protection** — Protect/unprotect GitLab branches directly from the dashboard
- ** One-Click Deploy** — Deploy user applications to Kubernetes via ArgoCD
- **⚙ Settings** — Platform-wide component status management, credentials viewer
- ** Multi-Tenancy** — Each user sees only their own projects and component states
- **🎨 Polished UI** — Custom CSS theming with dark mode support, responsive layout

---

## Project Structure

```
frontend/
├── app.py                           # Entry point — auth, routing, sidebar navigation
├── config.py                        # Centralized configuration (dataclasses)
├── config.toml                      # Streamlit config file
├── theme.py                         # CSS injection, color palette, dark mode
├── README.md                        # This file
│
├── assets/                          # Static assets
│   └── LOGO_INSTRUCTIONS.md         # Logo usage guidelines
│
├── components/                      # Reusable UI building blocks
│   ├── __init__.py
│   ├── badges.py                    # Status badges, labels, tags
│   ├── cards.py                     # Metric cards, info cards, alert cards
│   ├── charts.py                    # Plotly chart wrappers (styled)
│   ├── console.py                   # Terminal/log display components
│   ├── headers.py                   # Page headers, section headers
│   ├── node_selector.py             # K8s node selector dropdown
│   └── tables.py                    # Styled data tables
│
├── page_modules/                    # One module per dashboard page
│   ├── __init__.py                  # Exports all render_* functions
│   ├── overview.py                  # Platform status summary dashboard
│   ├── bootstrap.py                 # OS pre-flight checks & bootstrap playbook
│   ├── cluster.py                   # Kubernetes cluster provisioning
│   ├── gitlab.py                    # GitLab CE management
│   ├── sonarqube.py                 # SonarQube code quality
│   ├── argocd.py                    # ArgoCD GitOps controller
│   ├── longhorn.py                  # Longhorn storage management
│   ├── monitoring.py                # Prometheus/Grafana monitoring
│   ├── projects.py                  # Pipeline orchestration & project tracking
│   └── settings.py                  # Platform configuration
│
└── utils/                           # Shared utilities
    ├── __init__.py
    ├── api_client.py                # HTTP client wrapping all backend endpoints
    ├── formatters.py                # Date, duration, number formatting
    ├── session.py                   # Session state management (init, save, clear)
    ├── status.py                    # Status-to-color/icon mappings
    └── validators.py                # Input validation helpers
```

---

## Pages Reference

### 🏠 Overview (`page_modules/overview.py`)
The landing page after login. Displays:
- Platform status summary (deployed vs remaining components)
- Quick-access cards for each component
- Health gate status (which components have been verified)
- User-specific deployment progress

### Bootstrap (`page_modules/bootstrap.py`)
Pre-flight checks and OS-level setup:
- SSH connectivity test to target VMs
- System information (OS, kernel, CPU, memory, disk)
- Bootstrap Ansible playbook execution
- Job logs viewer

### ☸ Kubernetes (`page_modules/cluster.py`)
Full cluster lifecycle management:
- **Inventory Form** — Define control-plane and worker nodes (IP, SSH user, key path)
- **Tool Assignment** — Map platform tools (GitLab, ArgoCD, etc.) to specific workers
- **Workflow Execution** — Run the `bootstrap → preflight → k8s` workflow with live progress
- **Node View** — Real-time node status, resource usage, capacity metrics
- **Health Verification** — Check containerd status, Calico pod health
- **Component Status** — Track each component's deployment state

### GitLab (`page_modules/gitlab.py`)
GitLab CE and CI/CD management:
- **Deploy GitLab** — Run the GitLab CE Ansible playbook
- **Runner Configuration** — Register GitLab Runners
- **Credentials** — View auto-generated root password and PAT
- **Pipeline Overview** — Quick links to GitLab pipelines
- **SonarQube Integration** — Configure SonarQube MR checks

### SonarQube (`page_modules/sonarqube.py`)
Code quality analysis:
- **Deploy SonarQube** — Run the SonarQube Ansible playbook
- **Quality Gates** — View project quality gate status
- **Project Overview** — Code coverage, bugs, vulnerabilities, code smells
- **Credentials** — Admin login URL and credentials

### ArgoCD (`page_modules/argocd.py`)
GitOps application management:
- **Deploy ArgoCD** — Run the ArgoCD Ansible playbook
- **Application Status** — View synced/out-of-sync applications
- **Sync Operations** — Trigger application syncs
- **Credentials** — Admin login URL and initial password

### Longhorn (`page_modules/longhorn.py`)
Distributed storage management:
- **Deploy Longhorn** — Run the Longhorn Ansible playbook
- **Volume Overview** — Storage volumes, size, health
- **Node Disk Status** — Per-node disk usage and availability
- **Credentials** — Longhorn UI access URL

### 📈 Monitoring (`page_modules/monitoring.py`)
Observability stack:
- **Deploy Monitoring** — Run Prometheus/Grafana Ansible playbook
- **Grafana Dashboards** — Pre-configured dashboards
- **Credentials** — Grafana admin login URL and password

### Projects (`page_modules/projects.py`)
Per-user project and pipeline management:
- **New Project Form** — Register a GitLab repository with branch detection
- **Deployment Config** — Optional ArgoCD deployment settings (namespace, port, replicas)
- **Live Pipeline Monitoring** — View real-time GitLab CI/CD jobs with status badges
- **Branch Protection** — Protect/unprotect branches, verify GitLab-side status
- **ArgoCD Deploy** — One-click deployment to Kubernetes with job tracking
- **Issue Detection** — Auto-generated issues when pipeline stages fail

### ⚙ Settings (`page_modules/settings.py`)
Platform configuration:
- Component state management (reset individual components)
- Credentials viewer (GitLab PAT, ArgoCD password, etc.)
- Reset platform (tear down all components)

---

## 🧩 Component Library

All components are in `components/` and follow a consistent design pattern.

### `badges.py`
| Function | Purpose |
|----------|---------|
| `status_badge(status, size)` | Colored badge for component/job status |
| `metric_tag(label, value)` | Compact label-value tag |
| `pill_badge(text, color)` | Custom pill-shaped badge |

### `cards.py`
| Function | Purpose |
|----------|---------|
| `metric_card(title, value, delta, icon)` | KPI metric card with optional trend |
| `info_card(title, message, icon)` | Information message card |
| `alert_card(title, message, alert_type)` | Warning/error card for issues |

### `charts.py`
| Function | Purpose |
|----------|---------|
| `styled_bar_chart(df, x, y, title)` | Plotly bar chart with theme colors |
| `styled_pie_chart(df, names, values, title)` | Plotly donut/ring chart |
| `styled_line_chart(df, x, y, title)` | Plotly line chart |

### `console.py`
| Function | Purpose |
|----------|---------|
| `log_viewer(lines, height)` | Scrollable terminal-style log output |
| `job_progress_bar(status, progress)` | Animated job progress indicator |

### `headers.py`
| Function | Purpose |
|----------|---------|
| `page_header(title, subtitle, icon)` | Main page header with icon and description |
| `section_header(title)` | Sub-section divider |

### `node_selector.py`
| Function | Purpose |
|----------|---------|
| `node_select(nodes, key)` | Dropdown for selecting Kubernetes nodes |

### `tables.py`
| Function | Purpose |
|----------|---------|
| `styled_dataframe(df, height)` | Pandas DataFrame with custom CSS styling |

---

## 🛠 Utility Modules

### `utils/api_client.py`
Complete HTTP client wrapping the FastAPI backend. Every backend endpoint has a corresponding function:
- `list_projects(owner)`, `create_project(data)`, `deploy_project(pid, owner)`
- `auth_login(username, password)`, `auth_signup(full_name, email, username, password)`
- `get_gitlab_pipeline(pid)`, `get_gitlab_branches(repo_url)`
- `protect_branch(pid)`, `verify_branch_protection(pid)`
- `get_platform_status(owner)`, `list_components(owner)`
- `deploy_component(component, owner)`, `get_job_logs(job_id, offset)`
- And many more...

All functions handle HTTP errors, connection errors, and return parsed JSON.

### `utils/session.py`
Session state management with query-parameter persistence:
- `init_session()` — Load persisted session from URL params
- `save_session(username, full_name)` — Save auth state and persist to URL
- `clear_session()` — Logout and clear all state
- `check_session_timeout()` — Verify session is still valid

### `utils/formatters.py`
| Function | Purpose |
|----------|---------|
| `format_timestamp(iso_str)` | ISO → human-readable date/time |
| `time_ago(iso_str)` | Relative time (e.g., "2 hours ago") |
| `format_duration(seconds)` | Seconds → "1h 23m 45s" |
| `format_bytes(bytes)` | Bytes → KB/MB/GB display |

### `utils/status.py`
Centralized status mapping:
- `STAGE_COLORS` — Status → hex color (`pending`, `running`, `success`, `failed`)
- `STAGE_ICONS` — Status → emoji icon
- `COMPONENT_LABELS` — Component → display name

### `utils/validators.py`
| Function | Purpose |
|----------|---------|
| `validate_url(url)` | URL format validation |
| `validate_port(port)` | Port number range check |
| `validate_branch_name(name)` | Git branch naming rules |

---

## Installation & Running

### Prerequisites
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- Backend API running on `http://localhost:8000` (see [root README](../README.md))

### Install and Run

```bash
# 1. Navigate to the frontend directory
cd frontend

# 2. Sync dependencies (reads pyproject.toml / uv.lock)
uv sync

# 3. Launch the Streamlit app
uv run streamlit run app.py
```

The dashboard opens at **`http://localhost:8501`**

### Login
- Create a new account via **Sign Up** form
- Or sign in with existing credentials

---

## ⚙ Configuration

Configuration is managed via `config.py` using Python dataclasses:

| Config Class | Environment Variable | Description |
|-------------|---------------------|-------------|
| `AppConfig` | `SEMAFLOW_ENV`, `SEMAFLOW_DEBUG` | App name, version, environment |
| `APIConfig` | `API_BASE_URL`, `API_AUTH_TOKEN` | Backend endpoint, timeout, headers |
| `ServiceEndpoints` | `GITLAB_URL`, `ARGOCD_URL`, `PROMETHEUS_URL` | Service URLs (overridden at runtime) |
| `UIConfig` | — | Pagination, refresh intervals, chart height |
| `NotificationConfig` | `SLACK_WEBHOOK_URL` | Slack integration, email alerts, thresholds |
| `SecurityConfig` | — | Session timeout, password policy, rate limiting |

Environment variables are loaded automatically on import via `load_config_from_env()`.

---

## Authentication & Session Management

### Login Flow
1. User enters credentials on the login page (`render_login()` in `app.py`)
2. Backend is called via `POST /auth/login`
3. On success, session is saved with `save_session()` which:
   - Sets `st.session_state.authenticated = True`
   - Sets `st.session_state.username` and `st.session_state.full_name`
   - Persists session info to URL query parameters (survives page refresh)

### Session Persistence
- Session state is persisted in URL query parameters
- `init_session()` on app load restores session from URL params
- `clear_session()` removes all state and redirects to login

### Session Timeout
- Configurable via `SecurityConfig.session_timeout` (default: 1 hour)
- Checked on every page render via `check_session_timeout()`

---

## 🎨 Theming & Customization

### Color Palette (`theme.py`)
```python
PURPLE = "#7C3AED"      # Primary brand color
GREEN = "#12B76A"       # Success
RED = "#F04438"         # Error
ORANGE = "#F79009"      # Warning
BLUE = "#3B82F6"        # Info / running
```

### Dark Mode
- Toggle via `st.session_state.dark_mode`
- CSS classes automatically adjust for dark background
- `inject_base_css(dark_mode=True/False)` applies the correct styles

### Custom CSS
All pages use inline CSS injection via `st.markdown(..., unsafe_allow_html=True)`. Key patterns:
- Cards with `border-radius: 14px` and subtle shadows
- Status badges with semi-transparent backgrounds
- Linear gradient headers and buttons

---

## 🧩 Adding a New Page

1. **Create the module** in `page_modules/` (e.g., `page_modules/my_feature.py`):
   ```python
   import streamlit as st
   from components import page_header
   
   def render_my_feature():
       page_header("My Feature", "Description of my feature")
       # Add your content here
   ```

2. **Export from `page_modules/__init__.py`**:
   ```python
   from .my_feature import render_my_feature
   __all__ = [..., 'render_my_feature']
   ```

3. **Add to navigation** in `app.py`:
   ```python
   NAV_ITEMS = [
       ...,
       ("My Feature", "🎯", render_my_feature),
   ]
   ```

4. **Add health gate mapping** if needed in `LABEL_TO_GATE`.

---

## 🚢 Deployment

### Docker Deployment
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY . /app

RUN pip install uv
RUN uv sync

EXPOSE 8501

CMD ["uv", "run", "streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

### Environment Variables for Production
```bash
SEMAFLOW_ENV=production
API_BASE_URL=https://api.your-domain.com/v1
API_AUTH_TOKEN=your-token-here
GITLAB_URL=https://gitlab.your-domain.com
ARGOCD_URL=https://argocd.your-domain.com
PROMETHEUS_URL=https://prometheus.your-domain.com
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

---

## Dependencies

Core dependencies (managed by uv):

| Package | Purpose |
|---------|---------|
| **streamlit** | Web application framework |
| **pandas** | Data manipulation and analysis |
| **plotly** | Interactive charts and graphs |
| **numpy** | Numerical computations |
| **requests** | HTTP client for backend API |

Full dependency list in `pyproject.toml` and locked in `uv.lock`.

---

## Security Notes

- Session timeout is enforced client-side (configurable in `config.py`)
- Credentials are never stored client-side beyond the session
- All sensitive API calls go through the backend (never direct from browser)
- CORS is open on the backend (`allow_origins=["*"]`) for dev — restrict in production
- Use environment variables for all sensitive configuration values

---

**Version:** 2.4.1  
**Last Updated:** 2026-07-28

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
