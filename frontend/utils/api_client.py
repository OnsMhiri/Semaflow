"""
api_client.py
-------------
Thin HTTP wrapper around the FastAPI backend.
Base URL is read from the BACKEND_URL env var (default: http://localhost:8000).
Automatically includes owner parameter from current session for user isolation.
"""

import os

import requests
import streamlit as st

BASE_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def _url(path: str) -> str:
    return f"{BASE_URL}{path}"


def _get_owner() -> str:
    """Get current user from session state for API calls."""
    return st.session_state.get("username", "")


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def auth_login(username: str, password: str) -> dict:
    """
    POST /auth/login
    Returns the JSON response dict on success.
    Raises requests.HTTPError on 4xx/5xx.
    """
    resp = requests.post(
        _url("/auth/login"),
        json={"username": username, "password": password},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def auth_signup(full_name: str, email: str, username: str, password: str) -> dict:
    """
    POST /auth/signup
    Returns the JSON response dict on success.
    Raises requests.HTTPError on 4xx/5xx.
    """
    resp = requests.post(
        _url("/auth/signup"),
        json={
            "full_name": full_name,
            "email": email,
            "username": username,
            "password": password,
        },
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Inventory
# ---------------------------------------------------------------------------

def get_inventory() -> dict:
    """GET /inventory — returns {raw_yaml, parsed}."""
    resp = requests.get(_url("/inventory"), timeout=10)
    resp.raise_for_status()
    return resp.json()


def set_inventory(payload: dict) -> dict:
    """POST /inventory — writes hosts.yml, returns {raw_yaml, parsed}."""
    resp = requests.post(_url("/inventory"), json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Platform status & components
# ---------------------------------------------------------------------------

def get_platform_status(owner: str = "") -> dict:
    """GET /platform/status — {deployed: [...], remaining: [...]}."""
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.get(_url("/platform/status"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def list_components(owner: str = "") -> list:
    """GET /components — list of component state dicts."""
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.get(_url("/components"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_component(name: str, owner: str = "") -> dict:
    """GET /components/{name}."""
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.get(_url(f"/components/{name}"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Cluster workflow
# ---------------------------------------------------------------------------

def create_cluster(workflow: list | None = None, owner: str = "") -> dict:
    """POST /cluster/create — returns WorkflowRecord."""
    owner = owner or _get_owner()
    payload = {"workflow": workflow or ["bootstrap", "k8s"]}
    params = {"owner": owner} if owner else {}
    resp = requests.post(_url("/cluster/create"), json=payload, params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_workflow(workflow_id: str, owner: str = "") -> dict:
    """GET /workflows/{workflow_id}."""
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.get(_url(f"/workflows/{workflow_id}"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Jobs / logs
# ---------------------------------------------------------------------------

def list_jobs(component: str | None = None, owner: str = "") -> list:
    """GET /jobs — optionally filtered by component."""
    owner = owner or _get_owner()
    params = {}
    if component:
        params["component"] = component
    if owner:
        params["owner"] = owner
    resp = requests.get(_url("/jobs"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_job_logs(job_id: str, offset: int = 0) -> dict:
    """GET /jobs/{job_id}/logs?offset=N — {lines, total_lines, status}."""
    resp = requests.get(_url(f"/jobs/{job_id}/logs"), params={"offset": offset}, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Component deployment
# ---------------------------------------------------------------------------

def deploy_component(
    component: str,
    owner: str = "",
    ssh_password: str = "",
    vm_passwords: dict | None = None,
    ssh_sudo_user: str = "",
    vm_sudo_users: dict | None = None,
) -> dict:
    """
    POST /deploy/{component}
    Deploy a specific component (GitLab, ArgoCD, SonarQube, etc.).
    Returns JobSummary dict.
    ssh_password: (legacy) single VM root password for bootstrap SSH key setup.
    vm_passwords: per-VM password map {ip: password} for bootstrap SSH key setup.
    ssh_sudo_user: (legacy) global fallback non-root sudo user.
    vm_sudo_users: per-VM sudo username map {ip: username}, e.g. {"10.110.188.91": "cp", "10.110.188.107": "w1"}
        — used when each VM has a different non-root login account and PermitRootLogin is disabled.
    """
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    body: dict = {}
    if vm_passwords:
        body["vm_passwords"] = vm_passwords
    elif ssh_password:
        body["ssh_password"] = ssh_password
    if vm_sudo_users:
        body["vm_sudo_users"] = vm_sudo_users
    elif ssh_sudo_user:
        body["ssh_sudo_user"] = ssh_sudo_user
    resp = requests.post(_url(f"/deploy/{component}"), json=body or None, params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def assign_deployment_node(component: str, node_name: str, owner: str = "") -> dict:
    """
    POST /inventory/node-assignment
    Dynamically assign a target node for tool deployment.
    """
    owner = owner or _get_owner()
    params = {"component": component, "node_name": node_name}
    if owner:
        params["owner"] = owner
    resp = requests.post(_url("/inventory/node-assignment"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# System checks
# ---------------------------------------------------------------------------

def get_ansible_info() -> dict:
    """
    GET /system/ansible
    Returns {installed: bool, version: str, path: str, raw: str}.
    Raises requests.ConnectionError if backend is unreachable.
    """
    resp = requests.get(_url("/system/ansible"), timeout=10)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Cluster verification + live node data
# ---------------------------------------------------------------------------

def get_cluster_verify() -> dict:
    """
    GET /cluster/verify
    SSHs into the control-plane and checks containerd + calico.
    Returns {containerd: {ok, detail}, calico: {ok, detail}, error: str|None}.
    """
    resp = requests.get(_url("/cluster/verify"), timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_cluster_nodes() -> dict:
    """
    GET /cluster/nodes
    SSHs into the control-plane, runs kubectl get nodes + kubectl top nodes.
    Returns {nodes: [{name, role, ready, version, cpu_pct, cpu_raw,
                      ram_pct, ram_raw, cpu_cores, mem_gb, cpu_available_pct,
                      ram_available_pct, ip}], error: str|None}.
    """
    resp = requests.get(_url("/cluster/nodes"), timeout=30)
    resp.raise_for_status()
    return resp.json()


# ---------------------------------------------------------------------------
# Projects & pipeline
# ---------------------------------------------------------------------------

def list_projects(owner: str = "") -> list:
    """GET /projects — list of project dicts."""
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.get(_url("/projects"), params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def create_project(payload: dict) -> dict:
    """POST /projects — create a new project."""
    resp = requests.post(_url("/projects"), json=payload, timeout=10)
    resp.raise_for_status()
    return resp.json()


def deploy_project(project_id: str, owner: str = "") -> dict:
    """POST /projects/{project_id}/deploy — deploy project to Kubernetes via ArgoCD."""
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.post(_url(f"/projects/{project_id}/deploy"), params=params, timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_project_app_url(project_id: str) -> dict:
    """GET /projects/{project_id}/url — fetch live deployed web app URL."""
    try:
        resp = requests.get(_url(f"/projects/{project_id}/url"), timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return {"url": None}


def protect_branch(project_id: str) -> dict:
    """POST /projects/{id}/protect-branch — toggle branch protection."""
    resp = requests.post(_url(f"/projects/{project_id}/protect-branch"), json={}, timeout=10)
    resp.raise_for_status()
    return resp.json()


def verify_branch_protection(project_id: str) -> dict:
    """GET /projects/{id}/verify-branch-protection — verify actual GitLab protection status."""
    resp = requests.get(_url(f"/projects/{project_id}/verify-branch-protection"), timeout=10)
    resp.raise_for_status()
    return resp.json()


def update_stage(project_id: str, stage_name: str, payload: dict) -> dict:
    """PATCH /projects/{id}/stages/{name} — update a pipeline stage."""
    resp = requests.patch(
        _url(f"/projects/{project_id}/stages/{stage_name}"),
        json=payload, timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def list_workflows() -> list:
    """GET /workflows — list all active workflows (if endpoint exists)."""
    try:
        resp = requests.get(_url("/workflows"), timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Health checks & deployment gates
# ---------------------------------------------------------------------------

def get_health_check(component: str) -> dict:
    """
    GET /health/{component}
    Run a health check for a specific component.
    Returns {verified: bool, ...details, error: str|None}.
    """
    resp = requests.get(_url(f"/health/{component}"), timeout=60)
    resp.raise_for_status()
    return resp.json()


def verify_health(component: str, owner: str = "") -> dict:
    """
    POST /health/{component}/verify
    Run a health check and persist the verified status for the user.
    """
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.post(_url(f"/health/{component}/verify"), params=params, timeout=60)
    resp.raise_for_status()
    return resp.json()


def get_gate_status(owner: str = "") -> dict:
    """
    GET /health/gates
    Returns the dependency gate status for all components.
    Each component: {unlocked: bool, verified: bool, reason: str|None}.
    """
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.get(_url("/health/gates"), params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()

def get_tool_insights(component: str) -> dict:
    """
    GET /insights/{component}
    Returns detailed tool insights fetched via SSH from the cluster.
    """
    resp = requests.get(_url(f"/insights/{component}"), timeout=30)
    resp.raise_for_status()
    return resp.json()


def get_gitlab_pipeline(project_id: str) -> dict:
    """GET /projects/{project_id}/gitlab-pipelines — fetches live pipeline jobs."""
    resp = requests.get(_url(f"/projects/{project_id}/gitlab-pipelines"), timeout=15)
    resp.raise_for_status()
    return resp.json()


def get_gitlab_branches(repo_url: str) -> list[str]:
    """GET /gitlab/branches?repo_url=... — fetches branches for a repo."""
    try:
        resp = requests.get(_url("/gitlab/branches"), params={"repo_url": repo_url}, timeout=5)
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return []


def get_tool_credentials(component: str) -> dict:
    """GET /credentials/{component} — fetches auto-generated credentials and UI access URL."""
    try:
        resp = requests.get(_url(f"/credentials/{component}"), timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}