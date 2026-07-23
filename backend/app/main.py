import logging
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .models import (
    ClusterCreateRequest,
    ComponentState,
    DeploymentComponent,
    InventoryResponse,
    InventoryUpdateRequest,
    JobDetail,
    JobLogsResponse,
    JobSummary,
    LoginRequest,
    LoginResponse,
    ProjectCreateRequest,
    ProjectRecord,
    SignupRequest,
    WorkflowRecord,
)
from .services.ansible_service import AnsibleService
from .services.auth_service import authenticate, create_user
from .services.gitlab_service import (
    provision_gitlab_users,
    list_user_gitlab_projects,
    get_gitlab_pipelines,
    get_gitlab_pipeline_jobs,
    get_gitlab_project_branches,
)
from .services.inventory_service import InventoryService
from .services.job_manager import JobManager
from .services.state_service import StateService
from .services.health_service import HealthService

APP_ROOT = Path(__file__).resolve().parents[2]

app = FastAPI(title="SemaFlow", version="0.2.0")
logger = logging.getLogger(__name__)

# Streamlit typically runs on a different port/origin during local dev.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

job_manager = JobManager(APP_ROOT)
ansible_service = AnsibleService(APP_ROOT, job_manager)
state_service = StateService(APP_ROOT)
inventory_service = InventoryService(APP_ROOT)
health_service = HealthService(inventory_service)


def _job_to_summary(job, owner: str = "") -> JobSummary:
    snap = job.snapshot()
    return JobSummary(
        id=snap["id"],
        component=snap["component"],
        folder=snap["folder"],
        status=snap["status"],
        owner=owner,
        return_code=snap["return_code"],
        started_at=snap["started_at"],
        finished_at=snap["finished_at"],
        line_count=snap["line_count"],
    )


def _on_job_done(component: str, success: bool, job_id: str, owner: str = "") -> None:
    state_service.mark_job_result(component, success, job_id, owner)

    if component == "gitlab" and success:
        import logging
        import threading

        log = logging.getLogger(__name__)
        log.info("GitLab deploy succeeded — provisioning platform users in background")

        def _provision():
            result = provision_gitlab_users(APP_ROOT)
            log.info(
                "GitLab user provisioning complete — "
                "created=%s  skipped=%s  failed=%s  error=%s",
                result["created"],
                result["skipped"],
                result["failed"],
                result["error"],
            )

        threading.Thread(target=_provision, daemon=True).start()


def _start_job_and_mark_running(component: str, owner: str = "") -> str:
    # Wrap _on_job_done to pass owner
    def _done_callback(comp: str, success: bool, job_id: str) -> None:
        _on_job_done(comp, success, job_id, owner)
    
    job_id = ansible_service.trigger_deploy(component, on_done=_done_callback)
    state_service.mark_running(component, job_id, owner)
    return job_id


# ---------------------------------------------------------------------------
# Health / root
# ---------------------------------------------------------------------------

@app.get("/")
def read_root() -> dict:
    return {
        "message": "SemaFlow API is running",
        "repository_root": str(APP_ROOT),
    }


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "components": ["fastapi", "ansible", "platform_state"],
    }


# ---------------------------------------------------------------------------
# System checks
# ---------------------------------------------------------------------------

@app.get("/system/ansible")
def ansible_info() -> dict:
    """
    Run `ansible --version` and return parsed info.
    Returns {installed: bool, version: str, path: str, raw: str}.
    """
    import shutil
    import subprocess

    ansible_path = shutil.which("ansible")
    if not ansible_path:
        return {"installed": False, "version": "", "path": "", "raw": ""}

    try:
        result = subprocess.run(
            ["ansible", "--version"],
            capture_output=True, text=True, timeout=10,
        )
        raw = result.stdout.strip()
        # first line: "ansible [core X.Y.Z]" or "ansible X.Y.Z"
        first_line = raw.splitlines()[0] if raw else ""
        # extract version token
        import re
        match = re.search(r"(\d+\.\d+[\.\d]*)", first_line)
        version = match.group(1) if match else first_line
        return {
            "installed": True,
            "version": version,
            "path": ansible_path,
            "raw": raw,
        }
    except Exception as exc:
        return {"installed": False, "version": "", "path": "", "raw": str(exc)}


