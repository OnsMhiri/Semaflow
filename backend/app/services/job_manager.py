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


import json
class JobManager:
    """Runs ansible-playbook executions in background threads and keeps
    their live stdout/stderr available for polling from the API.
    """

    def __init__(self, repo_root: Path, log_dir: Optional[Path] = None):
        self.repo_root = repo_root
        self.log_dir = log_dir or (repo_root / "backend" / "data" / "job_logs")
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.jobs_file = repo_root / "backend" / "data" / "jobs.json"
        self._jobs: Dict[str, Job] = {}
        self._workflows: Dict[str, Workflow] = {}
        self._global_lock = threading.Lock()
        self._load_jobs()

    def _load_jobs(self) -> None:
        if not self.jobs_file.exists():
            return
        try:
            with open(self.jobs_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            for jid, jdata in data.items():
                job = Job(
                    id=jdata["id"],
                    component=jdata["component"],
                    folder=jdata["folder"],
                    command=jdata["command"],
                    status=jdata["status"],
                    return_code=jdata.get("return_code"),
                    started_at=jdata.get("started_at"),
                    finished_at=jdata.get("finished_at"),
                )
                log_file = self.log_dir / f"{job.id}.log"
                if log_file.exists():
                    try:
                        with open(log_file, "r", encoding="utf-8") as lf:
                            job.logs = [line.rstrip('\n') for line in lf]
                    except Exception:
                        pass
                self._jobs[jid] = job
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Failed to load jobs: {e}")

    def _save_jobs(self) -> None:
        try:
            with self._global_lock:
                data = {}
                for jid, job in self._jobs.items():
                    data[jid] = {
                        "id": job.id,
                        "component": job.component,
                        "folder": job.folder,
                        "command": job.command,
                        "status": job.status,
                        "return_code": job.return_code,
                        "started_at": job.started_at,
                        "finished_at": job.finished_at,
                    }
            with open(self.jobs_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    # -- single job -----------------------------------------------------
    def _inventory_arg(self, folder: str) -> List[str]:
        """Return the -i flag with an absolute inventory path so it works
        regardless of the working directory the playbook runs from."""
        return ["-i", str((self.repo_root / "inventory" / "hosts.yml").resolve())]

    def start_job(
        self,
        component: str,
        folder: str,
        playbook: str = "site.yml",
        extra_args: Optional[List[str]] = None,
        on_done: Optional[OnJobDone] = None,
    ) -> str:
        job_id = str(uuid4())[:8]
        inventory_args = self._inventory_arg(folder)
        command_parts = ["ansible-playbook", playbook] + inventory_args + (extra_args or [])
        job = Job(
            id=job_id,
            component=component,
            folder=folder,
            command=" ".join(command_parts),
        )
        with self._global_lock:
            self._jobs[job_id] = job
        self._save_jobs()

        thread = threading.Thread(
            target=self._run_job,
            args=(job, command_parts, on_done),
            daemon=True,
        )
        thread.start()
        return job_id

    def _run_job(
        self,
        job: Job,
        command_parts: List[str],
        on_done: Optional[OnJobDone],
    ) -> None:
        cwd = self.repo_root / job.folder
        job.status = "running"
        job.started_at = _now()
        log_file_path = self.log_dir / f"{job.id}.log"

        try:
            with open(log_file_path, "w", encoding="utf-8") as log_file:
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
            self._save_jobs()
            if on_done:
                on_done(job.component, job.status == "success", job.id)

    def get_job(self, job_id: str) -> Optional[Job]:
        return self._jobs.get(job_id)

    def list_jobs(self, component: Optional[str] = None) -> List[Job]:
        jobs = list(self._jobs.values())
        if component:
            jobs = [j for j in jobs if j.component == component]
        return sorted(jobs, key=lambda j: j.started_at or "", reverse=True)

    # -- workflow (sequential chain of jobs) -----------------------------
    def start_workflow(
        self,
        components: List[str],
        folder_lookup: Dict[str, str],
        on_job_done: Optional[OnJobDone] = None,
    ) -> str:
        workflow_id = str(uuid4())[:8]
        workflow = Workflow(id=workflow_id, components=components)
        with self._global_lock:
            self._workflows[workflow_id] = workflow

        thread = threading.Thread(
            target=self._run_workflow,
            args=(workflow, folder_lookup, on_job_done),
            daemon=True,
        )
        thread.start()
        return workflow_id

    def _run_workflow(
        self,
        workflow: Workflow,
        folder_lookup: Dict[str, str],
        on_job_done: Optional[OnJobDone],
    ) -> None:
        workflow.status = "running"
        for component in workflow.components:
            workflow.current_component = component
            folder = folder_lookup[component]
            inventory_args = self._inventory_arg(folder)
            command_parts = ["ansible-playbook", "site.yml"] + inventory_args
            job_id = str(uuid4())[:8]
            job = Job(
                id=job_id,
                component=component,
                folder=folder,
                command=" ".join(command_parts),
            )
            with self._global_lock:
                self._jobs[job_id] = job
            workflow.job_ids.append(job_id)

            # _run_job is synchronous/blocking here (we are already inside the
            # workflow's own background thread), so on_job_done fires before
            # this call returns.
            self._run_job(job, command_parts, on_job_done)

            if job.status != "success":
                workflow.status = "failed"
                workflow.current_component = None
                return

        workflow.status = "success"
        workflow.current_component = None

    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        return self._workflows.get(workflow_id)
