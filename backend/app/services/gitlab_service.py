"""
gitlab_service.py
-----------------
After GitLab CE is deployed, this service:

  1. Reads the root Personal Access Token that the Ansible playbook saved to
     /tmp/gitlab_pat_token.txt on the controller machine.
  2. Reads every user from the Semaflow PostgreSQL database.
  3. Creates a matching GitLab account for each user via the GitLab REST API.
     Accounts that already exist are skipped (idempotent).

The GitLab host IP is resolved from inventory/hosts.yml (gitlab_node group →
the host's ansible_host value).  The plain-text password used when creating
the GitLab account is the same one stored hashed in PostgreSQL — we cannot
recover it, so we generate a temporary one and store it back in the DB in a
new column `gitlab_temp_password`.  On first GitLab login the user will be
prompted to change it.

Environment variables (all optional — sensible defaults for local dev):
    GITLAB_PAT_FILE      /tmp/gitlab_pat_token.txt
    GITLAB_PORT          80
    INVENTORY_PATH       inventory/hosts.yml   (relative to repo root)
"""

from __future__ import annotations

import logging
import os
import secrets
import string
from pathlib import Path
from typing import Optional

import requests
import yaml

from .auth_service import get_all_users, _conn

log = logging.getLogger(__name__)

_PAT_FILE     = os.getenv("GITLAB_PAT_FILE", "/tmp/gitlab_pat_token.txt")
_GITLAB_PORT  = int(os.getenv("GITLAB_PORT", "80"))


# ── helpers ──────────────────────────────────────────────────────────────────

def _read_pat() -> Optional[str]:
    """Read the root PAT written by the Ansible playbook."""
    path = Path(_PAT_FILE)
    if not path.exists():
        log.error("GitLab PAT file not found: %s", _PAT_FILE)
        return None
    token = path.read_text(encoding="utf-8").strip()
    return token or None


def _gitlab_host_from_inventory(repo_root: Path) -> Optional[str]:
    """
    Parse inventory/hosts.yml and return the ansible_host of the gitlab_node.
    Falls back to None if the inventory is missing or incomplete.
    """
    inv_path = repo_root / "inventory" / "hosts.yml"
    if not inv_path.exists():
        return None
    try:
        data = yaml.safe_load(inv_path.read_text(encoding="utf-8")) or {}
        gitlab_hosts = (
            data["all"]["children"]["gitlab_node"]["hosts"]
        )
        # The gitlab_node hosts dict contains one entry like:
        #   worker1: {}
        # We need to look up that worker's ansible_host from k8s_cluster.
        gitlab_worker_name = next(iter(gitlab_hosts.keys()))
        workers = (
            data["all"]["children"]["k8s_cluster"]["children"]["workers"]["hosts"]
        )
        return workers[gitlab_worker_name]["ansible_host"]
    except (KeyError, StopIteration, TypeError) as exc:
        log.warning("Could not resolve GitLab host from inventory: %s", exc)
        return None


def _generate_temp_password() -> str:
    """Generate a secure 16-char temporary password."""
    alphabet = string.ascii_letters + string.digits + "!@#$"
    return "".join(secrets.choice(alphabet) for _ in range(16))


def _ensure_gitlab_temp_password_column() -> None:
    """Add gitlab_temp_password column to users table if it doesn't exist."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                ALTER TABLE users
                ADD COLUMN IF NOT EXISTS gitlab_temp_password VARCHAR(64)
                """
            )
        conn.commit()


def _save_temp_password(user_id: int, temp_password: str) -> None:
    """Persist the temporary GitLab password so the user can retrieve it."""
    with _conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE users SET gitlab_temp_password = %s WHERE id = %s",
                (temp_password, user_id),
            )
        conn.commit()


# ── main entry point ─────────────────────────────────────────────────────────