# ---------------------------------------------------------------------------
# Inventory (cluster creation form - Tab 1)
# ---------------------------------------------------------------------------

@app.get("/inventory", response_model=InventoryResponse)
def get_inventory() -> InventoryResponse:
    return InventoryResponse(
        raw_yaml=inventory_service.read_inventory_raw(),
        parsed=inventory_service.read_inventory(),
    )


@app.post("/inventory", response_model=InventoryResponse)
def set_inventory(request: InventoryUpdateRequest) -> InventoryResponse:
    try:
        raw_yaml = inventory_service.write_inventory(request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return InventoryResponse(raw_yaml=raw_yaml, parsed=inventory_service.read_inventory())


# ---------------------------------------------------------------------------
# Cluster creation workflow (bootstrap -> preflight -> k8s, by default)
# ---------------------------------------------------------------------------

@app.post("/cluster/create", response_model=WorkflowRecord)
def create_cluster(request: ClusterCreateRequest, owner: str = Query(default="")) -> WorkflowRecord:
    try:
        # Wrap on_job_done to capture owner
        def _done_with_owner(comp: str, success: bool, job_id: str) -> None:
            _on_job_done(comp, success, job_id, owner)
        
        workflow_id = ansible_service.trigger_workflow(request.workflow, on_job_done=_done_with_owner)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    for component in request.workflow:
        state_service.mark_running(component, job_id="pending", owner=owner)

    workflow = job_manager.get_workflow(workflow_id)
    return WorkflowRecord(
        id=workflow_id,
        components=request.workflow,
        jobs=[],
        status=workflow.status if workflow else "queued",
        owner=owner,
        current_component=workflow.current_component if workflow else None,
    )


@app.get("/workflows/{workflow_id}", response_model=WorkflowRecord)
def get_workflow(workflow_id: str, owner: str = Query(default="")) -> WorkflowRecord:
    workflow = job_manager.get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")

    jobs = [
        _job_to_summary(job_manager.get_job(jid), owner)
        for jid in workflow.job_ids
        if job_manager.get_job(jid) is not None
    ]
    return WorkflowRecord(
        id=workflow.id,
        components=workflow.components,
        jobs=jobs,
        status=workflow.status,
        owner=owner,
        current_component=workflow.current_component,
    )


# ---------------------------------------------------------------------------
# Cluster configuration form (versions, CIDRs)
# ---------------------------------------------------------------------------
from .models import K8sConfigRequest, K8sConfigResponse
import ipaddress
import re

@app.get("/cluster/config", response_model=K8sConfigResponse)
def get_cluster_config() -> K8sConfigResponse:
    config = inventory_service.read_k8s_group_vars()
    return K8sConfigResponse(**config)


@app.post("/cluster/config", response_model=K8sConfigResponse)
def update_cluster_config(request: K8sConfigRequest) -> K8sConfigResponse:
    try:
        # Validate CIDRs
        pod_net = ipaddress.IPv4Network(request.pod_cidr)
        svc_net = ipaddress.IPv4Network(request.service_cidr)
        if pod_net.overlaps(svc_net):
            raise ValueError("Pod CIDR and Service CIDR cannot overlap")

        # Validate against inventory IPs
        inv = inventory_service.read_inventory()
        try:
            k8s = inv["all"]["children"]["k8s_cluster"]["children"]
            cp_hosts = k8s["control_plane"]["hosts"]
            worker_hosts = k8s["workers"]["hosts"]
            all_ips = []
            for d in cp_hosts.values():
                all_ips.append(ipaddress.IPv4Address(d["ansible_host"]))
            for d in worker_hosts.values():
                if "ansible_host" in d:
                    all_ips.append(ipaddress.IPv4Address(d["ansible_host"]))
                    
            for ip in all_ips:
                if ip in pod_net or ip in svc_net:
                    raise ValueError(f"Node IP {ip} overlaps with cluster CIDRs")
        except (KeyError, ValueError) as e:
            if isinstance(e, ValueError) and "overlaps" in str(e):
                raise
            pass # Ignore if inventory is incomplete
            
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    updated = inventory_service.update_k8s_group_vars(
        kubernetes_version=request.kubernetes_version,
        containerd_version=request.containerd_version,
        calico_version=request.calico_version,
        pod_cidr=request.pod_cidr,
        service_cidr=request.service_cidr,
    )
    return K8sConfigResponse(**updated)


# ---------------------------------------------------------------------------
# Per-tool deployment (GitLab / SonarQube / ArgoCD / Longhorn / Monitoring)
# ---------------------------------------------------------------------------

@app.post("/deploy/{component}", response_model=JobSummary)
def deploy_component(component: DeploymentComponent, owner: str = Query(default="")) -> JobSummary:
    try:
        job_id = _start_job_and_mark_running(component, owner)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = job_manager.get_job(job_id)
    return _job_to_summary(job, owner)


# ---------------------------------------------------------------------------
# Jobs (background ansible-playbook executions, with live logs)
# ---------------------------------------------------------------------------

@app.get("/jobs", response_model=List[JobSummary])
def list_jobs(component: Optional[str] = Query(default=None), owner: str = Query(default="")) -> List[JobSummary]:
    return [_job_to_summary(job, owner) for job in job_manager.list_jobs(component=component)]


@app.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: str) -> JobDetail:
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    snap = job.snapshot()
    return JobDetail(**snap)


