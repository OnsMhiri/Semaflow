from __future__ import annotations

import subprocess
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional
from uuid import uuid4


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Job:
    id: str
    component: str
    folder: str
    command: str
    owner: str = ""  # Track which user owns this job
    status: str = "queued"  # queued | running | success | failed
    return_code: Optional[int] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    logs: List[str] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def append_log(self, line: str) -> None:
        with self.lock:
            self.logs.append(line)

    def snapshot(self) -> Dict[str, object]:
        with self.lock:
            return {
                "id": self.id,
                "component": self.component,
                "folder": self.folder,
                "command": self.command,
                "owner": self.owner,
                "status": self.status,
                "return_code": self.return_code,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "logs": list(self.logs),
                "line_count": len(self.logs),
            }


@dataclass
class Workflow:
    id: str
    components: List[str]
    job_ids: List[str] = field(default_factory=list)
    status: str = "queued"
    current_component: Optional[str] = None


OnJobDone = Callable[[str, bool, str], None]  # component, success, job_id


class JobManager:
    """Runs ansible-playbook executions in background threads and keeps
    their live stdout/stderr available for polling from the API.
    """

    def __init__(self, repo_root: Path, log_dir: Optional[Path] = None):
        self.repo_root = repo_root
        self.log_dir = log_dir or (repo_root / "backend" / "data" / "job_logs")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self._jobs: Dict[str, Job] = {}
        self._workflows: Dict[str, Workflow] = {}
        self._global_lock = threading.Lock()

    # -- single job -----------------------------------------------------
    def start_job(
        self,
        component: str,
        folder: str,
        playbook: str = "site.yml",
        extra_args: Optional[List[str]] = None,
        on_done: Optional[OnJobDone] = None,
        inventory_path: Optional[str] = None,
        ssh_password: Optional[str] = None,
        vm_passwords: Optional[Dict[str, str]] = None,
        ssh_sudo_user: Optional[str] = None,
        vm_sudo_users: Optional[Dict[str, str]] = None,
        owner: str = "",
    ) -> str:
        job_id = str(uuid4())[:8]
        # Always pass -i explicitly so Ansible picks up the inventory even when
        # ansible.cfg is ignored (WSL world-writable directory warning).
        inv = inventory_path or str(self.repo_root / "inventory" / "hosts.yml")
        command_parts = ["ansible-playbook", "-i", inv, playbook] + (extra_args or [])
        job = Job(
            id=job_id,
            component=component,
            folder=folder,
            command=" ".join(command_parts),
            owner=owner,
        )
        with self._global_lock:
            self._jobs[job_id] = job

        thread = threading.Thread(
            target=self._run_job,
            args=(job, command_parts, on_done, ssh_password, vm_passwords, ssh_sudo_user, vm_sudo_users),
            daemon=True,
        )
        thread.start()
        return job_id

    def _run_job(
        self,
        job: Job,
        command_parts: List[str],
        on_done: Optional[OnJobDone],
        ssh_password: Optional[str] = None,
        vm_passwords: Optional[Dict[str, str]] = None,
        ssh_sudo_user: Optional[str] = None,
        vm_sudo_users: Optional[Dict[str, str]] = None,
    ) -> None:
        cwd = self.repo_root / job.folder
        job.status = "running"
        job.started_at = _now()
        log_file_path = self.log_dir / f"{job.id}.log"

        try:
            with open(log_file_path, "w", encoding="utf-8") as log_file:
                # Pre-step for bootstrap: execute setup_ssh_keys.sh if present
                if job.component == "bootstrap":
                    ssh_script = cwd / "setup_ssh_keys.sh"
                    if not ssh_script.exists():
                        ssh_script = self.repo_root / "setup_ssh_keys.sh"
                    if ssh_script.exists():
                        job.append_log("--- Step 1: Running SSH key generation & VM permissions setup ---")
                        try:
                            import os
                            ssh_env = os.environ.copy()
                            # Legacy single password support
                            if ssh_password:
                                ssh_env["SSH_PASSWORD"] = ssh_password
                            # Per-VM password support: SSH_PASSWORD_<ip_with_dots_as_underscores>
                            if vm_passwords:
                                for ip, pwd in vm_passwords.items():
                                    safe_key = "SSH_PASSWORD_" + ip.replace(".", "_")
                                    ssh_env[safe_key] = pwd
                                # Also set SSH_PASSWORD to the first entry as a fallback
                                if not ssh_password:
                                    first_pwd = next(iter(vm_passwords.values()), "")
                                    if first_pwd:
                                        ssh_env["SSH_PASSWORD"] = first_pwd
                            # Non-root sudo user fallback (when PermitRootLogin=prohibit-password)
                            if ssh_sudo_user:
                                ssh_env["SSH_SUDO_USER"] = ssh_sudo_user
                            # Per-VM sudo username support: SSH_SUDO_USER_<ip_with_dots_as_underscores>
                            # Each VM can use a different login account (e.g. control plane
                            # uses 'cp', worker1 uses 'w1', worker2 uses 'w2').
                            if vm_sudo_users:
                                for ip, user in vm_sudo_users.items():
                                    if not user:
                                        continue
                                    safe_key = "SSH_SUDO_USER_" + ip.replace(".", "_")
                                    ssh_env[safe_key] = user
                            ssh_proc = subprocess.Popen(
                                ["bash", str(ssh_script)],
                                cwd=cwd,
                                stdin=subprocess.DEVNULL,  # prevent read -sp from blocking on inherited tty
                                stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,
                                text=True,
                                bufsize=1,
                                env=ssh_env,
                            )
                            if ssh_proc.stdout:
                                for line in ssh_proc.stdout:
                                    job.append_log(line.rstrip("\n"))
                                    log_file.write(line)
                            ssh_proc.wait()
                        except Exception as ssh_exc:
                            job.append_log(f"Notice: SSH pre-setup script execution note: {ssh_exc}")
                        job.append_log("--- Step 2: Running Ansible Bootstrap Playbook ---")

                process = subprocess.Popen(
                    command_parts,
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                )
                assert process.stdout is not None
                for line in process.stdout:
                    job.append_log(line.rstrip("\n"))
                    log_file.write(line)
                process.wait()
                job.return_code = process.returncode
                job.status = "success" if process.returncode == 0 else "failed"
        except FileNotFoundError as exc:
            job.append_log(f"ERROR: {exc}")
            job.return_code = -1
            job.status = "failed"
        except Exception as exc:  # pragma: no cover - defensive
            job.append_log(f"ERROR: unexpected failure: {exc}")
            job.return_code = -1
            job.status = "failed"
        finally:
            job.finished_at = _now()
            if on_done:
                on_done(job.component, job.status == "success", job.id)

    def get_job(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)

    def list_jobs(self, component: Optional[str] = None, owner: Optional[str] = None) -> List[Job]:
        jobs = list(self._jobs.values())
        if component:
            jobs = [j for j in jobs if j.component == component]
        if owner:
            jobs = [j for j in jobs if j.owner == owner]
        return sorted(jobs, key=lambda j: j.started_at or "", reverse=True)

    # -- workflow (sequential chain of jobs) -----------------------------
    def start_workflow(
        self,
        components: List[str],
        folder_lookup: Dict[str, str],
        on_job_done: Optional[OnJobDone] = None,
        owner: str = "",
    ) -> str:
        workflow_id = str(uuid4())[:8]
        workflow = Workflow(id=workflow_id, components=components)
        with self._global_lock:
            self._workflows[workflow_id] = workflow

        thread = threading.Thread(
            target=self._run_workflow,
            args=(workflow, folder_lookup, on_job_done, owner),
            daemon=True,
        )
        thread.start()
        return workflow_id

    def _run_workflow(
        self,
        workflow: Workflow,
        folder_lookup: Dict[str, str],
        on_job_done: Optional[OnJobDone],
        owner: str = "",
    ) -> None:
        # Always pass -i explicitly so Ansible picks up the inventory even when
        # ansible.cfg is ignored (WSL world-writable directory warning).
        inv = str(self.repo_root / "inventory" / "hosts.yml")
        workflow.status = "running"
        for component in workflow.components:
            workflow.current_component = component
            folder = folder_lookup[component]
            job_id = str(uuid4())[:8]
            job = Job(
                id=job_id,
                component=component,
                folder=folder,
                command=f"ansible-playbook -i {inv} site.yml",
                owner=owner,
            )
            with self._global_lock:
                self._jobs[job_id] = job
            workflow.job_ids.append(job_id)

            # _run_job is synchronous/blocking here (we are already inside the
            # workflow's own background thread), so on_job_done fires before
            # this call returns.
            self._run_job(job, ["ansible-playbook", "-i", inv, "site.yml"], on_job_done)

            if job.status != "success":
                workflow.status = "failed"
                workflow.current_component = None
                return

        workflow.status = "success"
        workflow.current_component = None

    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        return self._workflows.get(workflow_id)