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
        "name": "kubernetes_cluster",
        "tab": "cluster",
        "folder": "ansible-k8s",
        "status": "remaining",
        "description": "Kubernetes control plane + workers (includes OS prep)",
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

        # Load saved components - preserve all persisted user data
        loaded_components = raw.get("components", [])
        if loaded_components:
            self.component_states = loaded_components
        # If no components were saved, keep the default ones (for backward compatibility)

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

    # -- component / job status (per-user) --------------------------------
    def mark_running(self, job_component: str, job_id: str, owner: str = "") -> None:
        if not owner:
            raise ValueError("owner is required for tenant isolation")
        self._update_component_status(job_component, "running", job_id, owner)

    def mark_job_result(self, job_component: str, success: bool, job_id: str, owner: str = "") -> None:
        if not owner:
            raise ValueError("owner is required for tenant isolation")
        self._update_component_status(job_component, "deployed" if success else "failed", job_id, owner)

    def mark_verified(self, component_name: str, verified: bool, details: Optional[str] = None, owner: str = "") -> None:
        if not owner:
            raise ValueError("owner is required for tenant isolation")
        with self._lock:
            for item in self.component_states:
                if item["name"] == component_name and item.get("owner", "") == owner:
                    item["verified"] = verified
                    item["verification_details"] = details
                    self._save()
                    break

    def _update_component_status(self, job_component: str, status: str, job_id: str, owner: str = "") -> None:
        state_name = JOB_COMPONENT_TO_STATE_NAME.get(job_component)
        if not state_name:
            return
        with self._lock:
            # find or create user's component
            found = False
            for item in self.component_states:
                if item["name"] == state_name and item.get("owner", "") == owner:
                    item["status"] = status
                    item["last_job_id"] = job_id
                    item["last_updated"] = _now()
                    if status != "deployed":
                        item["verified"] = False
                    found = True
                    break
            if not found:
                # create new component entry for this user
                template = next((c for c in DEFAULT_COMPONENTS if c["name"] == state_name), None)
                if template:
                    new_item = dict(template)
                    new_item["owner"] = owner
                    new_item["status"] = status
                    new_item["last_job_id"] = job_id
                    new_item["last_updated"] = _now()
                    new_item["verified"] = False
                    self.component_states.append(new_item)
            self._save()

    def get_platform_status(self, owner: Optional[str] = None) -> Dict[str, object]:
        """Get platform status for a specific owner. Owner is required for tenant isolation."""
        if not owner:  # Catches both None and empty string
            raise ValueError("owner is required for tenant isolation")
        
        # Ensure user has all default components
        self._ensure_user_components(owner)
        
        # Filter by exact owner match
        components = [item for item in self.component_states if item.get("owner") == owner]
        
        deployed = [item for item in components if item["status"] == "deployed"]
        remaining = [item for item in components if item["status"] != "deployed"]

        return {
            "deployed": deployed,
            "remaining": remaining,
            "summary": {
                "deployed_count": len(deployed),
                "remaining_count": len(remaining),
                "total": len(components),
            },
        }

    def get_component(self, component_name: str, owner: Optional[str] = None) -> Optional[dict]:
        """
        Get a component for a specific owner. Owner is required for tenant isolation.
        If component doesn't exist for this owner, return None (will be auto-created on first use).
        """
        if not owner:  # Catches both None and empty string
            raise ValueError("owner is required for tenant isolation - cannot query global components")
        
        for item in self.component_states:
            if item["name"] == component_name and item.get("owner") == owner:
                return item
        
        # Component doesn't exist for this user - auto-create it
        return self._create_user_component(component_name, owner)
    
    def list_components(self, owner: Optional[str] = None) -> List[dict]:
        """
        List all components for a specific owner. Owner is required for tenant isolation.
        Auto-creates default components if user doesn't have any yet.
        """
        if not owner:  # Catches both None and empty string
            raise ValueError("owner is required for tenant isolation - cannot list global components")
        
        # Ensure user has all default components
        self._ensure_user_components(owner)
        
        # Filter by exact owner match (not empty string fallback)
        components = [item for item in self.component_states if item.get("owner") == owner]
        return components
    
    def get_gate_status(self, owner: str) -> Dict[str, dict]:
        """
        Evaluate the dependency chain for components and return their gate status.
        """
        if not owner:
            raise ValueError("owner is required for tenant isolation")
            
        components = {c["name"]: c for c in self.list_components(owner)}
        
        def is_verified(name: str) -> bool:
            return components.get(name, {}).get("verified", False)
            
        k8s_verified = is_verified("kubernetes_cluster")
        longhorn_verified = is_verified("longhorn")
        
        gates = {
            "kubernetes_cluster": {
                "unlocked": True,
                "verified": k8s_verified,
                "reason": None
            },
            "argocd": {
                "unlocked": k8s_verified,
                "verified": is_verified("argocd"),
                "reason": "Kubernetes not verified" if not k8s_verified else None
            },
            "longhorn": {
                "unlocked": k8s_verified,
                "verified": longhorn_verified,
                "reason": "Kubernetes not verified" if not k8s_verified else None
            },
            "sonarqube": {
                "unlocked": longhorn_verified,
                "verified": is_verified("sonarqube"),
                "reason": "Longhorn not verified" if not longhorn_verified else None
            },
            "monitoring": {
                "unlocked": longhorn_verified,
                "verified": is_verified("monitoring"),
                "reason": "Longhorn not verified" if not longhorn_verified else None
            }
        }
        return gates

    
    def reset_user_components(self, owner: str = "") -> None:
        """Reset all components for a specific user back to not_deployed status."""
        if not owner:
            raise ValueError("owner is required for tenant isolation")
        
        with self._lock:
            # Remove all component states for this user
            self.component_states = [
                item for item in self.component_states 
                if item.get("owner") != owner
            ]
            self._save()
    
    def _ensure_user_components(self, owner: str) -> None:
        """
        Ensure user has all default components initialized.
        Creates missing components with 'remaining' status.
        This is called on login and when listing/getting platform status.
        """
        if not owner:
            return
        
        existing_names = {
            item["name"] for item in self.component_states 
            if item.get("owner") == owner
        }
        
        created = False
        with self._lock:
            for template in DEFAULT_COMPONENTS:
                if template["name"] not in existing_names:
                    new_item = dict(template)
                    new_item["owner"] = owner
                    new_item["last_updated"] = _now()
                    new_item["verified"] = False  # Initialize verification status
                    self.component_states.append(new_item)
                    created = True
            
            if created:
                self._save()
                import logging
                logging.info(f"Initialized {len([t for t in DEFAULT_COMPONENTS if t['name'] not in existing_names])} components for user: {owner}")
    
    def _create_user_component(self, component_name: str, owner: str) -> Optional[dict]:
        """
        Create a single component for a user if it doesn't exist.
        Returns the created component or None if template not found.
        """
        if not owner:
            return None
        
        # Find template
        template = next((c for c in DEFAULT_COMPONENTS if c["name"] == component_name), None)
        if not template:
            return None
        
        new_item = dict(template)
        new_item["owner"] = owner
        new_item["last_updated"] = _now()
        
        with self._lock:
            self.component_states.append(new_item)
            self._save()
        
        return new_item

    # -- projects / pipeline -----------------------------------------------
    def list_projects(self, owner: Optional[str] = None) -> List[ProjectRecord]:
        projects = list(self.projects.values())
        if owner:
            projects = [p for p in projects if p.owner == owner]
        return projects

    def create_project(self, name: str, repo_url: str, branch: str,
                       stages: List[str], protect_branch: bool = False,
                       owner: str = "", deployment: Optional["DeploymentConfig"] = None) -> ProjectRecord:
        project_id = str(uuid4())[:8]
        now = _now()
        pipeline = [PipelineStage(name=stage, status="pending", updated_at=now) for stage in stages]
        project = ProjectRecord(
            id=project_id,
            name=name,
            repo_url=repo_url,
            branch=branch,
            branch_protected=protect_branch,
            owner=owner,
            pipeline=pipeline,
            issues=[],
            created_at=now,
            updated_at=now,
            deployment=deployment,
        )
        with self._lock:
            self.projects[project_id] = project
            self._save()
        return project

    def set_branch_protection(self, project_id: str, protected: bool) -> ProjectRecord:
        project = self.projects[project_id]
        project.branch_protected = protected
        project.updated_at = _now()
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