@app.get("/jobs/{job_id}/logs", response_model=JobLogsResponse)
def get_job_logs(job_id: str, offset: int = Query(default=0, ge=0)) -> JobLogsResponse:
    job = job_manager.get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    snap = job.snapshot()
    all_logs = snap["logs"]
    return JobLogsResponse(
        job_id=job_id,
        status=snap["status"],
        offset=offset,
        lines=all_logs[offset:],
        total_lines=len(all_logs),
    )


# ---------------------------------------------------------------------------
# Platform status (what's deployed vs remaining - Tab "Vue d'ensemble")
# ---------------------------------------------------------------------------

@app.get("/platform/status")
def platform_status(owner: str = Query(...)) -> dict:
    """Get platform status for a specific owner. Owner is required for tenant isolation."""
    if not owner:
        raise HTTPException(status_code=400, detail="owner parameter is required for tenant isolation")
    try:
        return state_service.get_platform_status(owner=owner)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/components", response_model=List[ComponentState])
def list_components(owner: str = Query(...)) -> List[ComponentState]:
    """List all components for a specific owner. Owner is required for tenant isolation."""
    if not owner:
        raise HTTPException(status_code=400, detail="owner parameter is required for tenant isolation")
    try:
        components = state_service.list_components(owner=owner)
        return [ComponentState(**c) for c in components]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/components/{component_name}", response_model=ComponentState)
def get_component(component_name: str, owner: str = Query(...)) -> ComponentState:
    """Get a specific component for a specific owner. Owner is required for tenant isolation."""
    if not owner:
        raise HTTPException(status_code=400, detail="owner parameter is required for tenant isolation")
    try:
        component = state_service.get_component(component_name, owner=owner)
        if component is None:
            raise HTTPException(status_code=404, detail="Component not found")
        return ComponentState(**component)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# Projects & pipeline (Tab "Projet")
# ---------------------------------------------------------------------------

@app.get("/projects", response_model=List[ProjectRecord])
def list_projects(owner: Optional[str] = Query(default=None)) -> List[ProjectRecord]:
    return state_service.list_projects(owner=owner)


@app.post("/projects", response_model=ProjectRecord)
def create_project(request: ProjectCreateRequest) -> ProjectRecord:
    return state_service.create_project(
        name=request.name,
        repo_url=request.repo_url,
        branch=request.branch,
        gitlab_project_id=request.gitlab_project_id,
        protect_branch=request.protect_branch,
        owner=request.owner.strip(),
    )


