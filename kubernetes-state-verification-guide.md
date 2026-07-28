# Kubernetes State Verification Guide — Step by Step

> **Project:** Internship-Devops  
> **Cluster:** 1 Control-Plane (192.168.50.10) + 2 Workers (192.168.50.11, 192.168.50.12)  
> **Stack:** kubeadm + containerd + Calico CNI + metrics-server + Longhorn + ArgoCD + kube-prometheus-stack (Grafana/Prometheus) + SonarQube + GitLab CE (on worker1, systemd)

---

## 1. Cluster Nodes Health

Check that all 3 nodes are **Ready** and have the correct roles:

```bash
kubectl get nodes -o wide
```

**Expected output (example):**

| NAME           | STATUS | ROLES           | VERSION   | INTERNAL-IP    |
|----------------|--------|-----------------|-----------|----------------|
| controlplane   | Ready  | control-plane   | v1.32.x   | 192.168.50.10  |
| worker1        | Ready  | <none>          | v1.32.x   | 192.168.50.11  |
| worker2        | Ready  | <none>          | v1.32.x   | 192.168.50.12  |

### Detailed node info (resource usage, Kubelet version, OS):

```bash
kubectl describe nodes
```

### Verify node conditions (DiskPressure, MemoryPressure, PIDPressure):

```bash
kubectl get nodes -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.status.conditions[?(@.type=="Ready")].status}{"\t"}{.status.conditions[?(@.type=="DiskPressure")].status}{"\t"}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}{end}'
```

All conditions should show **False** for pressure metrics and **True** for Ready.

---

## 2. Core Kubernetes System Pods

### 2.1 All system pods in `kube-system`

```bash
kubectl get pods -n kube-system -o wide
```

**Critical pods that must be Running:**
- `coredns-*` (x2) — DNS resolution inside the cluster
- `etcd-*` (x1) — cluster data store
- `kube-apiserver-*` (x1) — API server
- `kube-controller-manager-*` (x1) — controller manager
- `kube-scheduler-*` (x1) — scheduler
- `kube-proxy-*` (x3) — one per node
- `calico-*` — Calico CNI pods (node, kube-controllers)

### 2.2 Verify all pods are in `Running` or `Completed` state

```bash
kubectl get pods -n kube-system --field-selector=status.phase!=Running --field-selector=status.phase!=Succeeded
```

This should return **no resources** if everything is healthy.

### 2.3 Check pod restart counts (should be 0 or very low)

```bash
kubectl get pods -n kube-system -o custom-columns=NAME:.metadata.name,RESTARTS:.status.containerStatuses[0].restartCount
```

---

## 3. CNI — Calico Network

### 3.1 Calico pods

```bash
kubectl get pods -n kube-system -l k8s-app=calico-node -o wide
```

Expected: 3 pods (one per node), all **Running**.

### 3.2 Calico IP pools

```bash
kubectl get ippools -o wide
```

Should show the default pool with CIDR `192.168.0.0/16` (as configured in group_vars).

### 3.3 Node network routes

On any node, pods should be reachable across nodes. Verify:

```bash
# From control-plane (SSH or via kubectl debug)
ping -c 2 <worker1-pod-ip>
ping -c 2 <worker2-pod-ip>
```

### 3.4 Check Calico node status

```bash
calicoctl node status
```
(If `calicoctl` is installed, or via kubectl exec on a calico-node pod)

---

## 4. DNS — CoreDNS

### 4.1 CoreDNS pods

```bash
kubectl get pods -n kube-system -l k8s-app=kube-dns -o wide
```

### 4.2 DNS service

```bash
kubectl get svc -n kube-system kube-dns
```

Expected: ClusterIP on port 53.

### 4.3 Test DNS resolution

Deploy a temporary pod to test DNS:

```bash
kubectl run dns-test --image=busybox:1.28 --rm -it --restart=Never -- nslookup kubernetes.default.svc.cluster.local
```

Expected output:
```
Server:    10.96.0.10
Address 1: 10.96.0.10 kube-dns.kube-system.svc.cluster.local

Name:      kubernetes.default.svc.cluster.local
Address 1: 10.96.0.1
```

---

## 5. Control-Plane Components Health

### 5.1 Component statuses

```bash
kubectl get componentstatuses
```

Expected: All **Healthy** (etcd, controller-manager, scheduler).

### 5.2 API server health

```bash
kubectl get --raw=/healthz
```

Expected output: `ok`

### 5.3 Cluster info

```bash
kubectl cluster-info
```

Expected:
```
Kubernetes control plane is running at https://192.168.50.10:6443
CoreDNS is running at ...
Metrics-server is running at ...
```

---

## 6. Metrics Server

### 6.1 Metrics Server pod

```bash
kubectl get pods -n kube-system -l k8s-app=metrics-server
```

### 6.2 Top commands

Verify metrics are being collected:

```bash
kubectl top nodes
```

```bash
kubectl top pods -A
```

