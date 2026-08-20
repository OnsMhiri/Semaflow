# Build context must be repo root: app.py references ../Images/platform.png
# Usage: docker build -f frontend/Dockerfile .

# ---- Stage 1: install dependencies ----
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /install

COPY frontend/requirements.txt .

# Install into /deps so the production stage can copy just that folder
RUN pip install --upgrade pip \
 && pip install --prefix=/deps -r requirements.txt


# ---- Stage 2: production image ----
FROM python:3.12-slim AS production

LABEL maintainer="Semaflow Platform Team" \
      version="2.4.1" \
      description="Semaflow DevOps Operations Dashboard"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    # Make installed packages visible to Python
    PYTHONPATH="/deps/lib/python3.12/site-packages" \
    # Streamlit server settings (overridable at runtime)
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_SERVER_ENABLE_CORS=true \
    STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false \
    # Theme (matches .streamlit/config.toml)
    STREAMLIT_THEME_PRIMARY_COLOR="#7C3AED" \
    STREAMLIT_THEME_BACKGROUND_COLOR="#FFFFFF" \
    STREAMLIT_THEME_SECONDARY_BACKGROUND_COLOR="#F6F3FC" \
    STREAMLIT_THEME_TEXT_COLOR="#221C33" \
    # Override in compose/K8s to point to the backend service
    BACKEND_URL=http://backend:8000

# Non-root user for security
RUN groupadd --gid 1001 semaflow \
 && useradd --uid 1001 --gid semaflow --shell /bin/bash --create-home semaflow

# Bring in the packages built in stage 1
COPY --from=builder /deps /deps

WORKDIR /app

# App source code
COPY --chown=semaflow:semaflow frontend/ ./frontend/

# Logo asset — app.py resolves it as Path(__file__).parent.parent / "Images"
COPY --chown=semaflow:semaflow Images/ ./Images/

# Streamlit auto-discovers config from ~/.streamlit/config.toml
RUN mkdir -p /home/semaflow/.streamlit \
 && cp /app/frontend/.streamlit/config.toml /home/semaflow/.streamlit/config.toml \
 && chown -R semaflow:semaflow /home/semaflow/.streamlit

USER semaflow

# Streamlit health endpoint: /_stcore/health
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

EXPOSE 8501

# Working from /app/frontend makes Path(__file__).parent.parent resolve to /app/
WORKDIR /app/frontend

CMD ["python", "-m", "streamlit", "run", "app.py", \
     "--server.port=8501", \
     "--server.address=0.0.0.0", \
     "--server.headless=true"]
