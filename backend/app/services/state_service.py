from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

from ..models import PipelineIssue, PipelineStage, ProjectRecord

# Generic remediation hints keyed by common pipeline stage names. Falls back
# to a sensible default when the stage name isn't recognised.
REMEDIATION_HINTS: Dict[str, str] = {
    "build": "Check the build logs in GitLab CI for compilation/dependency errors and fix the failing job before re-running.",
    "lint": "Run the linter locally, fix the reported style/static-analysis violations, then push again.",
    "test": "Inspect the failing unit/integration tests in the GitLab CI job log and fix the underlying code or test data.",
    "security-scan": "Review the SonarQube quality gate report for vulnerabilities/code smells and address the blocking issues.",
    "sonarqube": "Review the SonarQube quality gate report for vulnerabilities/code smells and address the blocking issues.",
    "package": "Verify the container image build/push step and registry credentials in GitLab CI.",
    "deploy": "Check ArgoCD sync status for the application; look at the pod events/logs on the target namespace for the root cause.",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _remediation_for(stage_name: str) -> str:
    key = stage_name.strip().lower()
    return REMEDIATION_HINTS.get(
        key,
        "Check the GitLab CI job logs for this stage and re-run the pipeline once the root cause is fixed.",
    )


DEFAULT_COMPONENTS: List[Dict[str, object]] = [
    {
        "name": "bootstrap",
        "tab": "cluster",
        "folder": "ansible-bootstrap",
        "status": "remaining",
        "description": "Connectivity & system requirements check",
    },
    {
        "name": "preflight",
        "tab": "cluster",
        "folder": "ansible-preflight",
        "status": "remaining",
        "description": "OS baseline preparation on all VMs",
    },
    {
        "name": "kubernetes_cluster",
        "tab": "cluster",
        "folder": "ansible-k8s",
        "status": "remaining",
        "description": "Kubernetes control plane + workers",
    },
    {
        "name": "longhorn",
        "tab": "storage",
        "folder": "ansible-longhorn",
        "status": "remaining",
        "description": "Distributed storage",
    },
    {
        "name": "gitlab",
        "tab": "gitlab",
        "folder": "ansible-gitlab",
        "status": "remaining",
        "description": "GitLab CE + GitLab Runner",
    },
    {
        "name": "argocd",
        "tab": "argocd",
        "folder": "ansible-argocd",
        "status": "remaining",
        "description": "Argo CD GitOps controller",
    },
    {
        "name": "monitoring",
        "tab": "monitoring",
        "folder": "ansible-monitoring",
        "status": "remaining",
        "description": "Grafana + Prometheus",
    },
    {
        "name": "sonarqube",
        "tab": "sonarqube",
        "folder": "ansible-sonarqube",
        "status": "remaining",
        "description": "SonarQube code quality stack",
    },
    {
        "name": "reset",
        "tab": "reset",
        "folder": "ansible-reset",
        "status": "remaining",
        "description": "Reset / cleanup of the entire platform",
    },
]

# Map a background job's "component" key (used by AnsibleService/JobManager)
# to the component-state entry name tracked here.
JOB_COMPONENT_TO_STATE_NAME: Dict[str, str] = {
    "bootstrap": "bootstrap",
    "preflight": "preflight",
    "k8s": "kubernetes_cluster",
    "longhorn": "longhorn",
    "gitlab": "gitlab",
    "argocd": "argocd",
    "monitoring": "monitoring",
    "sonarqube": "sonarqube",
    "reset": "reset",
}


class StateService:
    def __init__(self, repo_root: Path, data_dir: Optional[Path] = None):
        self.repo_root = repo_root
        self.data_dir = data_dir or (repo_root / "backend" / "data")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.data_dir / "state.json"
        self._lock = threading.Lock()

        self.component_states: List[Dict[str, object]] = [dict(c) for c in DEFAULT_COMPONENTS]
        self.projects: Dict[str, ProjectRecord] = {}

        self._load()

    # -- persistence ------------------------------------------------------
    def _load(self) -> None:
        if not self.state_file.exists():
            self._save()
            return
        try:
            raw = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return

        components_by_name = {c["name"]: c for c in self.component_states}
        for saved in raw.get("components", []):
            if saved.get("name") in components_by_name:
                components_by_name[saved["name"]].update(saved)

        for project_dict in raw.get("projects", {}).values():
            try:
                project = ProjectRecord(**project_dict)
                self.projects[project.id] = project
            except Exception:  # pragma: no cover - defensive against schema drift
                continue

    def _save(self) -> None:
        payload = {
            "components": self.component_states,
            "projects": {pid: json.loads(p.model_dump_json()) for pid, p in self.projects.items()},
        }
        self.state_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    # -- component / job status -------------------------------------------
    def mark_running(self, job_component: str, job_id: str) -> None:
        self._update_component_status(job_component, "running", job_id)

    def mark_job_result(self, job_component: str, success: bool, job_id: str) -> None:
        self._update_component_status(job_component, "deployed" if success else "failed", job_id)

    def _update_component_status(self, job_component: str, status: str, job_id: str) -> None:
        state_name = JOB_COMPONENT_TO_STATE_NAME.get(job_component)
        if not state_name:
            return
        with self._lock:
            for item in self.component_states:
                if item["name"] == state_name:
                    item["status"] = status
                    item["last_job_id"] = job_id
                    item["last_updated"] = _now()
                    break
            self._save()

    def get_platform_status(self) -> Dict[str, object]:
        deployed = [item for item in self.component_states if item["status"] == "deployed"]
        remaining = [item for item in self.component_states if item["status"] != "deployed"]

        return {
            "deployed": deployed,
            "remaining": remaining,
            "summary": {
                "deployed_count": len(deployed),
                "remaining_count": len(remaining),
                "total": len(self.component_states),
            },
        }

    def get_component(self, component_name: str) -> Optional[dict]:
        for item in self.component_states:
            if item["name"] == component_name:
                return item
        return None

    # -- projects / pipeline -----------------------------------------------
    def list_projects(self) -> List[ProjectRecord]:
        return list(self.projects.values())

    def create_project(self, name: str, repo_url: str, branch: str, stages: List[str]) -> ProjectRecord:
        project_id = str(uuid4())[:8]
        now = _now()
        pipeline = [PipelineStage(name=stage, status="pending", updated_at=now) for stage in stages]
        project = ProjectRecord(
            id=project_id,
            name=name,
            repo_url=repo_url,
            branch=branch,
            pipeline=pipeline,
            issues=[],
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self.projects[project_id] = project
            self._save()
        return project

    def get_project(self, project_id: str) -> ProjectRecord:
        return self.projects[project_id]

    def update_stage(
        self, project_id: str, stage_name: str, status: str, details: Optional[str] = None
    ) -> ProjectRecord:
        project = self.projects[project_id]
        now = _now()
        found = False
        for stage in project.pipeline:
            if stage.name == stage_name:
                stage.status = status  # type: ignore[assignment]
                stage.updated_at = now
                stage.details = details
                found = True
                break
        if not found:
            raise KeyError(f"Stage '{stage_name}' not found in project {project_id}")

        project.issues = self._recompute_issues(project)
        project.updated_at = now

        with self._lock:
            self.projects[project_id] = project
            self._save()
        return project

    def _recompute_issues(self, project: ProjectRecord) -> List[PipelineIssue]:
        issues: List[PipelineIssue] = []
        for stage in project.pipeline:
            if stage.status == "failed":
                issues.append(
                    PipelineIssue(
                        stage=stage.name,
                        title=f"Stage '{stage.name}' failed",
                        severity="high",
                        description=stage.details or f"The '{stage.name}' stage did not complete successfully.",
                        remediation=_remediation_for(stage.name),
                    )
                )
        return issues