Both should return CPU/Memory usage data, **not** errors like `metrics not available yet`.

---

## 7. Storage — Longhorn

### 7.1 Longhorn namespace pods

```bash
kubectl get pods -n longhorn-system -o wide
```

Key pods to verify:
- `longhorn-manager-*` — one per node
- `longhorn-engine-*` — one per volume
- `longhorn-ui-*` — UI pod
- `longhorn-driver*` — CSI driver

### 7.2 Longhorn StorageClass

```bash
kubectl get storageclass
```

Expected: `longhorn (default)` with `provisioner: driver.longhorn.io`.

### 7.3 Verify StorageClass details

```bash
kubectl get storageclass longhorn -o yaml
```

### 7.4 Longhorn volumes

```bash
kubectl get volumes -n longhorn-system
```

### 7.5 Test PVC creation (optional live test)

```bash
cat <<EOF | kubectl apply -f -
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: longhorn-test-verify
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: longhorn
  resources:
    requests:
      storage: 1Gi
EOF
```

Wait for Bound:

```bash
kubectl get pvc longhorn-test-verify -w
```

Then clean up:

```bash
kubectl delete pvc longhorn-test-verify
```

---

## 8. GitOps — ArgoCD

### 8.1 ArgoCD namespace pods

```bash
kubectl get pods -n argocd -o wide
```

Key pods:
- `argocd-server-*` — UI and API
- `argocd-repo-server-*` — repository operations
- `argocd-application-controller-*` — reconciliation loop
- `argocd-redis-*` — cache
- `argocd-dex-server-*` — SSO (if enabled)

All must be **Running**.

### 8.2 ArgoCD services

```bash
kubectl get svc -n argocd
```

### 8.3 ArgoCD applications

```bash
kubectl get applications -n argocd -o wide
```

Check the **SYNC STATUS** column — all should be `Synced` and **HEALTH STATUS** should be `Healthy`.

### 8.4 ArgoCD initial admin password

```bash
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
```

### 8.5 Access ArgoCD UI

URL: `http://192.168.50.12:31253`  
Username: `admin`

---

## 9. Monitoring — kube-prometheus-stack (Grafana + Prometheus)

### 9.1 Monitoring namespace pods

```bash
kubectl get pods -n monitoring -o wide
```

Key pods:
- `kube-prometheus-grafana-*` — Grafana
- `kube-prometheus-kube-prometheus-*` — Prometheus operator
- `prometheus-kube-prometheus-kube-prometheus-0` — Prometheus
- `kube-prometheus-kube-state-metrics-*` — KSM
- `kube-prometheus-prometheus-node-exporter-*` — node exporter (one per node)

### 9.2 Monitoring services

```bash
kubectl get svc -n monitoring
```

### 9.3 Prometheus targets

Port-forward to Prometheus and check targets:

```bash
kubectl port-forward -n monitoring svc/kube-prometheus-kube-prometheus-prometheus 9090:9090 &
```

Then visit: `http://localhost:9090/targets`

All targets should be **UP** (green).

### 9.4 Grafana datasource

```bash
kubectl get datasources -n monitoring 2>/dev/null || echo "Check via UI"
```

Port-forward to Grafana:

```bash
kubectl port-forward -n monitoring svc/kube-prometheus-grafana 8080:80 &
```

Then visit: `http://localhost:8080` (admin / admin)

### 9.5 Node-exporter on each node

```bash
kubectl get pods -n monitoring -l app.kubernetes.io/name=node-exporter -o wide
```

Expected: 3 pods (one on each node).

---

## 10. Storage — Longhorn UI (optional check)

```bash
kubectl get svc -n longhorn-system longhorn-frontend
```

Access: `http://<control-plane-ip>:<longhorn-nodeport>`

---

## 11. Pod-to-Pod & Service-to-Service Connectivity

### 11.1 Deploy a temporary nginx pod on worker1

```bash
kubectl run test-nginx --image=nginx --restart=Never -- node worker1
kubectl wait --for=condition=Ready pod/test-nginx
kubectl get pod test-nginx -o wide
```

### 11.2 Deploy a temporary busybox on worker2

```bash
kubectl run test-busybox --image=busybox:1.28 --rm -it --restart=Never -- /bin/sh -c "wget -qO- http://<test-nginx-pod-ip>:80"
```

You should get the nginx welcome page.

### 11.3 Cleanup

```bash
kubectl delete pod test-nginx test-busybox 2>/dev/null
```

---

## 12. StorageClass — Longhorn (default)

### 12.1 List all StorageClasses

```bash
kubectl get storageclass
```

Expected: `longhorn` should be marked `(default)`.

### 12.2 Verify Longhorn is the default provisioner

```bash
kubectl get storageclass longhorn -o jsonpath='{.metadata.annotations.storageclass\.kubernetes\.io/is-default-class}'
```

Expected: `true`

---

## 13. Resource Quotas & Limits (if configured)

```bash
kubectl get resourcequotas -A
kubectl get limitranges -A
```

