from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

from .job_manager import JobManager, OnJobDone


class AnsibleService:
    WORKFLOW_FOLDERS: Dict[str, str] = {
        "bootstrap": "ansible-bootstrap",
        "preflight": "ansible-preflight",
        "k8s": "ansible-k8s",
        "longhorn": "ansible-longhorn",
        "gitlab": "ansible-gitlab",
        "argocd": "ansible-argocd",
        "monitoring": "ansible-monitoring",
        "sonarqube": "ansible-sonarqube",
        "reset": "ansible-reset",
    }

    def __init__(self, repo_root: Path, job_manager: JobManager):
        self.repo_root = repo_root
        self.job_manager = job_manager

    def folder_for(self, component: str) -> str:
        folder = self.WORKFLOW_FOLDERS.get(component)
        if not folder:
            raise ValueError(f"Unsupported component: {component}")
        return folder

    def trigger_deploy(
        self,
        component: str,
        extra_args: Optional[List[str]] = None,
        on_done: Optional[OnJobDone] = None,
        ssh_password: Optional[str] = None,
        vm_passwords: Optional[Dict[str, str]] = None,
        ssh_sudo_user: Optional[str] = None,
        vm_sudo_users: Optional[Dict[str, str]] = None,
        owner: str = "",
    ) -> str:
        """Starts a single component's playbook as a background job and
        returns the job id immediately (non-blocking)."""
        folder = self.folder_for(component)
        return self.job_manager.start_job(
            component=component,
            folder=folder,
            extra_args=extra_args,
            on_done=on_done,
            ssh_password=ssh_password,
            vm_passwords=vm_passwords,
            ssh_sudo_user=ssh_sudo_user,
            vm_sudo_users=vm_sudo_users,
            owner=owner,
        )

    def trigger_workflow(self, components: List[str], on_job_done: Optional[OnJobDone] = None, owner: str = "") -> str:
        """Starts a sequential chain of playbooks (e.g. bootstrap -> preflight
        -> k8s) as a background workflow and returns the workflow id."""
        for component in components:
            self.folder_for(component)  # validates every component up-front
        return self.job_manager.start_workflow(
            components=components,
            folder_lookup=self.WORKFLOW_FOLDERS,
            on_job_done=on_job_done,
            owner=owner,
        )