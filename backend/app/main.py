from pathlib import Path
from typing import List, Optional
import yaml

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .models import (
    ClusterCreateRequest,
    ComponentState,
    DeploymentComponent,
    DeployRequest,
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
    StageUpdateRequest,
    WorkflowRecord,
)
from .services.ansible_service import AnsibleService
from .services.auth_service import authenticate, create_user
from .services.gitlab_service import provision_gitlab_users
from .services.inventory_service import InventoryService
from .services.job_manager import JobManager
from .services.state_service import StateService
from .services.health_service import HealthService
from .services.insights_service import InsightsService
from .services.argocd_service import ArgoCDService

APP_ROOT = Path(__file__).resolve().parents[2]

app = FastAPI(title="SemaFlow", version="0.2.0")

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
insights_service = InsightsService(inventory_service)
argocd_service = ArgoCDService(str(APP_ROOT / "ansible-argocd"))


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


def _start_job_and_mark_running(
    component: str,
    owner: str = "",
    ssh_password: Optional[str] = None,
    vm_passwords: Optional[dict] = None,
    ssh_sudo_user: Optional[str] = None,
    vm_sudo_users: Optional[dict] = None,
) -> str:
    # Wrap _on_job_done to pass owner
    def _done_callback(comp: str, success: bool, job_id: str) -> None:
        _on_job_done(comp, success, job_id, owner)

    job_id = ansible_service.trigger_deploy(
        component, on_done=_done_callback,
        ssh_password=ssh_password,
        vm_passwords=vm_passwords,
        ssh_sudo_user=ssh_sudo_user,
        vm_sudo_users=vm_sudo_users,
    )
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
# Per-tool deployment (GitLab / SonarQube / ArgoCD / Longhorn / Monitoring)
# ---------------------------------------------------------------------------

