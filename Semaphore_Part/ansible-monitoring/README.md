<div align="center">
  <h2>Semaflow: Observability (Grafana & Prometheus)</h2>
</div>

## Component Overview
The **ansible-monitoring** component deploys the **Kube-Prometheus-Stack**, providing a complete, pre-configured observability stack for the Kubernetes cluster.

---

Deploys the full **kube-prometheus-stack** (Prometheus + Grafana) on Kubernetes via Helm, pinned to worker2.

## Structure

```
ansible-monitoring/
├── ansible.cfg
├── group_vars/all.yml       Namespace, NodePort values (Grafana: 30030, Prometheus: 30091)
├── roles/
│   ├── prerequisites/       Label worker2 for monitoring scheduling
│   └── deploy/              Add Helm repo, deploy kube-prometheus-stack
└── site.yml
```

## What it does

1. **prerequisites** (on control-plane): labels `worker2` with `role=monitoring` so pods are scheduled there
2. **deploy** (on control-plane): adds the `prometheus-community` Helm repo and installs `kube-prometheus-stack` with fixed NodePorts

## Usage

Run **after** `ansible-k8s` and `ansible-longhorn`:

```bash
cd ansible-monitoring
ansible-playbook site.yml
```

## Access

- **Grafana:** `http://<WORKER2_IP>:30030` → `admin` / `admin`
- **Prometheus:** `http://<WORKER2_IP>:30091`

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