def provision_gitlab_users(repo_root: Path) -> dict:
    """
    Called automatically after the GitLab deploy job succeeds.

    Returns a summary dict:
        {
            "created":  ["alice", "bob"],
            "skipped":  ["admin"],          # already existed in GitLab
            "failed":   ["charlie"],        # API error
            "error":    None | str          # fatal error before any API calls
        }
    """
    result = {"created": [], "skipped": [], "failed": [], "error": None}

    # ── 1. read PAT ──────────────────────────────────────────────────────────
    pat = _read_pat()
    if not pat:
        result["error"] = f"PAT file missing or empty: {_PAT_FILE}"
        log.error(result["error"])
        return result

    # ── 2. resolve GitLab base URL ───────────────────────────────────────────
    host = _gitlab_host_from_inventory(repo_root)
    if not host:
        result["error"] = "Cannot resolve GitLab host from inventory/hosts.yml"
        log.error(result["error"])
        return result

    port_suffix = f":{_GITLAB_PORT}" if _GITLAB_PORT not in (80, 443) else ""
    scheme      = "https" if _GITLAB_PORT == 443 else "http"
    base_url    = f"{scheme}://{host}{port_suffix}"
    api         = f"{base_url}/api/v4"
    headers     = {"PRIVATE-TOKEN": pat, "Content-Type": "application/json"}

    log.info("Provisioning GitLab users at %s", base_url)

    # ── 3. ensure DB column exists ───────────────────────────────────────────
    try:
        _ensure_gitlab_temp_password_column()
    except Exception as exc:
        result["error"] = f"DB migration failed: {exc}"
        log.error(result["error"])
        return result

    # ── 4. fetch all Semaflow users ──────────────────────────────────────────
    users = get_all_users()
    if not users:
        log.info("No Semaflow users found — nothing to provision")
        return result

    # ── 5. create each user in GitLab ─────────────────────────────────────────
    for user in users:
        username  = user["username"]
        email     = user["email"]
        full_name = user["full_name"] or username

        # check if user already exists in GitLab
        try:
            check = requests.get(
                f"{api}/users",
                params={"username": username},
                headers=headers,
                timeout=15,
            )
            check.raise_for_status()
            if check.json():          # non-empty list → already exists
                log.info("GitLab user '%s' already exists — skipping", username)
                result["skipped"].append(username)
                continue
        except Exception as exc:
            log.warning("Could not check GitLab user '%s': %s", username, exc)
            result["failed"].append(username)
            continue

        # generate a temporary password
        temp_pw = _generate_temp_password()

        try:
            resp = requests.post(
                f"{api}/users",
                headers=headers,
                json={
                    "name":               full_name,
                    "username":           username,
                    "email":              email,
                    "password":           temp_pw,
                    "skip_confirmation":  True,
                    "force_random_password": False,
                    "reset_password":     False,
                },
                timeout=15,
            )
            resp.raise_for_status()
            # persist temp password so the user can find it in the platform
            _save_temp_password(user["id"], temp_pw)
            log.info("Created GitLab account for '%s'", username)
            result["created"].append(username)

        except requests.HTTPError as exc:
            body = exc.response.json() if exc.response else {}
            log.error(
                "Failed to create GitLab user '%s': %s %s",
                username, exc.response.status_code if exc.response else "?", body,
            )
            result["failed"].append(username)
        except Exception as exc:
            log.error("Unexpected error creating GitLab user '%s': %s", username, exc)
            result["failed"].append(username)

    log.info(
        "GitLab provisioning done — created=%s skipped=%s failed=%s",
        result["created"], result["skipped"], result["failed"],
    )
    return result


# ── GitLab project / pipeline proxy ──────────────────────────────────────────

