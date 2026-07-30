"""
insights_service.py
-----------------
Provides component insights by SSHing into the Kubernetes control plane
and running `kubectl` or `curl` commands to fetch live data (e.g., PVCs, apps).
"""

import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple

from .inventory_service import InventoryService


class InsightsService:
    def __init__(self, inventory_service: InventoryService):
        self.inv_service = inventory_service

    def _get_ssh_params(self) -> Tuple[str, str, str]:
        inv = self.inv_service.read_inventory()
        try:
            k8s      = inv["all"]["children"]["k8s_cluster"]["children"]
            cp_hosts = k8s["control_plane"]["hosts"]
            cp_name  = next(iter(cp_hosts))
            cp_ip    = cp_hosts[cp_name]["ansible_host"]
            vars_    = inv["all"].get("vars", {})
            ssh_user = vars_.get("ansible_user", "root")
            ssh_key  = vars_.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa")
            return cp_ip, ssh_user, ssh_key
        except (KeyError, StopIteration, TypeError):
            raise ValueError("Inventory not configured or invalid")

    def _ssh(self, cmd: str, timeout: int = 30) -> tuple[int, str]:
        try:
            cp_ip, ssh_user, ssh_key = self._get_ssh_params()
        except ValueError as e:
            return 1, str(e)
            
        key_path = str(ssh_key).replace("~", str(Path.home()))
        r = subprocess.run(
            ["ssh", "-i", key_path,
             "-o", "StrictHostKeyChecking=no",
             "-o", "UserKnownHostsFile=/dev/null",
             "-o", "LogLevel=ERROR",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=timeout,
        )
        stdout = r.stdout.strip()
        stderr = r.stderr.strip()
        # Filter out common SSH warning lines that pollute error messages
        if stderr:
            stderr = "\n".join(
                line for line in stderr.splitlines()
                if not line.startswith("Warning: Permanently added")
            ).strip()
        if r.returncode == 0:
            return 0, stdout
        else:
            return r.returncode, f"{stdout}\n{stderr}".strip()

    def get_longhorn_insights(self) -> Dict[str, Any]:
        """Fetch Longhorn Volumes."""
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get volumes.longhorn.io -n longhorn-system -o json")
        if rc != 0:
            return {"error": "Failed to fetch Longhorn volumes", "details": out}
        try:
            data = json.loads(out)
            volumes = []
            for item in data.get("items", []):
                spec = item.get("spec", {})
                status = item.get("status", {})
                meta = item.get("metadata", {})
                
                size_bytes = int(spec.get("size", 0))
                actual_bytes = int(status.get("actualSize", 0))
                
                volumes.append({
                    "name": meta.get("name", "unknown"),
                    "size_gb": round(size_bytes / (1024**3), 2),
                    "actual_size_gb": round(actual_bytes / (1024**3), 2),
                    "state": status.get("state", "Unknown"),
                    "created_at": meta.get("creationTimestamp", "Unknown")
                })
            return {"volumes": volumes}
        except Exception as e:
            return {"error": "Parse error", "details": str(e)}

    def get_argocd_insights(self) -> Dict[str, Any]:
        """Fetch ArgoCD Applications with sync time and destination."""
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get applications.argoproj.io -n argocd -o json")
        if rc != 0:
            return {"error": "Failed to fetch ArgoCD applications", "details": out}
        try:
            data = json.loads(out)
            apps = []
            for item in data.get("items", []):
                spec = item.get("spec", {})
                status = item.get("status", {})
                meta = item.get("metadata", {})
                
                source = spec.get("source", {})
                sync = status.get("sync", {})
                health = status.get("health", {})
                dest = spec.get("destination", {})
                
                # Get the last sync time from operationState
                op_state = status.get("operationState", {})
                finished_at = op_state.get("finishedAt", "")
                if not finished_at:
                    finished_at = status.get("reconciledAt", "")

                # Build the app URL from destination server + namespace
                dest_server = dest.get("server", "")
                dest_ns = dest.get("namespace", "")

                apps.append({
                    "name": meta.get("name", "unknown"),
                    "repo": source.get("repoURL", "unknown"),
                    "path": source.get("path", "unknown"),
                    "sync_status": sync.get("status", "Unknown"),
                    "health_status": health.get("status", "Unknown"),
                    "synced_at": finished_at,
                    "dest_namespace": dest_ns,
                    "dest_server": dest_server,
                })
            return {"applications": apps}
        except Exception as e:
            return {"error": "Parse error", "details": str(e)}

    def get_sonarqube_insights(self) -> Dict[str, Any]:
        """Fetch SonarQube Projects.

        URL resolution strategy (most-to-least reliable):
          1. Static NodePort from ansible-sonarqube/group_vars/all.yml  +
             sonarqube_node worker IP from inventory  — no kubectl needed,
             always reachable from the host via SSH.
          2. NodePort discovered live via kubectl (handles non-default port).
          3. ClusterIP discovered via kubectl (unreachable from host, last resort).
        """
        import yaml as _yaml

        inv = self.inv_service.read_inventory()

        # ── credentials — read from ansible-sonarqube/group_vars/all.yml ────────
        user     = "admin"
        password = "admin"
        try:
            repo_root_creds = Path(__file__).resolve().parents[3]
            gv_creds_path = repo_root_creds / "ansible-sonarqube" / "group_vars" / "all.yml"
            gv_creds = _yaml.safe_load(gv_creds_path.read_text(encoding="utf-8")) or {}

            def _unwrap(val: str, default: str) -> str:
                """Strip Jinja2 default() wrapper; return the plain value."""
                import re as _re
                if not val or not val.strip().startswith("{{"):
                    return val or default
                m = _re.search(r"default\('([^']+)'", val)
                return m.group(1) if m else default

            user     = _unwrap(str(gv_creds.get("sonarqube_admin_user",     user)),     user)
            password = _unwrap(str(gv_creds.get("sonarqube_admin_password", password)), password)
        except Exception:
            pass  # keep defaults admin/admin


        # ── resolve sonarqube_node worker IP ──────────────────────────────────
        sonar_worker_ip: str | None = None
        try:
            sq_node_hosts = inv["all"]["children"]["sonarqube_node"]["hosts"]
            sq_worker_name = next(iter(sq_node_hosts))
            workers = inv["all"]["children"]["k8s_cluster"]["children"]["workers"]["hosts"]
            sonar_worker_ip = workers[sq_worker_name]["ansible_host"]
        except (KeyError, StopIteration, TypeError):
            pass

        # ── read static NodePort from ansible-sonarqube/group_vars/all.yml ───
        static_nodeport: int | None = None
        try:
            repo_root = Path(__file__).resolve().parents[3]
            gv_path = repo_root / "ansible-sonarqube" / "group_vars" / "all.yml"
            gv = _yaml.safe_load(gv_path.read_text(encoding="utf-8")) or {}
            static_nodeport = int(gv.get("sonarqube_nodeport", 0)) or None
        except Exception:
            pass

        service_urls: list[str] = []

        # 1. Static NodePort + known worker IP (fastest, most reliable)
        if sonar_worker_ip and static_nodeport:
            service_urls.append(f"http://{sonar_worker_ip}:{static_nodeport}")

        # 2. NodePort discovered via kubectl (handles custom ports)
        if sonar_worker_ip:
            np_cmd = (
                "KUBECONFIG=~/.kube/config kubectl get svc sonarqube-sonarqube "
                "-n sonarqube -o jsonpath='{.spec.ports[0].nodePort}'"
            )
            rc, np_out = self._ssh(np_cmd)
            if rc == 0:
                clean_np = np_out.strip().strip("'")
                if clean_np and clean_np.isdigit():
                    discovered = f"http://{sonar_worker_ip}:{clean_np}"
                    if discovered not in service_urls:
                        service_urls.append(discovered)

        # 3. ClusterIP via kubectl (only reachable if curl runs inside a pod)
        svc_cmd = (
            "KUBECONFIG=~/.kube/config kubectl get svc sonarqube-sonarqube "
            "-n sonarqube -o jsonpath='{.spec.clusterIP}'"
        )
        rc, svc_ip = self._ssh(svc_cmd)
        if rc == 0:
            clean_ip = svc_ip.strip().strip("'")
            if clean_ip and clean_ip not in ("None", ""):
                service_urls.append(f"http://{clean_ip}:9000")

        if not service_urls:
            return {"error": "Cannot resolve SonarQube URL — check inventory and group_vars"}

        errors: list[str] = []
        for base_url in service_urls:
            # -L  follow redirects (SonarQube may redirect / -> /login)
            # -w  append HTTP status on last line so we can detect 401/403/etc.
            cmd = (
                f"curl -sL --connect-timeout 5 -m 15 "
                f"-u '{user}:{password}' "
                f"-w '\\nHTTP_STATUS:%{{http_code}}' "
                f"'{base_url}/api/projects/search'"
            )
            rc, out = self._ssh(cmd)

            if rc != 0:
                errors.append(f"{base_url}: curl exit {rc} — {(out or 'no output')[:120]}")
                continue

            # Split status line from body
            body = out
            http_status = ""
            if "HTTP_STATUS:" in out:
                parts = out.rsplit("HTTP_STATUS:", 1)
                body = parts[0].strip()
                http_status = parts[1].strip()

            if http_status in ("401", "403"):
                errors.append(
                    f"{base_url}: HTTP {http_status} — wrong credentials "
                    f"(user={user!r}). Check sonarqube_admin_password."
                )
                continue

            if not body:
                errors.append(
                    f"{base_url}: empty body (HTTP {http_status or '?'}) — "
                    "SonarQube may be starting up or behind a redirect loop"
                )
                continue

            if body.startswith("<!") or body.startswith("<html"):
                errors.append(
                    f"{base_url}: HTML response (HTTP {http_status or '?'}) — "
                    "SonarQube is still initialising"
                )
                continue

            try:
                data = json.loads(body)
                if "errors" in data:
                    errors.append(f"{base_url}: API errors — {data['errors']}")
                    continue

                projects = []
                for p in data.get("components", []):
                    projects.append({
                        "key": p.get("key"),
                        "name": p.get("name"),
                        "visibility": p.get("visibility", "unknown"),
                        "lastAnalysisDate": p.get("lastAnalysisDate", "Never"),
                    })
                return {"projects": projects, "total": data.get("paging", {}).get("total", 0)}
            except json.JSONDecodeError:
                errors.append(f"{base_url}: non-JSON (HTTP {http_status or '?'}): {body[:120]}")
                continue
            except Exception as exc:
                errors.append(f"{base_url}: {exc}")
                continue

        detail = " | ".join(errors) if errors else "all URLs exhausted"
        return {"error": f"Failed to query SonarQube API: {detail}"}

    def get_gitlab_insights(self) -> Dict[str, Any]:
        """Fetch GitLab repositories via the GitLab REST API."""
        inv = self.inv_service.read_inventory()
        
        # Resolve GitLab host IP from inventory
        try:
            gl_node = inv["all"]["children"]["gitlab_node"]["hosts"]
            gl_name = next(iter(gl_node))
            workers = inv["all"]["children"]["k8s_cluster"]["children"]["workers"]["hosts"]
            gl_ip = workers[gl_name]["ansible_host"]
        except (KeyError, StopIteration, TypeError):
            return {"error": "GitLab host not found in inventory"}
        
        # Read the PAT token from the control plane
        rc, pat = self._ssh("cat /tmp/gitlab_pat_token.txt 2>/dev/null")
        if rc != 0 or not pat.strip():
            # Fallback: try listing pods instead
            return self._get_gitlab_pods_fallback()
        
        pat = pat.strip()
        
        # Fetch projects via GitLab API
        cmd = (
            f"curl -s --connect-timeout 5 -m 15 "
            f"-H 'PRIVATE-TOKEN: {pat}' "
            f"'http://{gl_ip}/api/v4/projects?per_page=50&order_by=updated_at'"
        )
        rc, out = self._ssh(cmd)
        
        if rc != 0:
            return self._get_gitlab_pods_fallback()
        
        stripped = out.strip()
        if not stripped or stripped.startswith("<!") or stripped.startswith("<html"):
            return {"error": "GitLab is still starting up. Please wait and try again."}
        
        try:
            projects = json.loads(stripped)
            if isinstance(projects, dict) and "error" in projects:
                return {"error": f"GitLab API error: {projects.get('error', 'Unknown')}"}
            
            repos = []
            for p in projects:
                last_activity = p.get("last_activity_at", "Never")
                if "T" in str(last_activity):
                    last_activity = str(last_activity).replace("T", " ").split(".")[0]
                
                owner_info = p.get("owner", {}) or p.get("namespace", {})
                
                repos.append({
                    "name": p.get("name", "unknown"),
                    "path_with_namespace": p.get("path_with_namespace", ""),
                    "web_url": p.get("web_url", ""),
                    "visibility": p.get("visibility", "unknown"),
                    "default_branch": p.get("default_branch", "main"),
                    "last_activity": last_activity,
                    "owner": owner_info.get("name", "") or owner_info.get("full_path", ""),
                    "last_commit_message": (p.get("last_commit", {}) or {}).get("message", ""),
                })
            return {"repos": repos, "total": len(repos)}
        except json.JSONDecodeError:
            return self._get_gitlab_pods_fallback()
        except Exception as e:
            return {"error": f"Parse error: {str(e)}"}

    def _get_gitlab_pods_fallback(self) -> Dict[str, Any]:
        """Fallback: list GitLab runner pods if the API is unavailable."""
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get pods -n gitlab-runner -o json")
        if rc != 0:
            return {"error": "Failed to fetch GitLab data", "details": out}
        try:
            data = json.loads(out)
            runners = []
            for item in data.get("items", []):
                meta = item.get("metadata", {})
                status = item.get("status", {})
                runners.append({
                    "name": meta.get("name", "unknown"),
                    "phase": status.get("phase", "Unknown"),
                    "created_at": meta.get("creationTimestamp", "Unknown")
                })
            return {"runners": runners}
        except Exception as e:
            return {"error": "Parse error", "details": str(e)}

    def get_monitoring_insights(self) -> Dict[str, Any]:
         """Fetch Monitoring alerts (firing)."""
         # Query Prometheus /api/v1/alerts. Don't hardcode the Service name — it's
         # derived from the Helm release name (monitoring_helm_release_name in
         # ansible-monitoring/group_vars/all.yml) and drifts if that ever changes.
         # Instead, discover whichever Service in the monitoring namespace exposes
         # port 9090 (Prometheus's standard port) and use its real name/ClusterIP.
         discover_cmd = (
             "KUBECONFIG=~/.kube/config kubectl get svc -n monitoring -o "
             "jsonpath='{range .items[*]}{.metadata.name}|{.spec.clusterIP}|{.spec.ports[*].port}{\"\\n\"}{end}'"
         )
         rc, out = self._ssh(discover_cmd)

         service_urls = []
         if rc == 0:
             for line in out.strip().splitlines():
                 parts = line.split("|")
                 if len(parts) != 3:
                     continue
                 svc_name, svc_ip, ports = parts
                 if "9090" not in ports.split():
                     continue
                 if svc_ip and svc_ip not in ("None", ""):
                     service_urls.append(f"http://{svc_ip}:9090")
                 # DNS name as a secondary fallback per matching service (works if
                 # this call ever runs from inside a pod instead of the bare host)
                 service_urls.append(f"http://{svc_name}.monitoring.svc.cluster.local:9090")

         if not service_urls:
             return {"error": "Failed to query Prometheus API: no Service in the monitoring namespace exposes port 9090"}

         last_error = ""
         for base_url in service_urls:
             cmd = f"curl -s --connect-timeout 5 -m 15 '{base_url}/api/v1/alerts'"
             rc, out = self._ssh(cmd)
             if rc != 0:
                 last_error = out or f"curl failed for {base_url}"
                 continue

             stripped = out.strip()
             if not stripped:
                 last_error = f"Empty response from {base_url}"
                 continue

             try:
                 data = json.loads(stripped)
             except json.JSONDecodeError:
                 last_error = f"Non-JSON response from {base_url}: {stripped[:100]}"
                 continue

             if data.get("status") != "success":
                 last_error = f"Prometheus returned non-success from {base_url}: {stripped[:200]}"
                 continue

             alerts = data.get("data", {}).get("alerts", [])
             firing = [a for a in alerts if a.get("state") == "firing"]

             formatted_alerts = []
             for a in firing:
                 formatted_alerts.append({
                     "name": a.get("labels", {}).get("alertname", "Unknown"),
                     "severity": a.get("labels", {}).get("severity", "Unknown"),
                     "summary": a.get("annotations", {}).get("summary", ""),
                     "activeAt": a.get("activeAt", "")
                 })

             return {"firing_alerts": formatted_alerts, "total_firing": len(firing)}

         return {"error": f"Failed to query Prometheus API: {last_error}"}