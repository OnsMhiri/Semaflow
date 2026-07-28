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
        """Fetch SonarQube Projects — uses NodePort for reliable access."""
        inv = self.inv_service.read_inventory()
        password = inv.get("all", {}).get("vars", {}).get("sonarqube_admin_password", "admin")
        user = inv.get("all", {}).get("vars", {}).get("sonarqube_admin_user", "admin")
        
        # Build list of URLs to try, starting with the most reliable
        service_urls = []
        
        # 1. Try NodePort approach: get worker IP + NodePort (most reliable)
        try:
            # Get any worker IP from inventory
            workers = inv["all"]["children"]["k8s_cluster"]["children"]["workers"]["hosts"]
            worker_name = next(iter(workers))
            worker_ip = workers[worker_name]["ansible_host"]
            
            # Get the NodePort via kubectl
            np_cmd = (
                "KUBECONFIG=~/.kube/config kubectl get svc sonarqube-sonarqube "
                "-n sonarqube -o jsonpath='{.spec.ports[0].nodePort}'"
            )
            rc, np = self._ssh(np_cmd)
            if rc == 0 and np.strip().strip("'"):
                clean_np = np.strip().strip("'")
                service_urls.append(f"http://{worker_ip}:{clean_np}")
        except (KeyError, StopIteration, TypeError):
            pass
        
        # 2. Try ClusterIP (discovered dynamically)
        svc_cmd = (
            "KUBECONFIG=~/.kube/config kubectl get svc sonarqube-sonarqube "
            "-n sonarqube -o jsonpath='{.spec.clusterIP}'"
        )
        rc, svc_ip = self._ssh(svc_cmd)
        if rc == 0 and svc_ip and svc_ip.strip().strip("'") not in ("None", "", "''"):
            clean_ip = svc_ip.strip().strip("'")
            service_urls.append(f"http://{clean_ip}:9000")
        
        # 3. Fallback DNS names
        service_urls.extend([
            "http://sonarqube-sonarqube.sonarqube.svc.cluster.local:9000",
        ])
        
        last_error = ""
        for base_url in service_urls:
            cmd = (
                f"curl -s --connect-timeout 5 -m 15 "
                f"-u {user}:{password} "
                f"'{base_url}/api/projects/search'"
            )
            rc, out = self._ssh(cmd)
            
            if rc != 0:
                last_error = out or f"curl failed for {base_url}"
                continue
            
            # SonarQube may return HTML if it's still starting up
            stripped = out.strip()
            if not stripped:
                last_error = f"Empty response from {base_url}"
                continue
            if stripped.startswith("<!") or stripped.startswith("<html"):
                last_error = "SonarQube is still starting up. Please wait a moment and try again."
                continue
            
            try:
                data = json.loads(stripped)
                if "errors" in data:
                    last_error = str(data.get("errors"))
                    continue
                     
                projects = []
                for p in data.get("components", []):
                    projects.append({
                        "key": p.get("key"),
                        "name": p.get("name"),
                        "visibility": p.get("visibility", "unknown"),
                        "lastAnalysisDate": p.get("lastAnalysisDate", "Never")
                    })
                return {"projects": projects, "total": data.get("paging", {}).get("total", 0)}
            except json.JSONDecodeError:
                last_error = f"Non-JSON response from {base_url}: {stripped[:100]}"
                continue
            except Exception as e:
                last_error = str(e)
                continue
        
        return {"error": f"Failed to query SonarQube API: {last_error}"}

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
         # Query Prometheus /api/v1/alerts
         cmd = "curl -s http://monitoring-kube-prometheus-prometheus.monitoring.svc.cluster.local:9090/api/v1/alerts"
         rc, out = self._ssh(cmd)
         if rc != 0:
             return {"error": "Failed to query Prometheus API", "details": out}
         try:
             data = json.loads(out)
             if data.get("status") != "success":
                 return {"error": "Prometheus returned non-success", "details": out}
             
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
         except Exception as e:
             return {"error": "Parse error", "details": str(e)}