---

## 14. Events — Check for Warnings/Errors

```bash
kubectl get events -A --sort-by='.lastTimestamp' | tail -50
```

Look for:
- `Warning` events
- `BackOff`, `CrashLoopBackOff`, `ImagePullBackOff`, `Evicted`
- `Failed` scheduling or mounting

---

## 15. Persistent Volumes & Claims

### 15.1 All PVs

```bash
kubectl get pv -o wide
```

Check `STATUS` column — should be `Bound` or `Available`.

### 15.2 All PVCs across all namespaces

```bash
kubectl get pvc -A
```

All should have `STATUS: Bound`.

---

## 16. Helm Releases Verification

### 16.1 List all Helm releases

```bash
helm list -A
```

Expected releases:

| NAME            | NAMESPACE        | STATUS   | CHART                          |
|-----------------|------------------|----------|--------------------------------|
| argocd          | argocd           | deployed | argo/argo-cd                   |
| longhorn        | longhorn-system  | deployed | longhorn/longhorn              |
| kube-prometheus | monitoring       | deployed | prometheus-community/kube-prometheus-stack |
| sonarqube       | sonarqube        | deployed | sonarqube/sonarqube            |

### 16.2 Verify each release status

```bash
helm status argocd -n argocd
helm status longhorn -n longhorn-system
helm status kube-prometheus -n monitoring
```

---

## 17. Quick Health Dashboard (one-liner)

Run all critical checks in one command:

```bash
echo "=== NODES ===" && kubectl get nodes && \
echo "=== SYSTEM PODS ===" && kubectl get pods -n kube-system | grep -E 'coredns|etcd|apiserver|controller-manager|scheduler|calico|metrics-server' && \
echo "=== COMPONENTS ===" && kubectl get componentstatuses && \
echo "=== API HEALTH ===" && kubectl get --raw=/healthz && \
echo "=== STORAGECLASS ===" && kubectl get sc && \
echo "=== HELM ===" && helm list -A && \
echo "=== TOP NODES ===" && kubectl top nodes && \
echo "=== ALL NAMESPACES ===" && kubectl get ns && \
echo "=== ALL PODS ===" && kubectl get pods -A | grep -v 'Completed'
```

---

## 18. Troubleshooting — Common Issues & Fixes

| Symptom | Check | Fix |
|---------|-------|-----|
| Node `NotReady` | `kubectl describe node <name>` → check `Conditions` | Check containerd/Kubelet: `systemctl status containerd kubelet` |
| CoreDNS `CrashLoopBackOff` | Check CoreDNS logs: `kubectl logs -n kube-system -l k8s-app=kube-dns` | Ensure pod network CIDR matches Calico config |
| Calico not starting | `calicoctl node status` | Check network interfaces, ensure `192.168.0.0/16` is routable |
| Metrics not available | `kubectl top nodes` error | Check metrics-server pod logs, ensure `--kubelet-insecure-tls` if using self-signed certs |
| PVC `Pending` | `kubectl describe pvc <name>` | Ensure Longhorn driver pods are running, check `longhorn-manager` logs |
| ArgoCD app `OutOfSync` | `kubectl get applications -n argocd <app> -o yaml` | Check Git repo connectivity, sync window, or manual sync |
| `ImagePullBackOff` | `kubectl describe pod <name>` → check events | Verify image exists in GitLab registry, containerd registry hosts.toml config |

---

## 19. Overall Architecture Diagram (References)

- **Control-Plane** `192.168.50.10`: API Server, etcd, Scheduler, Controller-Manager, CoreDNS, Calico, metrics-server
- **Worker1** `192.168.50.11`: GitLab CE (systemd), kube-proxy, Calico, node-exporter
- **Worker2** `192.168.50.12`: ArgoCD, Longhorn, Grafana, Prometheus, SonarQube, kube-proxy, Calico, node-exporter

---

## 20. Automation — Run the verification as an Ansible playbook

All verification steps above are equivalent to what the Ansible roles check during deployment:

| Ansible Role | Verifies |
|---|---|
| `ansible-k8s/roles/control_plane/` | kubeadm init, node registration |
| `ansible-k8s/roles/calico/` | Calico manifest applied, CNI functional |
| `ansible-k8s/roles/metrics_server/` | metrics-server deployment |
| `ansible-argocd/roles/deploy/` | ArgoCD Helm installed, pods Running, admin password retrievable |
| `ansible-longhorn/roles/deploy/` | Longhorn Helm installed, PVC test, StorageClass configured |
| `ansible-monitoring/roles/deploy/` | kube-prometheus-stack Helm deployed, Grafana pod Running |

To re-run any verification via Ansible:

```bash
cd ansible-k8s && ansible-playbook site.yml --tags verify
```

(Verify tags can be added to individual roles as needed.)

---

> **Tip:** Always run `kubectl get events -A --sort-by='.lastTimestamp'` first when troubleshooting. It surfaces 90% of cluster issues immediately.