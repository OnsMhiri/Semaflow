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
    owner: str = ""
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


class DeployRequest(BaseModel):
    """Optional body for POST /deploy/{component}."""
    ssh_password: Optional[str] = None   # (legacy) single VM root password for bootstrap SSH key setup
    vm_passwords: Optional[Dict[str, str]] = None  # per-VM map {ip: password} for bootstrap SSH key setup
    ssh_sudo_user: Optional[str] = None  # (legacy) global fallback non-root sudo user
    vm_sudo_users: Optional[Dict[str, str]] = None  # per-VM map {ip: sudo_username}, e.g. {"10.110.188.91": "cp", "10.110.188.107": "w1"}


class WorkflowRecord(BaseModel):
    id: str
    components: List[str]
    jobs: List[JobSummary]
    status: JobStatus
    owner: str = ""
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
    owner: str = ""
    last_job_id: Optional[str] = None
    last_updated: Optional[str] = None
    verified: bool = False
    verification_details: Optional[str] = None


class GateStatus(BaseModel):
    unlocked: bool
    verified: bool
    reason: Optional[str] = None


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


class DeploymentConfig(BaseModel):
    """ArgoCD deployment configuration"""
    enabled: bool = False
    app_name: Optional[str] = None
    namespace: str = "default"
    port: int = 8000
    target_port: Optional[int] = None  # Container port (defaults to port if not specified)
    replicas: int = 1
    env_vars: Dict[str, str] = Field(default_factory=dict)


class ProjectCreateRequest(BaseModel):
    name: str
    repo_url: str
    branch: str = "main"
    stages: List[str] = Field(default_factory=lambda: ["build", "test", "deploy"])
    protect_branch: bool = False
    owner: str = ""
    deployment: Optional[DeploymentConfig] = None


class ProjectRecord(BaseModel):
    id: str
    name: str
    repo_url: str
    branch: str
    branch_protected: bool = False
    owner: str = ""
    pipeline: List[PipelineStage]
    issues: List[PipelineIssue]
    created_at: str
    updated_at: str
    deployment: Optional[DeploymentConfig] = None


class StageUpdateRequest(BaseModel):
    status: StageStatus
    details: Optional[str] = None


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class SignupRequest(BaseModel):
    username: str
    email: str
    full_name: str
    password: str


class LoginResponse(BaseModel):
    message: str
    username: str
    full_name: str