def _gitlab_api(repo_root: Path) -> tuple:
    """
    Return (api_base_url, headers) for GitLab API calls.
    Raises RuntimeError if PAT or host is unavailable.
    """
    pat = _read_pat()
    if not pat:
        raise RuntimeError(f"GitLab PAT file missing or empty: {_PAT_FILE}")

    host = _gitlab_host_from_inventory(repo_root)
    if not host:
        raise RuntimeError("Cannot resolve GitLab host from inventory/hosts.yml")

    port_suffix = f":{_GITLAB_PORT}" if _GITLAB_PORT not in (80, 443) else ""
    scheme = "https" if _GITLAB_PORT == 443 else "http"
    api = f"{scheme}://{host}{port_suffix}/api/v4"
    headers = {"PRIVATE-TOKEN": pat, "Content-Type": "application/json"}
    return api, headers


def list_user_gitlab_projects(repo_root: Path, username: str) -> list:
    """
    List all GitLab projects owned by *username*.
    Uses the `sudo` parameter so the root PAT can impersonate any user.
    Returns a list of dicts: [{id, name, path_with_namespace, http_url_to_repo,
                               default_branch, web_url}, ...]
    """
    api, headers = _gitlab_api(repo_root)
    try:
        resp = requests.get(
            f"{api}/projects",
            params={"owned": "true", "sudo": username, "per_page": 100},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        projects = resp.json()
        return [
            {
                "id": p["id"],
                "name": p["name"],
                "path_with_namespace": p["path_with_namespace"],
                "http_url_to_repo": p["http_url_to_repo"],
                "default_branch": p.get("default_branch", "main"),
                "web_url": p["web_url"],
            }
            for p in projects
        ]
    except Exception as exc:
        log.error("Failed to list GitLab projects for '%s': %s", username, exc)
        return []


def get_gitlab_project_detail(repo_root: Path, gl_project_id: int) -> dict:
    """
    Fetch a single GitLab project by ID.
    Returns {id, name, default_branch, web_url, http_url_to_repo, ...}.
    """
    api, headers = _gitlab_api(repo_root)
    resp = requests.get(
        f"{api}/projects/{gl_project_id}",
        headers=headers,
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def get_gitlab_pipelines(repo_root: Path, gl_project_id: int, per_page: int = 10) -> list:
    """
    Fetch the most recent pipelines for a GitLab project.
    Returns [{id, status, ref, sha, created_at, updated_at, web_url}, ...].
    """
    api, headers = _gitlab_api(repo_root)
    try:
        resp = requests.get(
            f"{api}/projects/{gl_project_id}/pipelines",
            params={"per_page": per_page, "order_by": "updated_at", "sort": "desc"},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        log.error("Failed to fetch pipelines for project %s: %s", gl_project_id, exc)
        return []


def get_gitlab_pipeline_jobs(repo_root: Path, gl_project_id: int, pipeline_id: int) -> list:
    """
    Fetch the jobs (stages) for a specific pipeline run.
    Returns [{id, name, stage, status, created_at, started_at, finished_at, web_url}, ...].
    """
    api, headers = _gitlab_api(repo_root)
    try:
        resp = requests.get(
            f"{api}/projects/{gl_project_id}/pipelines/{pipeline_id}/jobs",
            params={"per_page": 100},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        log.error("Failed to fetch pipeline jobs for project %s pipeline %s: %s",
                  gl_project_id, pipeline_id, exc)
        return []


def get_gitlab_project_branches(repo_root: Path, gl_project_id: int) -> list:
    """
    Fetch all branches for a GitLab project.
    Returns [{name, commit, protected, default, ...}, ...].
    """
    api, headers = _gitlab_api(repo_root)
    try:
        resp = requests.get(
            f"{api}/projects/{gl_project_id}/repository/branches",
            params={"per_page": 100},
            headers=headers,
            timeout=15,
        )
        resp.raise_for_status()
        branches = resp.json()
        return [
            {
                "name": b["name"],
                "protected": b.get("protected", False),
                "default": b.get("default", False),
                "commit": {
                    "id": b["commit"]["id"][:8] if b.get("commit") else "",
                    "message": b["commit"]["message"] if b.get("commit") else "",
                }
            }
            for b in branches
        ]
    except Exception as exc:
        log.error("Failed to fetch branches for project %s: %s", gl_project_id, exc)
        return []
