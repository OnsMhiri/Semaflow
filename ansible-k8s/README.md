<div align="center">
  <h2>Semaflow: Kubernetes Core Provisioning</h2>
</div>

## Component Overview
The **ansible-k8s** component is responsible for turning a set of bare Linux VMs into a fully functional, production-ready Kubernetes cluster (installing containerd, kubeadm, and Calico).

---

Deploys a full Kubernetes cluster using kubeadm with containerd as the container runtime, Calico as the CNI, and Helm installed on the control-plane.

## Structure

```
ansible-k8s/
├── ansible.cfg
├── group_vars/all.yml       Component versions, CIDR, paths
├── roles/
│   ├── common/              Swap off, kernel modules, sysctl for K8s
│   ├── containerd/          Install + configure containerd CRI
│   ├── kube_packages/       kubelet, kubeadm, kubectl (official repo)
│   ├── control_plane/       kubeadm init, kubeconfig, join command export
│   ├── calico/              Apply Calico CNI manifest
│   ├── helm/                Install Helm on control-plane
│   └── workers/             kubeadm join using exported join command
└── site.yml
```

## What it does

1. **common** (all nodes) → disables swap, loads `overlay` + `br_netfilter`, configures sysctl
2. **containerd** (all nodes) → installs containerd, configures SystemdCgroup
3. **kube_packages** (all nodes) → installs `kubelet`, `kubeadm`, `kubectl` from official Kubernetes apt repo
4. **control_plane** (controlplane only) → runs `kubeadm init`, sets up kubeconfig, exports the join command to `/tmp/`
5. **calico** (controlplane only) → applies the Calico CNI manifest
6. **helm** (controlplane only) → installs Helm via the official install script
7. **workers** (worker1, worker2) → runs `kubeadm join` using the stored join command

## Usage

Run **after** `ansible-bootstrap` passes:

```bash
cd ansible-k8s
ansible-playbook site.yml
```

## Idempotency

- `control_plane` checks `/etc/kubernetes/admin.conf` before initializing
- `workers` checks the node-joined marker before joining
- All roles are safe to re-run

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
