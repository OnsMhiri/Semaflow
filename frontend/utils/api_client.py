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

def get_cluster_config() -> dict:
    """GET /cluster/config"""
    resp = requests.get(_url("/cluster/config"), timeout=10)
    resp.raise_for_status()
    return resp.json()

def save_cluster_config(payload: dict) -> dict:
    """POST /cluster/config"""
    resp = requests.post(_url("/cluster/config"), json=payload, timeout=10)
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

def deploy_component(component: str, owner: str = "") -> dict:
    """
    POST /deploy/{component}
    Deploy a specific component (GitLab, ArgoCD, SonarQube, etc.).
    Returns JobSummary dict.
    """
    owner = owner or _get_owner()
    params = {"owner": owner} if owner else {}
    resp = requests.post(_url(f"/deploy/{component}"), params=params, timeout=10)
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


def protect_branch(project_id: str) -> dict:
    """POST /projects/{id}/protect-branch — toggle branch protection."""
    resp = requests.post(_url(f"/projects/{project_id}/protect-branch"), json={}, timeout=10)
    resp.raise_for_status()
    return resp.json()


def update_project_branch(project_id: str, new_branch: str) -> dict:
    """
    PUT /projects/{id}/branch?branch={new_branch}
    Update the tracked branch for a project (local record only).
    """
    resp = requests.put(
        _url(f"/projects/{project_id}/branch"),
        params={"branch": new_branch},
        timeout=10,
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
    resp = requests.post(_url(f"/health/{component}/verify"), params=params, timeout=20)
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

def get_component_ip(component_name: str) -> str:
    """Attempt to resolve the component's assigned worker IP from the inventory."""
    try:
        inv = get_inventory().get("parsed", {})
        
        # Determine dynamic fallback (control plane IP)
        cp_hosts = inv.get("all", {}).get("children", {}).get("k8s_cluster", {}).get("children", {}).get("control_plane", {}).get("hosts", {})
        fallback_ip = "<assigned-node-ip>"
        if cp_hosts:
            first_cp = list(cp_hosts.keys())[0]
            fallback_ip = cp_hosts[first_cp].get("ansible_host", fallback_ip)

        hosts = inv.get("all", {}).get("children", {}).get(f"{component_name}_node", {}).get("hosts", {})
        if not hosts:
            return fallback_ip
        target_node = list(hosts.keys())[0]
        
        workers = inv.get("all", {}).get("children", {}).get("k8s_cluster", {}).get("children", {}).get("workers", {}).get("hosts", {})
        ip = workers.get(target_node, {}).get("ansible_host")
        if ip:
            return ip
        return fallback_ip
    except Exception:
        return "<assigned-node-ip>"


def get_gitlab_credentials(username: str = "") -> dict:
    """
    GET /auth/gitlab-credentials?username=...
    Returns {username, email, gitlab_password} for the current user.
    gitlab_password is the auto-generated temp password from GitLab provisioning.
    """
    username = username or _get_owner()
    resp = requests.get(
        _url("/auth/gitlab-credentials"),
        params={"username": username},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def get_argocd_credentials() -> dict:
    """
    GET /auth/argocd-credentials
    Returns {username, password} for ArgoCD admin.
    """
    resp = requests.get(
        _url("/auth/argocd-credentials"),
        timeout=25,
    )
    resp.raise_for_status()
    return resp.json()



# ---------------------------------------------------------------------------
# GitLab project / pipeline proxy
# ---------------------------------------------------------------------------

def list_gitlab_projects(username: str = "") -> list:
    """
    GET /gitlab/projects?username=...
    Returns list of GitLab projects owned by the user.
    """
    username = username or _get_owner()
    resp = requests.get(
        _url("/gitlab/projects"),
        params={"username": username},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def get_gitlab_pipelines(gl_project_id: int, per_page: int = 10) -> list:
    """
    GET /gitlab/projects/{id}/pipelines
    Returns list of recent pipeline runs for a GitLab project.
    """
    resp = requests.get(
        _url(f"/gitlab/projects/{gl_project_id}/pipelines"),
        params={"per_page": per_page},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def get_gitlab_pipeline_jobs(gl_project_id: int, pipeline_id: int) -> list:
    """
    GET /gitlab/projects/{id}/pipelines/{pipeline_id}/jobs
    Returns list of jobs (stages) for a specific pipeline run.
    """
    resp = requests.get(
        _url(f"/gitlab/projects/{gl_project_id}/pipelines/{pipeline_id}/jobs"),
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def get_gitlab_project_branches(gl_project_id: int) -> list:
    """
    GET /gitlab/projects/{id}/branches
    Returns list of branches for a GitLab project.
    """
    resp = requests.get(
        _url(f"/gitlab/projects/{gl_project_id}/branches"),
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()

def get_longhorn_volumes() -> dict:
    """Fetch Longhorn volumes and their bound PVCs from the cluster."""
    try:
        resp = requests.get(_url("/cluster/longhorn-volumes"), timeout=40)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"volumes": [], "error": str(e)}
