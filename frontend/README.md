# Semaflow — Technical Operations Dashboard

A professional Streamlit-based operations dashboard for managing DevOps infrastructure, including Kubernetes clusters, CI/CD pipelines, code quality monitoring, and system observability.

## 🚀 Features

- **Overview Dashboard** - Real-time system status and metrics
- **Cluster Management** - Kubernetes cluster provisioning and monitoring  
- **GitLab Integration** - CI/CD pipeline management and repository control
- **SonarQube Analysis** - Code quality and security analysis
- **ArgoCD Controller** - GitOps application management
- **Longhorn Storage** - Distributed block storage management
- **Monitoring** - Prometheus and Grafana metrics visualization
- **Projects** - Pipeline orchestration and health tracking
- **Settings** - Platform configuration and user management

## 📁 Project Structure

```
frontend/
├── app.py                  # Main application entry point
├── config.py              # Configuration management
├── theme.py               # Visual styling and CSS
├── mock_data.py           # Demo data provider
│
├── components/            # Reusable UI components
│   ├── __init__.py
│   ├── badges.py         # Status badges and labels
│   ├── cards.py          # Metric and info cards
│   ├── charts.py         # Styled Plotly charts
│   ├── console.py        # Terminal/log displays
│   └── headers.py        # Page and section headers
│
├── pages/                # Page modules (one per screen)
│   ├── __init__.py
│   ├── overview.py       # Overview dashboard
│   ├── cluster.py        # Cluster provisioning
│   ├── gitlab.py         # GitLab management
│   ├── sonarqube.py      # Code analysis
│   ├── argocd.py         # ArgoCD controller
│   ├── longhorn.py       # Storage management
│   ├── monitoring.py     # Metrics dashboard
│   ├── projects.py       # Pipeline management
│   └── settings.py       # Platform settings
│
├── utils/                # Utility functions
│   ├── __init__.py
│   ├── formatters.py     # Data formatting utilities
│   ├── status.py         # Status mapping and colors
│   └── validators.py     # Input validation
│
├── pyproject.toml        # Project dependencies (uv)
├── uv.lock              # Locked dependencies
└── README.md            # This file
```

## 🔧 Installation & Running

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager

### Install uv (if not already installed)

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Run the Application

```bash
# 1. Navigate to the frontend directory
cd frontend

# 2. Sync dependencies (reads pyproject.toml / uv.lock)
uv sync

# 3. Launch the Streamlit app
uv run streamlit run app.py
```

The app will open at `http://localhost:8501`

### Login

The demo accepts any non-empty username and password. To integrate with real authentication, modify the `render_login()` function in `app.py`.

## 🔌 Integrating Real Data

The dashboard currently uses mock data from `mock_data.py`. To connect to real services:

1. **Update `config.py`** - Set your service endpoints and API credentials
2. **Replace mock data** - Modify functions in `mock_data.py` to call actual APIs:
   - GitLab API for CI/CD data
   - ArgoCD API for application status
   - SonarQube API for code analysis
   - Longhorn API for storage metrics
   - Prometheus API for monitoring data
   - Kubernetes API for cluster information

Example:

```python
# Before (mock_data.py)
def gitlab_ci_jobs():
    return pd.DataFrame([...mock data...])

# After (mock_data.py)
def gitlab_ci_jobs():
    import requests
    from config import service_endpoints, api_config
    
    response = requests.get(
        f"{service_endpoints.gitlab_api}/projects/1/jobs",
        headers=api_config.headers,
        timeout=api_config.timeout
    )
    return pd.DataFrame(response.json())
```

## 🎨 Customization

### Adding a New Page

1. Create a new file in `pages/` (e.g., `pages/my_feature.py`):

```python
import streamlit as st
from components import page_header, metric_card

def render_my_feature():
    page_header("My Feature", "Feature description")
    # Add your content here
```

2. Update `pages/__init__.py`:

```python
from .my_feature import render_my_feature
__all__ = [..., 'render_my_feature']
```

3. Add to navigation in `app.py`:

```python
NAV_ITEMS = [
    ...,
    ("My Feature", "🎯", render_my_feature),
]
```

### Customizing the Theme

Edit `theme.py` to change colors, fonts, and styling:

```python
# Color Palette
PURPLE = "#7C3AED"      # Primary color
GREEN = "#12B76A"       # Success color
RED = "#F04438"         # Error color
ORANGE = "#F79009"      # Warning color
```

### Modifying Components

Components are modular and reusable. To create custom components:

1. Add a new file in `components/`
2. Follow the pattern of existing components
3. Export from `components/__init__.py`

## 📦 Dependencies

Core dependencies (managed by uv):

- **streamlit** - Web framework
- **pandas** - Data manipulation
- **plotly** - Interactive charts
- **numpy** - Numerical computations

## 🏗️ Architecture

### Component System

The dashboard uses a modular component architecture:

- **Components** - Reusable UI elements (cards, badges, charts)
- **Pages** - Self-contained page modules
- **Utils** - Shared utility functions
- **Config** - Centralized configuration management

### Data Flow

```
mock_data.py → pages/*.py → components/*.py → Streamlit UI
     ↓             ↓              ↓
  API calls    Business      Presentation
              Logic          Layer
```

## 🔐 Security Notes

- Update `security_config` in `config.py` for production deployment
- Use environment variables for sensitive credentials
- Enable authentication and session management
- Configure CORS and rate limiting appropriately

## 🚢 Deployment

### Environment Variables

Create a `.env` file:

```bash
SEMAFLOW_ENV=production
API_BASE_URL=https://api.your-domain.com/v1
API_AUTH_TOKEN=your-token-here
GITLAB_URL=https://gitlab.your-domain.com
ARGOCD_URL=https://argocd.your-domain.com
PROMETHEUS_URL=https://prometheus.your-domain.com
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/...
```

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

## 📝 License

Internal use only - Semaflow Technical Operations

## 🤝 Contributing

This is an internal operations dashboard. For modifications or feature requests, contact the platform engineering team.

---

**Version:** 2.4.1  
**Last Updated:** 2026-07-15
