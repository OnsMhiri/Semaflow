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
        """Fetch ArgoCD Applications."""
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
                
                apps.append({
                    "name": meta.get("name", "unknown"),
                    "repo": source.get("repoURL", "unknown"),
                    "path": source.get("path", "unknown"),
                    "sync_status": sync.get("status", "Unknown"),
                    "health_status": health.get("status", "Unknown")
                })
            return {"applications": apps}
        except Exception as e:
            return {"error": "Parse error", "details": str(e)}

    def get_sonarqube_insights(self) -> Dict[str, Any]:
        """Fetch SonarQube Projects using local service curl."""
        inv = self.inv_service.read_inventory()
        password = inv.get("all", {}).get("vars", {}).get("sonarqube_admin_password", "admin")
        user = inv.get("all", {}).get("vars", {}).get("sonarqube_admin_user", "admin")
        
        # Try internal K8s service URL first, then fall back to NodePort
        service_urls = [
            "http://sonarqube-sonarqube.sonarqube.svc.cluster.local:9000",
            "http://localhost:9000",
        ]
        
        last_error = ""
        for base_url in service_urls:
            cmd = (
                f"curl -s --connect-timeout 5 -m 15 "
                f"-u {user}:{password} "
                f"{base_url}/api/projects/search"
            )
            rc, out = self._ssh(cmd)
            
            if rc != 0:
                last_error = out
                continue
            
            # SonarQube may return HTML if it's still starting up
            stripped = out.strip()
            if not stripped or stripped.startswith("<!") or stripped.startswith("<html"):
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
                last_error = "SonarQube returned an unexpected response. It may still be initializing."
                continue
            except Exception as e:
                last_error = str(e)
                continue
        
        return {"error": f"Failed to query SonarQube API: {last_error}"}

    def get_gitlab_insights(self) -> Dict[str, Any]:
        """Fetch GitLab runners."""
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get pods -n gitlab-runner -o json")
        if rc != 0:
            return {"error": "Failed to fetch GitLab runners", "details": out}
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
