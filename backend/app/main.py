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
    ProjectCreateRequest,
    ProjectRecord,
    StageUpdateRequest,
    WorkflowRecord,
)
from .services.ansible_service import AnsibleService
from .services.inventory_service import InventoryService
from .services.job_manager import JobManager
from .services.state_service import StateService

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


def _job_to_summary(job) -> JobSummary:
    snap = job.snapshot()
    return JobSummary(
        id=snap["id"],
        component=snap["component"],
        folder=snap["folder"],
        status=snap["status"],
        return_code=snap["return_code"],
        started_at=snap["started_at"],
        finished_at=snap["finished_at"],
        line_count=snap["line_count"],
    )


def _on_job_done(component: str, success: bool, job_id: str) -> None:
    state_service.mark_job_result(component, success, job_id)


def _start_job_and_mark_running(component: str) -> str:
    job_id = ansible_service.trigger_deploy(component, on_done=_on_job_done)
    state_service.mark_running(component, job_id)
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
def create_cluster(request: ClusterCreateRequest) -> WorkflowRecord:
    try:
        workflow_id = ansible_service.trigger_workflow(request.workflow, on_job_done=_on_job_done)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    for component in request.workflow:
        state_service.mark_running(component, job_id="pending")

    workflow = job_manager.get_workflow(workflow_id)
    return WorkflowRecord(
        id=workflow_id,
        components=request.workflow,
        jobs=[],
        status=workflow.status if workflow else "queued",
        current_component=workflow.current_component if workflow else None,
    )


@app.get("/workflows/{workflow_id}", response_model=WorkflowRecord)
def get_workflow(workflow_id: str) -> WorkflowRecord:
    workflow = job_manager.get_workflow(workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found")

    jobs = [
        _job_to_summary(job_manager.get_job(jid))
        for jid in workflow.job_ids
        if job_manager.get_job(jid) is not None
    ]
    return WorkflowRecord(
        id=workflow.id,
        components=workflow.components,
        jobs=jobs,
        status=workflow.status,
        current_component=workflow.current_component,
    )


# ---------------------------------------------------------------------------
# Per-tool deployment (GitLab / SonarQube / ArgoCD / Longhorn / Monitoring)
# ---------------------------------------------------------------------------

@app.post("/deploy/{component}", response_model=JobSummary)
def deploy_component(component: DeploymentComponent) -> JobSummary:
    try:
        job_id = _start_job_and_mark_running(component)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    job = job_manager.get_job(job_id)
    return _job_to_summary(job)


# ---------------------------------------------------------------------------
# Jobs (background ansible-playbook executions, with live logs)
# ---------------------------------------------------------------------------

@app.get("/jobs", response_model=List[JobSummary])
def list_jobs(component: Optional[str] = Query(default=None)) -> List[JobSummary]:
    return [_job_to_summary(job) for job in job_manager.list_jobs(component=component)]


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
def platform_status() -> dict:
    return state_service.get_platform_status()


@app.get("/components", response_model=List[ComponentState])
def list_components() -> List[ComponentState]:
    return [ComponentState(**c) for c in state_service.component_states]


@app.get("/components/{component_name}", response_model=ComponentState)
def get_component(component_name: str) -> ComponentState:
    component = state_service.get_component(component_name)
    if component is None:
        raise HTTPException(status_code=404, detail="Component not found")
    return ComponentState(**component)


# ---------------------------------------------------------------------------
# Projects & pipeline (Tab "Projet")
# ---------------------------------------------------------------------------

@app.get("/projects", response_model=List[ProjectRecord])
def list_projects() -> List[ProjectRecord]:
    return state_service.list_projects()


@app.post("/projects", response_model=ProjectRecord)
def create_project(request: ProjectCreateRequest) -> ProjectRecord:
    return state_service.create_project(
        name=request.name,
        repo_url=request.repo_url,
        branch=request.branch,
        stages=request.stages,
    )


@app.get("/projects/{project_id}", response_model=ProjectRecord)
def get_project(project_id: str) -> ProjectRecord:
    try:
        return state_service.get_project(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Project not found") from exc


@app.patch("/projects/{project_id}/stages/{stage_name}", response_model=ProjectRecord)
def update_stage(project_id: str, stage_name: str, request: StageUpdateRequest) -> ProjectRecord:
    try:
        return state_service.update_stage(
            project_id, stage_name, status=request.status, details=request.details
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
