# Build context: repo root — backend uses APP_ROOT (parents[2]) to find
# inventory/, ansible-*/ dirs, and backend/data/ at runtime.
# Usage: docker build -f backend/Dockerfile .

# ---- Stage 1: install Python dependencies ----
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /install
COPY backend/requirements.txt .
RUN pip install --upgrade pip \
 && pip install --prefix=/deps -r requirements.txt


# ---- Stage 2: production image ----
FROM python:3.12-slim AS production

LABEL maintainer="Semaflow Platform Team" \
      version="0.2.0" \
      description="Semaflow FastAPI backend"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Make stage-1 packages visible
    PYTHONPATH="/deps/lib/python3.12/site-packages" \
    # Database connection (override in compose/K8s)
    DB_HOST=postgres \
    DB_PORT=5432 \
    DB_NAME=semaflow_db \
    DB_USER=semaflow \
    DB_PASSWORD=semaflow_secret

# ansible-playbook is called at runtime via subprocess by job_manager.py
RUN apt-get update -qq \
 && apt-get install -y --no-install-recommends \
      ansible \
      openssh-client \
 && rm -rf /var/lib/apt/lists/*

# Non-root user
RUN groupadd --gid 1001 semaflow \
 && useradd --uid 1001 --gid semaflow --shell /bin/bash --create-home semaflow

# Bring in the packages built in stage 1
COPY --from=builder /deps /deps

WORKDIR /app

# Copy the full repo layout that the backend needs at runtime:
#   backend/   — the FastAPI application
#   inventory/ — hosts.yml (read/written by InventoryService)
#   ansible-*/ — playbook folders (executed by AnsibleService)
COPY --chown=semaflow:semaflow backend/   ./backend/
COPY --chown=semaflow:semaflow inventory/ ./inventory/
COPY --chown=semaflow:semaflow ansible-bootstrap/  ./ansible-bootstrap/
COPY --chown=semaflow:semaflow ansible-k8s/        ./ansible-k8s/
COPY --chown=semaflow:semaflow ansible-gitlab/     ./ansible-gitlab/
COPY --chown=semaflow:semaflow ansible-argocd/     ./ansible-argocd/
COPY --chown=semaflow:semaflow ansible-longhorn/   ./ansible-longhorn/
COPY --chown=semaflow:semaflow ansible-monitoring/ ./ansible-monitoring/
COPY --chown=semaflow:semaflow ansible-sonarqube/  ./ansible-sonarqube/
COPY --chown=semaflow:semaflow ansible-reset/      ./ansible-reset/

# job_manager writes logs here; create it so the non-root user can write
RUN mkdir -p /app/backend/data/job_logs \
 && chown -R semaflow:semaflow /app/backend/data

USER semaflow

# FastAPI health endpoint: /health
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

EXPOSE 8000

# Run from /app so APP_ROOT = Path(__file__).parents[2] resolves to /app/
CMD ["python", "-m", "uvicorn", "backend.app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000"]
