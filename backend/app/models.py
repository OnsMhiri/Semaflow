from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field

DeploymentComponent = Literal[
    "bootstrap",
    "preflight",
    "k8s",
    "longhorn",
    "gitlab",
    "argocd",
    "monitoring",
    "sonarqube",
    "reset",
]

JobStatus = Literal["queued", "running", "success", "failed"]


# ---------------------------------------------------------------------------
# Inventory (cluster creation form)
# ---------------------------------------------------------------------------

class HostSpec(BaseModel):
    name: str
    ip: str


class ToolAssignment(BaseModel):
    gitlab: Optional[str] = None
    sonarqube: Optional[str] = None
    argocd: Optional[str] = None
    monitoring: Optional[str] = None


class InventoryUpdateRequest(BaseModel):
    control_plane: HostSpec
    workers: List[HostSpec] = Field(default_factory=list, min_length=1)
    ssh_user: str = "root"
    ssh_private_key_file: str = "~/.ssh/id_rsa"
    ansible_python_interpreter: str = "/usr/bin/python3"
    tool_assignment: Optional[ToolAssignment] = None


class InventoryResponse(BaseModel):
    raw_yaml: str
    parsed: Dict[str, object]


# ---------------------------------------------------------------------------
# Jobs / Workflows (Ansible executions)
# ---------------------------------------------------------------------------

class JobSummary(BaseModel):
    id: str
    component: str
    folder: str
    status: JobStatus
    return_code: Optional[int] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    line_count: int = 0


class JobDetail(JobSummary):
    command: str
    logs: List[str] = Field(default_factory=list)


class JobLogsResponse(BaseModel):
    job_id: str
    status: JobStatus
    offset: int
    lines: List[str]
    total_lines: int


class ClusterCreateRequest(BaseModel):
    workflow: List[DeploymentComponent] = Field(
        default_factory=lambda: ["bootstrap", "preflight", "k8s"]
    )


class WorkflowRecord(BaseModel):
    id: str
    components: List[str]
    jobs: List[JobSummary]
    status: JobStatus
    current_component: Optional[str] = None


# ---------------------------------------------------------------------------
# Platform / components state
# ---------------------------------------------------------------------------

ComponentStatus = Literal["remaining", "running", "deployed", "failed"]


class ComponentState(BaseModel):
    name: str
    tab: str
    folder: str
    status: ComponentStatus
    description: str
    last_job_id: Optional[str] = None
    last_updated: Optional[str] = None


# ---------------------------------------------------------------------------
# Projects / pipeline
# ---------------------------------------------------------------------------

StageStatus = Literal["pending", "running", "success", "failed"]


class PipelineStage(BaseModel):
    name: str
    status: StageStatus = "pending"
    updated_at: Optional[str] = None
    details: Optional[str] = None


class PipelineIssue(BaseModel):
    stage: str
    title: str
    severity: Literal["low", "medium", "high", "critical"]
    description: str
    remediation: str
    detected_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ProjectCreateRequest(BaseModel):
    name: str
    repo_url: str
    branch: str = "main"
    stages: List[str] = Field(default_factory=lambda: ["build", "test", "deploy"])


class ProjectRecord(BaseModel):
    id: str
    name: str
    repo_url: str
    branch: str
    pipeline: List[PipelineStage]
    issues: List[PipelineIssue]
    created_at: str
    updated_at: str


class StageUpdateRequest(BaseModel):
    status: StageStatus
    details: Optional[str] = None