@app.get("/projects/{project_id}", response_model=ProjectRecord)
def get_project(project_id: str) -> ProjectRecord:
    try:
        return state_service.get_project(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/inventory/node-assignment")
def assign_deployment_node(component: str, node_name: str, owner: str = Query(default="")) -> dict:
    """
    Dynamically assign a deployment target node for a component.
    Updates the inventory to deploy the component on the selected node.
    
    Example:
        POST /inventory/node-assignment?component=gitlab&node_name=worker1&owner=admin
    """
    valid_components = ["gitlab", "argocd", "sonarqube", "monitoring"]
    if component not in valid_components:
        raise HTTPException(status_code=400, detail=f"Invalid component: {component}")
    
    try:
        inv = inventory_service.read_inventory()
        
        # Ensure the component node group exists
        if component not in inv["all"]["children"]:
            inv["all"]["children"][component] = {"hosts": {}}
        elif not isinstance(inv["all"]["children"][component], dict):
            inv["all"]["children"][component] = {"hosts": {}}
        
        if "hosts" not in inv["all"]["children"][component]:
            inv["all"]["children"][component]["hosts"] = {}
        
        # Clear previous node assignment and assign new one
        inv["all"]["children"][component]["hosts"] = {node_name: {}}
        
        # Write back to file
        inv_service = InventoryService(APP_ROOT)
        raw_yaml = inv_service.write_inventory_raw(inv)
        
        return {
            "success": True,
            "component": component,
            "assigned_node": node_name,
            "owner": owner,
            "message": f"Component '{component}' assigned to node '{node_name}'"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
def deploy_reset(owner: str = Query(default="")) -> dict:
    """Reset all component states for a specific user back to not_deployed."""
    state_service.reset_user_components(owner)
    return {"message": f"Components reset for user: {owner or 'global'}"}



@app.get("/cluster/verify")
def cluster_verify() -> dict:
    """
    SSH into the control-plane node and verify:
      - containerd service is active
      - calico pods are running
    Returns {
        containerd: {ok, detail},
        calico:     {ok, detail},
        error:      str | None
    }
    """
    import subprocess, shutil

    inv = inventory_service.read_inventory()
    try:
        k8s      = inv["all"]["children"]["k8s_cluster"]["children"]
        cp_hosts = k8s["control_plane"]["hosts"]
        cp_name  = next(iter(cp_hosts))
        cp_ip    = cp_hosts[cp_name]["ansible_host"]
        vars_    = inv["all"].get("vars", {})
        ssh_user = vars_.get("ansible_user", "root")
        ssh_key  = vars_.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa")
    except (KeyError, StopIteration):
        return {"containerd": {"ok": False, "detail": ""},
                "calico":     {"ok": False, "detail": ""},
                "error":      "Inventory not configured"}

    def _ssh(cmd: str) -> tuple[int, str]:
        key_path = str(ssh_key).replace("~", str(Path.home()))
        r = subprocess.run(
            ["ssh", "-i", key_path,
             "-o", "StrictHostKeyChecking=no",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=20,
        )
        if r.returncode == 0:
            return 0, r.stdout.strip()
        return r.returncode, (r.stdout + r.stderr).strip()

    if ssh_user == "root":
        kubectl_cmd = "kubectl --kubeconfig=/etc/kubernetes/admin.conf"
    else:
        kubectl_cmd = "sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf"

    result = {"containerd": {}, "calico": {}, "error": None}

    try:
        rc, out = _ssh("systemctl is-active containerd")
        result["containerd"] = {"ok": rc == 0, "detail": out}
    except Exception as exc:
        result["containerd"] = {"ok": False, "detail": str(exc)}
        result["error"] = "SSH failed — check key and IP"
        return result

    try:
        rc, out = _ssh(
            f"{kubectl_cmd} get pods -n kube-system "
            "-l k8s-app=calico-node --no-headers"
        )
        running = "Running" in out
        result["calico"] = {"ok": running, "detail": out}
    except Exception as exc:
        result["calico"] = {"ok": False, "detail": str(exc)}

    return result


@app.get("/cluster/nodes")
def cluster_nodes() -> dict:
    """
    SSH into control-plane and run:
      kubectl get nodes -o json
      kubectl top nodes --no-headers
    Returns {nodes: [...], error: str | None}
    Each node: {name, role, status, cpu_pct, ram_pct, cpu_raw, ram_raw, version}
    """
    import json as _json
    import subprocess

    inv = inventory_service.read_inventory()
    try:
        k8s      = inv["all"]["children"]["k8s_cluster"]["children"]
        cp_hosts = k8s["control_plane"]["hosts"]
        cp_name  = next(iter(cp_hosts))
        cp_ip    = cp_hosts[cp_name]["ansible_host"]
        vars_    = inv["all"].get("vars", {})
        ssh_user = vars_.get("ansible_user", "root")
        ssh_key  = vars_.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa")
    except (KeyError, StopIteration):
        return {"nodes": [], "error": "Inventory not configured"}

    def _ssh(cmd: str) -> tuple[int, str]:
        key_path = str(ssh_key).replace("~", str(Path.home()))
        r = subprocess.run(
            ["ssh", "-i", key_path,
             "-o", "StrictHostKeyChecking=no",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            return 0, r.stdout.strip()
        return r.returncode, (r.stdout + r.stderr).strip()

    # Use --kubeconfig flag instead of KUBECONFIG env var because sudo strips env vars
    if ssh_user == "root":
        kubectl_cmd = "kubectl --kubeconfig=/etc/kubernetes/admin.conf"
    else:
        kubectl_cmd = "sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf"

    # 1. get nodes JSON
    rc, out = _ssh(f"{kubectl_cmd} get nodes -o json")
    if rc != 0:
        logger.warning("cluster/nodes: SSH command failed (rc=%d): %s", rc, out)
        return {"nodes": [], "error": "Cluster not reachable"}

    try:
        nodes_json = _json.loads(out)
    except Exception:
        return {"nodes": [], "error": f"Could not parse kubectl output: {out[:200]}"}

    # 2. kubectl top nodes (may not be available — best-effort)
    _, top_out = _ssh(
        f"{kubectl_cmd} top nodes --no-headers"
    )
    # parse "NAME  CPU(cores)  CPU%  MEMORY(bytes)  MEMORY%"
    top_map: dict = {}
    for line in top_out.splitlines():
        parts = line.split()
        if len(parts) >= 5:
            top_map[parts[0]] = {
                "cpu_raw":  parts[1],
                "cpu_pct":  parts[2].rstrip("%"),
                "ram_raw":  parts[3],
                "ram_pct":  parts[4].rstrip("%"),
            }

    nodes = []
    for item in nodes_json.get("items", []):
        name    = item["metadata"]["name"]
        labels  = item["metadata"].get("labels", {})
        role    = "control-plane" if "node-role.kubernetes.io/control-plane" in labels else "worker"
        version = item["status"].get("nodeInfo", {}).get("kubeletVersion", "—")

        conds   = {c["type"]: c["status"] for c in item["status"].get("conditions", [])}
        ready   = conds.get("Ready", "Unknown") == "True"

        top = top_map.get(name, {})
        nodes.append({
            "name":     name,
            "role":     role,
            "ready":    ready,
            "version":  version,
            "cpu_pct":  top.get("cpu_pct",  "—"),
            "cpu_raw":  top.get("cpu_raw",  "—"),
            "ram_pct":  top.get("ram_pct",  "—"),
            "ram_raw":  top.get("ram_raw",  "—"),
        })

    return {"nodes": nodes, "error": None}


# ---------------------------------------------------------------------------
# Storage & Volumes
# ---------------------------------------------------------------------------

@app.get("/cluster/longhorn-volumes")
def longhorn_volumes() -> dict:
    """
    SSH into control-plane and run kubectl to fetch longhorn PVs and PVCs.
    """
    import json as _json
    import subprocess

    inv = inventory_service.read_inventory()
    try:
        k8s      = inv["all"]["children"]["k8s_cluster"]["children"]
        cp_hosts = k8s["control_plane"]["hosts"]
        cp_name  = next(iter(cp_hosts))
        cp_ip    = cp_hosts[cp_name]["ansible_host"]
        vars_    = inv["all"].get("vars", {})
        ssh_user = vars_.get("ansible_user", "root")
        ssh_key  = vars_.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa")
    except (KeyError, StopIteration):
        return {"volumes": [], "error": "Inventory not configured"}

    def _ssh(cmd: str) -> tuple[int, str]:
        key_path = str(ssh_key).replace("~", str(Path.home()))
        r = subprocess.run(
            ["ssh", "-i", key_path,
             "-o", "StrictHostKeyChecking=no",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=30,
        )
        if r.returncode == 0:
            return 0, r.stdout.strip()
        return r.returncode, (r.stdout + r.stderr).strip()

    if ssh_user == "root":
        kubectl_cmd = "kubectl --kubeconfig=/etc/kubernetes/admin.conf"
    else:
        kubectl_cmd = "sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf"

    rc, pv_out = _ssh(f"{kubectl_cmd} get pv -o json")
    if rc != 0:
        return {"volumes": [], "error": f"Failed to get PVs: {pv_out}"}

    rc, pvc_out = _ssh(f"{kubectl_cmd} get pvc -A -o json")
    if rc != 0:
        return {"volumes": [], "error": f"Failed to get PVCs: {pvc_out}"}

    try:
        pvs = _json.loads(pv_out).get("items", [])
        pvcs = _json.loads(pvc_out).get("items", [])
    except Exception:
        return {"volumes": [], "error": "Could not parse kubectl JSON output"}

    # Filter PVs for longhorn
    lh_pvs = [pv for pv in pvs if pv.get("spec", {}).get("storageClassName") == "longhorn"]
    
    # Map PVCs to PVs
    pvc_map = {
        pvc.get("spec", {}).get("volumeName"): pvc
        for pvc in pvcs
    }

    volumes = []
    for pv in lh_pvs:
        pv_name = pv["metadata"]["name"]
        capacity = pv.get("spec", {}).get("capacity", {}).get("storage", "Unknown")
        status = pv.get("status", {}).get("phase", "Unknown")
        
        pvc = pvc_map.get(pv_name)
        if pvc:
            namespace = pvc["metadata"]["namespace"]
            pvc_name = pvc["metadata"]["name"]
        else:
            namespace = "—"
            pvc_name = "—"
            
        volumes.append({
            "pv_name": pv_name,
            "pvc_name": pvc_name,
            "namespace": namespace,
            "capacity": capacity,
            "status": status,
        })

    return {"volumes": volumes, "error": None}


# ---------------------------------------------------------------------------
# Health & Gates
# ---------------------------------------------------------------------------

@app.get("/health/gates")
def get_health_gates(owner: str) -> dict:
    if not owner:
        raise HTTPException(status_code=400, detail="owner parameter is required")
    try:
        return state_service.get_gate_status(owner)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/health/{component}")
def check_health(component: str) -> dict:
    if component == "k8s" or component == "kubernetes_cluster":
        return health_service.check_k8s_health()
    elif component == "longhorn":
        return health_service.check_longhorn_health()
    elif component == "argocd":
        return health_service.check_argocd_health()
    elif component == "sonarqube":
        return health_service.check_sonarqube_health()
    elif component == "monitoring":
        return health_service.check_monitoring_health()
    else:
        raise HTTPException(status_code=400, detail=f"Unknown component for health check: {component}")

@app.post("/health/{component}/verify")
def verify_health(component: str, owner: str) -> dict:
    if not owner:
        raise HTTPException(status_code=400, detail="owner parameter is required")
        
    result = check_health(component)
    verified = result.get("verified", False)
    details = result.get("details", result.get("error", "Unknown error"))
    
    comp_name = "kubernetes_cluster" if component == "k8s" else component
    state_service.mark_verified(comp_name, verified, details, owner=owner)
    
    return result


# ---------------------------------------------------------------------------
# Projects & pipeline — stage updates + branch protection
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# GitLab project / pipeline proxy
# ---------------------------------------------------------------------------

@app.get("/gitlab/projects")
def gitlab_list_projects(username: str = Query(default="")) -> list:
    """List all GitLab projects owned by a platform user."""
    if not username:
        raise HTTPException(status_code=400, detail="username query param required")
    try:
        return list_user_gitlab_projects(APP_ROOT, username)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/gitlab/projects/{gl_project_id}/pipelines")
def gitlab_pipelines(gl_project_id: int, per_page: int = Query(default=10)) -> list:
    """Fetch recent CI/CD pipelines for a GitLab project."""
    try:
        return get_gitlab_pipelines(APP_ROOT, gl_project_id, per_page=per_page)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/gitlab/projects/{gl_project_id}/pipelines/{pipeline_id}/jobs")
def gitlab_pipeline_jobs(gl_project_id: int, pipeline_id: int) -> list:
    """Fetch jobs (stages) for a specific pipeline run."""
    try:
        return get_gitlab_pipeline_jobs(APP_ROOT, gl_project_id, pipeline_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/gitlab/projects/{gl_project_id}/branches")
def gitlab_project_branches(gl_project_id: int) -> list:
    """Fetch all branches for a GitLab project."""
    try:
        return get_gitlab_project_branches(APP_ROOT, gl_project_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.put("/projects/{project_id}/branch")
def update_project_branch(project_id: str, branch: str = Query(...)) -> ProjectRecord:
    """
    Update the tracked branch for a project.
    This does NOT change the GitLab branch protection — only updates the local record.
    """
    try:
        return state_service.update_project_branch(project_id, branch)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")


@app.post("/projects/{project_id}/protect-branch")
def protect_branch(project_id: str) -> dict:
    """
    Protect (or unprotect) the project's tracked branch in GitLab.
    Reads the PAT from /tmp/gitlab_pat_token.txt and GitLab host from inventory.
    Returns {protected: bool, branch: str, error: str|None}.
    """
    from .services.gitlab_service import _read_pat, _gitlab_host_from_inventory
    import requests as _req

    try:
        project = state_service.get_project(project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")

    branch = project.branch
    protect = not project.branch_protected  # toggle

    pat = _read_pat()
    if not pat:
        return {"protected": project.branch_protected, "branch": branch,
                "error": "GitLab PAT not found — deploy GitLab first"}

    host = _gitlab_host_from_inventory(APP_ROOT)
    if not host:
        return {"protected": project.branch_protected, "branch": branch,
                "error": "Cannot resolve GitLab host from inventory"}

    api = f"http://{host}/api/v4"
    headers = {"PRIVATE-TOKEN": pat}

    # find the GitLab project by repo URL
    try:
        search_name = project.repo_url.rstrip("/").split("/")[-1].removesuffix(".git")
        r = _req.get(f"{api}/projects", params={"search": search_name},
                     headers=headers, timeout=10)
        r.raise_for_status()
        gl_projects = r.json()
        if not gl_projects:
            return {"protected": project.branch_protected, "branch": branch,
                    "error": f"GitLab project '{search_name}' not found"}
        gl_pid = gl_projects[0]["id"]
    except Exception as exc:
        return {"protected": project.branch_protected, "branch": branch, "error": str(exc)}

    try:
        if protect:
            r = _req.post(
                f"{api}/projects/{gl_pid}/protected_branches",
                headers=headers,
                json={"name": branch, "push_access_level": 40, "merge_access_level": 40},
                timeout=10,
            )
            # 409 = already protected — treat as success
            if r.status_code not in (201, 409):
                r.raise_for_status()
        else:
            r = _req.delete(
                f"{api}/projects/{gl_pid}/protected_branches/{branch}",
                headers=headers, timeout=10,
            )
            if r.status_code not in (204, 404):
                r.raise_for_status()
    except Exception as exc:
        return {"protected": project.branch_protected, "branch": branch, "error": str(exc)}

    # persist new protection state
    state_service.set_branch_protection(project_id, protect)
    return {"protected": protect, "branch": branch, "error": None}


# ---------------------------------------------------------------------------
# Auth (sign in / sign up)
# ---------------------------------------------------------------------------

@app.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    user = authenticate(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    return LoginResponse(
        message="Login successful",
        username=user["username"],
        full_name=user["full_name"] or user["username"],
    )


@app.post("/auth/signup", status_code=201)
def signup(request: SignupRequest) -> dict:
    try:
        user = create_user(
            username=request.username.strip(),
            email=request.email.strip(),
            full_name=request.full_name.strip(),
            password=request.password,
        )
    except ValueError as exc:
        # Duplicate username or email
        detail = str(exc)
        if "username" in detail:
            raise HTTPException(status_code=409, detail="Username already taken.")
        if "email" in detail:
            raise HTTPException(status_code=409, detail="Email already registered.")
        raise HTTPException(status_code=409, detail="Account already exists.") from exc
    return {"message": "Account created", "username": user["username"]}


@app.get("/auth/gitlab-credentials")
def get_gitlab_credentials(username: str = "") -> dict:
    """
    Return the GitLab temp password for a platform user.
    This password was auto-generated when GitLab was deployed.
    """
    if not username:
        raise HTTPException(status_code=400, detail="username query param required")
    try:
        from .services.auth_service import _conn
        import psycopg2.extras
        with _conn() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.DictCursor) as cur:
                cur.execute(
                    "SELECT username, email, gitlab_temp_password "
                    "FROM users WHERE username = %s",
                    (username,),
                )
                row = cur.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found")
        user = dict(row)
        return {
            "username": user["username"],
            "email": user["email"],
            "gitlab_password": user.get("gitlab_temp_password") or None,
        }
    except HTTPException:
        raise
    except Exception as exc:
        # Column may not exist yet if GitLab hasn't been deployed
        return {
            "username": username,
            "email": "",
            "gitlab_password": None,
        }


@app.get("/auth/argocd-credentials")
def get_argocd_credentials() -> dict:
    """
    Fetch the initial ArgoCD admin password from the Kubernetes control plane.
    """
    import subprocess
    from pathlib import Path

    inv = inventory_service.read_inventory()
    try:
        k8s      = inv["all"]["children"]["k8s_cluster"]["children"]
        cp_hosts = k8s["control_plane"]["hosts"]
        cp_name  = next(iter(cp_hosts))
        cp_ip    = cp_hosts[cp_name]["ansible_host"]
        vars_    = inv["all"].get("vars", {})
        ssh_user = vars_.get("ansible_user", "root")
        ssh_key  = vars_.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa")
    except (KeyError, StopIteration):
        raise HTTPException(status_code=500, detail="Inventory not configured")

    key_path = str(ssh_key).replace("~", str(Path.home()))
    
    # Use --kubeconfig flag instead of KUBECONFIG env var because sudo strips env vars
    if ssh_user == "root":
        kubectl_cmd = "kubectl --kubeconfig=/etc/kubernetes/admin.conf"
    else:
        kubectl_cmd = "sudo kubectl --kubeconfig=/etc/kubernetes/admin.conf"
    
    cmd = f"{kubectl_cmd} -n argocd get secret argocd-initial-admin-secret -o jsonpath='{{.data.password}}' | base64 -d"
    
    try:
        r = subprocess.run(
            ["ssh", "-i", key_path,
             "-o", "StrictHostKeyChecking=no",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=20,
        )
        if r.returncode != 0:
            raise RuntimeError(f"Failed to fetch secret: {r.stderr}")
            
        password = r.stdout.strip()
        if not password:
            raise RuntimeError("Password was empty or secret not found.")
            
        return {
            "username": "admin",
            "password": password
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