@app.post("/deploy/{component}", response_model=JobSummary)
def deploy_component(
    component: DeploymentComponent,
    body: Optional[DeployRequest] = None,
    owner: str = Query(default=""),
) -> JobSummary:
    try:
        ssh_password   = body.ssh_password   if body else None
        vm_passwords   = body.vm_passwords   if body else None
        ssh_sudo_user  = body.ssh_sudo_user  if body else None
        vm_sudo_users  = body.vm_sudo_users  if body else None
        job_id = _start_job_and_mark_running(
            component, owner,
            ssh_password=ssh_password,
            vm_passwords=vm_passwords,
            ssh_sudo_user=ssh_sudo_user,
            vm_sudo_users=vm_sudo_users,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = job_manager.get_job(job_id)
    return _job_to_summary(job, owner)


@app.post("/deploy/reset")
def reset_all(owner: str = Query(default="")) -> dict:
    if not owner:
        raise HTTPException(status_code=400, detail="Owner is required")
        
    try:
        # Trigger the reset ansible playbook in the background to wipe the VMs
        ansible_service.trigger_deploy("reset")
        
        # Reset the backend state to zeros (removes all components for this owner)
        state_service.reset_user_components(owner)
        
        return {"status": "success", "message": "Platform reset initiated"}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

@app.get("/credentials/{component}")
def get_credentials(component: str) -> dict:
    """Fetch auto-generated credentials and UI access URL for a deployed component."""
    from .services.insights_service import InsightsService
    from .services.gitlab_service import _gitlab_host_from_inventory
    import subprocess
    
    ins = InsightsService(inventory_service)
    try:
        cp_ip, ssh_user, ssh_key = ins._get_ssh_params()
    except Exception:
        return {"error": "Cannot resolve control plane IP"}
        
    inv = inventory_service.read_inventory()
    
    def ssh_cp(cmd: str) -> tuple[int, str]:
        return ins._ssh(cmd)
        
    if component == "gitlab":
        gl_ip = _gitlab_host_from_inventory(APP_ROOT)
        if not gl_ip:
            return {"error": "GitLab IP not found"}
            
        url = f"http://{gl_ip}"
        
        # Read root password from group_vars/all.yml (set during Ansible deployment)
        root_pass = "(not set)"
        try:
            gv_path = APP_ROOT / "ansible-gitlab" / "group_vars" / "all.yml"
            gv_data = yaml.safe_load(gv_path.read_text(encoding="utf-8")) or {}
            raw_pw = gv_data.get("gitlab_root_password", "")
            # Strip Jinja2 default() wrapper if still templated
            if raw_pw and not str(raw_pw).startswith("{{"):
                root_pass = str(raw_pw)
            elif raw_pw:
                # Try to extract the default value from {{ lookup(...) | default('VALUE', true) }}
                import re as _re
                m = _re.search(r"default\('([^']+)'", str(raw_pw))
                if m:
                    root_pass = m.group(1)
                else:
                    # Fall back to env variable used at playbook run time
                    import os as _os
                    env_pass = _os.environ.get("GITLAB_ROOT_PASSWORD", "")
                    root_pass = env_pass if env_pass else "See ansible-gitlab/group_vars/all.yml → gitlab_root_password"
        except Exception as exc:
            log.warning("Could not read gitlab_root_password from group_vars: %s", exc)
        
        # Fetch PAT
        res_pat = subprocess.run(
            ["ssh", "-i", str(ssh_key).replace("~", str(Path.home())), "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", f"{ssh_user}@{gl_ip}", "cat /tmp/gitlab_pat_token.txt"],
            capture_output=True, text=True, timeout=10
        )
        rc_pat, pat = res_pat.returncode, res_pat.stdout.strip()
        
        return {
            "url": url,
            "username": "root",
            "password": root_pass,
            "token_name": "pipeline-token (PAT)",
            "token": pat if rc_pat == 0 else "Not found"
        }
        
    elif component == "argocd":
        rc, np = ssh_cp("KUBECONFIG=~/.kube/config kubectl get svc argocd-server -n argocd -o jsonpath='{.spec.ports[0].nodePort}'")
        if rc != 0: return {"error": "Failed to get ArgoCD NodePort"}
        
        rc, pwd = ssh_cp("KUBECONFIG=~/.kube/config kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d")
        return {
            "url": f"https://{cp_ip}:{np}",
            "username": "admin",
            "password": pwd if rc == 0 else "Unknown",
        }
        
    elif component == "sonarqube":
        rc, np = ssh_cp("KUBECONFIG=~/.kube/config kubectl get svc sonarqube-sonarqube -n sonarqube -o jsonpath='{.spec.ports[0].nodePort}'")
        return {
            "url": f"http://{cp_ip}:{np}" if rc == 0 else f"http://{cp_ip}:<nodeport>",
            "username": "admin",
            "password": "admin (requires change on first login)",
        }
        
    elif component == "monitoring":
        rc_grafana, np_grafana = ssh_cp("KUBECONFIG=~/.kube/config kubectl get svc monitoring-grafana -n monitoring -o jsonpath='{.spec.ports[?(@.name==\"http-web\")].nodePort}'")
        rc_prom, np_prom = ssh_cp("KUBECONFIG=~/.kube/config kubectl get svc monitoring-kube-prometheus-prometheus -n monitoring -o jsonpath='{.spec.ports[0].nodePort}'")
        
        # Fall back to monitoring group_vars nodeports if kubectl lookup fails
        import yaml as _yaml
        mon_grafana_np = "30030"  # default from ansible-monitoring/group_vars/all.yml
        mon_prom_np = "30091"    # default from ansible-monitoring/group_vars/all.yml
        try:
            mon_gv_path = APP_ROOT / "ansible-monitoring" / "group_vars" / "all.yml"
            with open(mon_gv_path, "r") as f:
                mon_vars = _yaml.safe_load(f)
            mon_grafana_np = str(mon_vars.get("grafana_nodeport", mon_grafana_np))
            mon_prom_np = str(mon_vars.get("prometheus_nodeport", mon_prom_np))
        except Exception:
            pass
        
        grafana_url = f"http://{cp_ip}:{np_grafana}" if (rc_grafana == 0 and np_grafana.strip()) else f"http://{cp_ip}:{mon_grafana_np}"
        prom_url = f"http://{cp_ip}:{np_prom}" if (rc_prom == 0 and np_prom.strip()) else f"http://{cp_ip}:{mon_prom_np}"
        
        return {
            "url": grafana_url,
            "prometheus_url": prom_url,
            "username": "admin",
            "password": "prom-operator",
        }
        
    elif component == "longhorn":
        rc, np = ssh_cp("KUBECONFIG=~/.kube/config kubectl get svc longhorn-frontend -n longhorn-system -o jsonpath='{.spec.ports[0].nodePort}'")
        return {
            "url": f"http://{cp_ip}:{np}" if rc == 0 else f"http://{cp_ip}:<nodeport>",
            "username": "None (No auth configured)",
            "password": "N/A",
        }
        
    # Check if component is a deployed user application
    app_config = argocd_service.get_app_config(component)
    if app_config:
        app_ns = app_config.get("app_namespace", "default")
        rc, np = ssh_cp(f"KUBECONFIG=~/.kube/config kubectl get svc {component} -n {app_ns} -o jsonpath='{{.spec.ports[0].nodePort}}'")
        if rc == 0 and np.strip():
            from .services.gitlab_service import _gitlab_host_from_inventory
            worker_ip = _gitlab_host_from_inventory(APP_ROOT) or cp_ip
            return {
                "url": f"http://{worker_ip}:{np.strip()}",
                "username": "N/A",
                "password": "N/A",
                "node_port": np.strip(),
                "namespace": app_ns,
            }
        
    return {"error": f"Unknown component or app '{component}' not yet ready"}


# ---------------------------------------------------------------------------
# Jobs (background ansible-playbook executions, with live logs)
# ---------------------------------------------------------------------------

@app.get("/jobs", response_model=List[JobSummary])
def list_jobs(component: Optional[str] = Query(default=None), owner: str = Query(default="")) -> List[JobSummary]:
    """
    List jobs, optionally filtered by component and owner.
    If owner is provided, only return jobs that belong to that user's components.
    """
    all_jobs = job_manager.list_jobs(component=component)
    
    if not owner:
        # No owner filter - return all jobs
        return [_job_to_summary(job, "") for job in all_jobs]
    
    # Get all component states for this owner
    try:
        user_components = state_service.list_components(owner=owner)
        # Get all job IDs associated with this user's components
        user_job_ids = {
            comp.get("last_job_id") 
            for comp in user_components 
            if comp.get("last_job_id")
        }
        
        # Filter jobs to only those belonging to this user
        user_jobs = [
            job for job in all_jobs 
            if job.snapshot().get("id") in user_job_ids
        ]
        
        return [_job_to_summary(job, owner) for job in user_jobs]
        
    except Exception:
        # If filtering fails, return empty to be safe
        return []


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
    # Create the project record
    project = state_service.create_project(
        name=request.name,
        repo_url=request.repo_url,
        branch=request.branch,
        stages=request.stages,
        protect_branch=request.protect_branch,
        owner=request.owner.strip(),
        deployment=request.deployment,
    )
    
    # If deployment is enabled, create ArgoCD config
    if request.deployment and request.deployment.enabled:
        try:
            # Extract repo name from URL (e.g., http://gitlab/root/my-app.git -> my-app)
            repo_name = request.repo_url.rstrip("/").rstrip(".git").split("/")[-1]
            
            argocd_service.create_app_config(
                project_name=request.name,
                repo_name=repo_name,
                deployment=request.deployment,
                owner=request.owner,
            )
        except Exception as e:
            # Log error but don't fail the project creation
            import logging
            logging.error(f"Failed to create ArgoCD config for {request.name}: {e}")
    
    return project


@app.get("/projects/{project_id}", response_model=ProjectRecord)
def get_project(project_id: str) -> ProjectRecord:
    try:
        return state_service.get_project(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.post("/projects/{project_id}/deploy")
def deploy_project_to_argocd(project_id: str, owner: str = Query(default="")) -> dict:
    """
    Deploy a project to ArgoCD by triggering the ArgoCD playbook with the app configuration.
    This reads the app config created during project creation and runs ansible-playbook with it.
    """
    try:
        project = state_service.get_project(project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")
    
    if not project.deployment or not project.deployment.enabled:
        raise HTTPException(
            status_code=400, 
            detail="Project does not have deployment enabled"
        )
    
    app_name = project.deployment.app_name or project.name
    
    # Check if app config exists
    if not argocd_service.get_app_config(app_name):
        raise HTTPException(
            status_code=404,
            detail=f"ArgoCD configuration not found for {app_name}"
        )
    
    # Generate extra vars for ansible
    extra_vars = argocd_service.generate_deployment_vars(app_name)
    
    if not extra_vars:
        raise HTTPException(
            status_code=400,
            detail="Could not generate deployment variables"
        )
    
    # Auto-resolve GitLab token if available and not set in env
    import os
    if "gitlab_token" not in extra_vars and not os.getenv("GITLAB_TOKEN"):
        pat_file = Path("/tmp/gitlab_pat_token.txt")
        if pat_file.exists():
            token = pat_file.read_text(encoding="utf-8").strip()
            if token:
                extra_vars += f' gitlab_token="{token}"'

    # Actually trigger ansible deployment via job system
    try:
        def _on_deploy_done(comp: str, success: bool, job_id: str) -> None:
            _on_job_done(comp, success, job_id, owner)
        
        job_id = ansible_service.trigger_deploy(
            "argocd",
            extra_args=["-e", extra_vars],
            on_done=_on_deploy_done,
        )
        
        return {
            "status": "success",
            "message": f"Deployment job started",
            "job_id": job_id,
            "app_name": app_name,
            "command": f"cd ansible-argocd && ansible-playbook site.yml -e '{extra_vars}'",
        }
    except Exception as e:
        import logging
        logging.error(f"Failed to trigger deployment: {e}")
        
        # Fallback: return command to run manually
        return {
            "status": "pending",
            "message": f"Run: cd ansible-argocd && ansible-playbook site.yml -e '{extra_vars}'",
            "app_name": app_name,
            "extra_vars": extra_vars,
            "note": "Automatic deployment trigger failed. Please run the command manually."
        }


@app.get("/projects/{project_id}/url")
def get_project_app_url(project_id: str) -> dict:
    """Fetch live NodePort web URL for a user project app deployed via ArgoCD."""
    from .services.insights_service import InsightsService
    from .services.gitlab_service import _gitlab_host_from_inventory
    
    try:
        project = state_service.get_project(project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")
        
    if not project.deployment or not project.deployment.enabled:
        return {"error": "Deployment not enabled for project"}
        
    app_name = project.deployment.app_name or project.name
    app_ns = project.deployment.namespace or "default"
    
    ins = InsightsService(inventory_service)
    try:
        cp_ip, ssh_user, ssh_key = ins._get_ssh_params()
    except Exception:
        return {"error": "Cannot resolve control plane IP"}
        
    rc, np = ins._ssh(f"KUBECONFIG=~/.kube/config kubectl get svc {app_name} -n {app_ns} -o jsonpath='{{.spec.ports[0].nodePort}}'")
    if rc != 0 or not np.strip():
        return {
            "app_name": app_name,
            "namespace": app_ns,
            "status": "pending",
            "url": None,
            "message": f"Service '{app_name}' not yet deployed or ready in namespace '{app_ns}'"
        }
        
    worker1_ip = _gitlab_host_from_inventory(APP_ROOT) or cp_ip
    url = f"http://{worker1_ip}:{np.strip()}"
    return {
        "app_name": app_name,
        "namespace": app_ns,
        "status": "ready",
        "node_port": np.strip(),
        "url": url,
    }


@app.get("/argocd/apps")
def list_argocd_apps(owner: Optional[str] = Query(default=None)) -> dict:
    """List all ArgoCD application configurations, optionally filtered by owner"""
    apps = argocd_service.list_app_configs()
    
    if owner:
        # Filter by owner
        filtered = []
        for app_name in apps:
            config = argocd_service.get_app_config(app_name)
            if config and config.get("owner") == owner:
                filtered.append({"name": app_name, "config": config})
        return {"apps": filtered}
    
    return {"apps": [{"name": app, "config": argocd_service.get_app_config(app)} for app in apps]}


@app.get("/argocd/apps/{app_name}")
def get_argocd_app(app_name: str) -> dict:
    """Get a specific ArgoCD application configuration"""
    config = argocd_service.get_app_config(app_name)
    if not config:
        raise HTTPException(status_code=404, detail=f"App {app_name} not found")
    return config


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
             "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=20,
        )
        stdout = r.stdout.strip()
        stderr = r.stderr.strip()
        if r.returncode == 0:
            return 0, stdout
        else:
            return r.returncode, f"{stdout}\n{stderr}".strip()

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
            "KUBECONFIG=~/.kube/config kubectl get pods -n kube-system "
            "-l k8s-app=calico-node --no-headers 2>&1"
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
             "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=30,
        )
        stdout = r.stdout.strip()
        stderr = r.stderr.strip()
        if r.returncode == 0:
            return 0, stdout
        else:
            return r.returncode, f"{stdout}\n{stderr}".strip()

    # 1. get nodes JSON
    rc, out = _ssh("KUBECONFIG=~/.kube/config kubectl get nodes -o json 2>&1")
    if rc != 0:
        return {"nodes": [], "error": out}

    try:
        nodes_json = _json.loads(out)
    except Exception:
        return {"nodes": [], "error": f"Could not parse kubectl output: {out[:200]}"}

    # 2. kubectl top nodes (may not be available — best-effort)
    _, top_out = _ssh(
        "KUBECONFIG=~/.kube/config kubectl top nodes --no-headers 2>&1"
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

        # Extract internal IP from node addresses
        addresses = item["status"].get("addresses", [])
        ip = next((a["address"] for a in addresses if a["type"] == "InternalIP"), "—")

        # Extract capacity: cpu (cores) and memory (Ki → GB)
        capacity = item["status"].get("capacity", {})
        try:
            cpu_cores = int(capacity.get("cpu", 0))
        except (ValueError, TypeError):
            cpu_cores = 0
        try:
            mem_ki = int(capacity.get("memory", "0Ki").rstrip("Ki"))
            mem_gb = round(mem_ki / (1024 * 1024), 1)
        except (ValueError, TypeError):
            mem_gb = 0

        # Usage percentages from kubectl top (used%), available = 100 - used
        top = top_map.get(name, {})
        try:
            cpu_used_pct = int(top.get("cpu_pct", 0))
        except (ValueError, TypeError):
            cpu_used_pct = 0
        try:
            ram_used_pct = int(top.get("ram_pct", 0))
        except (ValueError, TypeError):
            ram_used_pct = 0

        cpu_available_pct = max(0, 100 - cpu_used_pct)
        ram_available_pct = max(0, 100 - ram_used_pct)

        nodes.append({
            "name":               name,
            "role":               role,
            "ready":              ready,
            "version":            version,
            "ip":                 ip,
            "cpu_cores":          cpu_cores,
            "mem_gb":             mem_gb,
            "cpu_pct":            top.get("cpu_pct", "—"),
            "cpu_raw":            top.get("cpu_raw", "—"),
            "ram_pct":            top.get("ram_pct", "—"),
            "ram_raw":            top.get("ram_raw", "—"),
            "cpu_available_pct":  cpu_available_pct,
            "ram_available_pct":  ram_available_pct,
        })

    return {"nodes": nodes, "error": None}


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
# Insights
# ---------------------------------------------------------------------------

@app.get("/insights/{component}")
def get_insights(component: str) -> dict:
    if component == "longhorn":
        return insights_service.get_longhorn_insights()
    elif component == "argocd":
        return insights_service.get_argocd_insights()
    elif component == "sonarqube":
        return insights_service.get_sonarqube_insights()
    elif component == "gitlab":
        return insights_service.get_gitlab_insights()
    elif component == "monitoring":
        return insights_service.get_monitoring_insights()
    else:
        raise HTTPException(status_code=400, detail=f"Unknown component for insights: {component}")


# ---------------------------------------------------------------------------
# Projects & pipeline — stage updates + branch protection
# ---------------------------------------------------------------------------

@app.patch("/projects/{project_id}/stages/{stage_name}", response_model=ProjectRecord)
def update_stage(project_id: str, stage_name: str, request: StageUpdateRequest) -> ProjectRecord:
    try:
        return state_service.update_stage(
            project_id, stage_name, status=request.status, details=request.details
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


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
                if r.status_code == 404:
                    return {"protected": project.branch_protected, "branch": branch, "error": "Branch does not exist. Please push your initial code first."}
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


@app.get("/projects/{project_id}/verify-branch-protection")
def verify_branch_protection(project_id: str) -> dict:
    """
    Verify the actual branch protection status from GitLab.
    Returns {protected: bool, branch: str, synced: bool, error: str|None}.
    """
    from .services.gitlab_service import _read_pat, _gitlab_host_from_inventory
    import requests as _req

    try:
        project = state_service.get_project(project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")

    branch = project.branch
    local_protected = project.branch_protected

    pat = _read_pat()
    if not pat:
        return {
            "protected": local_protected,
            "branch": branch,
            "synced": False,
            "error": "GitLab PAT not found — deploy GitLab first or configure PAT"
        }

    host = _gitlab_host_from_inventory(APP_ROOT)
    if not host:
        return {
            "protected": local_protected,
            "branch": branch,
            "synced": False,
            "error": "Cannot resolve GitLab host from inventory"
        }

    api = f"http://{host}/api/v4"
    headers = {"PRIVATE-TOKEN": pat}

    try:
        # Find the GitLab project
        search_name = project.repo_url.rstrip("/").split("/")[-1].removesuffix(".git")
        r = _req.get(f"{api}/projects", params={"search": search_name},
                     headers=headers, timeout=10)
        r.raise_for_status()
        gl_projects = r.json()
        if not gl_projects:
            return {
                "protected": local_protected,
                "branch": branch,
                "synced": False,
                "error": f"GitLab project '{search_name}' not found"
            }
        gl_pid = gl_projects[0]["id"]

        # Check if branch is protected in GitLab
        r = _req.get(
            f"{api}/projects/{gl_pid}/protected_branches/{branch}",
            headers=headers,
            timeout=10
        )
        
        gitlab_protected = r.status_code == 200
        synced = gitlab_protected == local_protected

        # Update local state if out of sync
        if not synced:
            state_service.set_branch_protection(project_id, gitlab_protected)

        return {
            "protected": gitlab_protected,
            "branch": branch,
            "synced": synced,
            "error": None
        }
    except Exception as exc:
        return {
            "protected": local_protected,
            "branch": branch,
            "synced": False,
            "error": str(exc)
        }


@app.get("/projects/{project_id}/gitlab-pipelines")
def get_gitlab_pipeline(project_id: str) -> dict:
    from .services.gitlab_service import _read_pat, _gitlab_host_from_inventory
    import requests as _req

    try:
        project = state_service.get_project(project_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Project not found")

    pat = _read_pat()
    if not pat:
        return {"pipeline": None, "jobs": [], "error": "GitLab PAT not found"}

    host = _gitlab_host_from_inventory(APP_ROOT)
    if not host:
        return {"pipeline": None, "jobs": [], "error": "Cannot resolve GitLab host"}

    api = f"http://{host}/api/v4"
    headers = {"PRIVATE-TOKEN": pat}

    try:
        search_name = project.repo_url.rstrip("/").split("/")[-1].removesuffix(".git")
        r = _req.get(f"{api}/projects", params={"search": search_name}, headers=headers, timeout=10)
        r.raise_for_status()
        gl_projects = r.json()
        if not gl_projects:
            return {"pipeline": None, "jobs": [], "error": f"Project '{search_name}' not found"}
        gl_pid = gl_projects[0]["id"]

        r_pipes = _req.get(f"{api}/projects/{gl_pid}/pipelines", headers=headers, params={"per_page": 1})
        if r_pipes.status_code == 200 and r_pipes.json():
            latest_pipe = r_pipes.json()[0]
            pipe_id = latest_pipe["id"]
            r_jobs = _req.get(f"{api}/projects/{gl_pid}/pipelines/{pipe_id}/jobs", headers=headers)
            jobs = r_jobs.json() if r_jobs.status_code == 200 else []
            return {"pipeline": latest_pipe, "jobs": jobs, "error": None}
        else:
            return {"pipeline": None, "jobs": [], "error": None}
    except Exception as exc:
        return {"pipeline": None, "jobs": [], "error": str(exc)}


@app.get("/gitlab/branches")
def get_gitlab_branches(repo_url: str) -> list[str]:
    """Fetch branches for a given GitLab repository URL."""
    from .services.gitlab_service import _read_pat, _gitlab_host_from_inventory
    import requests as _req

    pat = _read_pat()
    host = _gitlab_host_from_inventory(APP_ROOT)
    if not pat or not host:
        return []

    api = f"http://{host}/api/v4"
    headers = {"PRIVATE-TOKEN": pat}
    search_name = repo_url.rstrip("/").split("/")[-1].removesuffix(".git")

    try:
        r = _req.get(f"{api}/projects", params={"search": search_name}, headers=headers, timeout=5)
        r.raise_for_status()
        gl_projects = r.json()
        if not gl_projects:
            return []
        gl_pid = gl_projects[0]["id"]

        r_branches = _req.get(f"{api}/projects/{gl_pid}/repository/branches", headers=headers, timeout=5)
        r_branches.raise_for_status()
        return [b["name"] for b in r_branches.json()]
    except Exception:
        return []


# ---------------------------------------------------------------------------
# Auth (sign in / sign up)
# ---------------------------------------------------------------------------

@app.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest) -> LoginResponse:
    user = authenticate(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    
    # Ensure user has initialized state (for existing users created before this fix)
    username = user["username"]
    state_service._ensure_user_components(username)
    
    return LoginResponse(
        message="Login successful",
        username=username,
        full_name=user["full_name"] or username,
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