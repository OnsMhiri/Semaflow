"""
health_service.py
-----------------
Provides component health checks by SSHing into the Kubernetes control plane
and running `kubectl` commands to verify that deployments are actually
running and ready, not just "deployed" by Ansible.
"""

import json
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple

from .inventory_service import InventoryService


class HealthService:
    def __init__(self, inventory_service: InventoryService):
        self.inv_service = inventory_service

    def _get_ssh_params(self) -> Tuple[str, str, str]:
        """Returns (cp_ip, ssh_user, ssh_key_path). Raises ValueError if missing."""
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
        """Run a command on the control plane via SSH."""
        try:
            cp_ip, ssh_user, ssh_key = self._get_ssh_params()
        except ValueError as e:
            return 1, str(e)
            
        key_path = str(ssh_key).replace("~", str(Path.home()))
        r = subprocess.run(
            ["ssh", "-i", key_path,
             "-o", "StrictHostKeyChecking=no",
             "-o", "UserKnownHostsFile=/dev/null",
             "-o", "ConnectTimeout=8",
             f"{ssh_user}@{cp_ip}", cmd],
            capture_output=True, text=True, timeout=timeout,
        )
        stdout = r.stdout.strip()
        stderr = r.stderr.strip()
        if r.returncode == 0:
            return 0, stdout
        else:
            return r.returncode, f"{stdout}\n{stderr}".strip()

    def check_k8s_health(self) -> Dict[str, Any]:
        """
        Verify all nodes are Ready and metrics-server is responding.
        """
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get nodes -o json")
        if rc != 0:
            return {"verified": False, "error": "Failed to get nodes", "details": out}

        try:
            nodes_json = json.loads(out)
        except Exception:
            return {"verified": False, "error": "Invalid JSON from kubectl", "details": out[:200]}

        items = nodes_json.get("items", [])
        if not items:
            return {"verified": False, "error": "No nodes found in cluster", "details": ""}

        all_ready = True
        ready_count = 0
        nodes = []
        for item in items:
            name = item["metadata"]["name"]
            conds = {c["type"]: c["status"] for c in item["status"].get("conditions", [])}
            ready = conds.get("Ready", "Unknown") == "True"
            if ready:
                ready_count += 1
            else:
                all_ready = False
            nodes.append({"name": name, "ready": ready})

        # Check metrics server
        rc, top_out = self._ssh("KUBECONFIG=~/.kube/config kubectl top nodes --no-headers")
        metrics_available = rc == 0 and "CPU(cores)" not in top_out and len(top_out.strip()) > 0

        verified = all_ready and metrics_available

        error_msg = None
        if not all_ready:
            error_msg = f"Only {ready_count}/{len(items)} nodes are Ready"
        elif not metrics_available:
            error_msg = "Metrics server is not responding (kubectl top nodes failed)"

        return {
            "verified": verified,
            "all_ready": all_ready,
            "metrics_available": metrics_available,
            "expected_count": len(items),
            "ready_count": ready_count,
            "nodes": nodes,
            "error": error_msg,
            "details": top_out if not metrics_available else "OK"
        }

    def check_longhorn_health(self) -> Dict[str, Any]:
        """
        Verify longhorn pods are Running and storage class exists.
        """
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get pods -n longhorn-system --field-selector=status.phase!=Running -o name")
        if rc != 0:
             return {"verified": False, "error": "Failed to check pods", "details": out}
        
        # If output is not empty, some pods are not running
        pods_running = len(out.strip()) == 0
        
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get sc longhorn")
        storage_class = rc == 0
        
        verified = pods_running and storage_class
        
        error_msg = None
        if not pods_running:
            error_msg = "Some Longhorn pods are not Running"
        elif not storage_class:
            error_msg = "Longhorn StorageClass is not available"
            
        return {
            "verified": verified,
            "pods_running": pods_running,
            "storage_class": storage_class,
            "error": error_msg,
            "details": "OK" if verified else ""
        }

    def check_argocd_health(self) -> Dict[str, Any]:
        """
        Verify ArgoCD server pod is running and service exists.
        """
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get pods -n argocd -l app.kubernetes.io/name=argocd-server --field-selector=status.phase=Running -o name")
        if rc != 0:
             return {"verified": False, "error": "Failed to check pods", "details": out}
             
        pods_running = len(out.strip()) > 0
        
        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get svc argocd-server -n argocd")
        server_reachable = rc == 0
        
        verified = pods_running and server_reachable
        
        error_msg = None
        if not pods_running:
            error_msg = "ArgoCD server pod is not Running"
        elif not server_reachable:
            error_msg = "ArgoCD server service is missing"
            
        return {
            "verified": verified,
            "pods_running": pods_running,
            "server_reachable": server_reachable,
            "error": error_msg,
            "details": "OK" if verified else ""
        }

    def check_sonarqube_health(self) -> Dict[str, Any]:
        """
        Verify SonarQube pod is running (and ready) and service exists.
        """
        rc, out = self._ssh(
            "KUBECONFIG=~/.kube/config kubectl get pods -n sonarqube -l app=sonarqube "
            "-o jsonpath='{range .items[*]}{.status.phase}:{.status.containerStatuses[0].ready}{\"\\n\"}{end}'"
        )
        if rc != 0:
             return {"verified": False, "error": "Failed to check pods", "details": out}

        # A pod can be phase=Running with its container not yet Ready (still starting up,
        # e.g. DB migration on first boot) — only count it once both are true.
        pods_running = any(
            line.strip() == "Running:true" for line in out.strip().splitlines()
        )

        rc, out = self._ssh("KUBECONFIG=~/.kube/config kubectl get svc sonarqube-sonarqube -n sonarqube")
        service_ok = rc == 0
        
        verified = pods_running and service_ok
        
        error_msg = None
        if not pods_running:
            error_msg = "SonarQube pod is not Running/Ready"
        elif not service_ok:
            error_msg = "SonarQube service is missing"
            
        return {
            "verified": verified,
            "pods_running": pods_running,
            "service_ok": service_ok,
            "error": error_msg,
            "details": "OK" if verified else ""
        }

    def check_monitoring_health(self) -> Dict[str, Any]:
        """
        Verify Prometheus and Grafana pods are running.
        """
        rc, out_prom = self._ssh("KUBECONFIG=~/.kube/config kubectl get pods -n monitoring -l app.kubernetes.io/name=prometheus --field-selector=status.phase=Running -o name")
        rc2, out_graf = self._ssh("KUBECONFIG=~/.kube/config kubectl get pods -n monitoring -l app.kubernetes.io/name=grafana --field-selector=status.phase=Running -o name")
        
        if rc != 0 or rc2 != 0:
             return {"verified": False, "error": "Failed to check pods", "details": f"{out_prom} {out_graf}"}
             
        prometheus_ok = len(out_prom.strip()) > 0
        grafana_ok = len(out_graf.strip()) > 0
        
        verified = prometheus_ok and grafana_ok
        
        error_msg = None
        if not prometheus_ok and not grafana_ok:
            error_msg = "Prometheus and Grafana pods are not Running"
        elif not prometheus_ok:
            error_msg = "Prometheus pod is not Running"
        elif not grafana_ok:
            error_msg = "Grafana pod is not Running"
            
        return {
            "verified": verified,
            "prometheus_ok": prometheus_ok,
            "grafana_ok": grafana_ok,
            "error": error_msg,
            "details": "OK" if verified else ""
        }