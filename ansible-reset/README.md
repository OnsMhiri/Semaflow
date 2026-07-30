<div align="center">
  <h2>Semaflow: Cluster Reset Automation</h2>
</div>

## Component Overview
The **ansible-reset** component is the "nuclear option" designed to completely wipe the Kubernetes cluster and all deployed workloads, returning the virtual machines to a clean state.

---

> ⚠ **DESTRUCTIVE** — This playbook returns all VMs to **state zero**. It removes Kubernetes, GitLab, all tools, all data, and all configurations. There is no undo.

Wipes the entire platform and restores all VMs to a clean Ubuntu state, ready to be redeployed from scratch with `ansible-bootstrap`.

## Structure

```
ansible-reset/
├── ansible.cfg
├── group_vars/all.yml       All paths to wipe (K8s, GitLab, Longhorn, Helm)
├── roles/
│   ├── k8s_reset/           kubeadm reset + removes containerd, kubelet, Helm, iptables
│   │   └── tasks/main.yml
│   ├── gitlab_reset/        Stops + purges GitLab CE and all its data
│   │   └── tasks/main.yml
│   └── os_clean/            Wipes Longhorn disk, tmp files, apt cache
│       └── tasks/main.yml
└── site.yml
```

## What it does (in order)

### 1. `k8s_reset` — on controlplane, worker1, worker2
- Runs `kubeadm reset -f` on all nodes
- Removes: `kubelet`, `kubeadm`, `kubectl` (purge)
- Removes: `containerd`, `runc`, CNI plugin binaries
- Removes: `/etc/kubernetes`, `/var/lib/kubelet`, `/var/lib/etcd`, `/root/.kube`
- Removes: Kubernetes sysctl + module configs
- Removes: Helm binary + cache dirs
- Flushes all iptables rules left by K8s
- Deletes virtual network interfaces (`cni0`, `flannel.1`, `tunl0`)
- Re-enables swap (undoes the K8s swap disable)

### 2. `gitlab_reset` — on worker1 only
- Runs `gitlab-ctl stop`
- Purges `gitlab-ce` package
- Removes: `/etc/gitlab`, `/var/opt/gitlab`, `/var/log/gitlab`
- Removes GitLab apt source + keyring

### 3. `os_clean` — on ALL VMs
- Unmounts and wipes the Longhorn block device (`/dev/vdb`)
- Removes Longhorn data dir (`/var/lib/longhorn`)
- Removes tmp files: `kubeadm_join_command.sh`, `gitlab_pat_token.txt`, `helm_install.sh`
- Purges `open-iscsi`, `nfs-common`
- Runs `apt autoremove --purge` + `apt clean`
- Prints running services so you can verify the node is clean

## Usage

```bash
cd ansible-reset
ansible-playbook site.yml
```

After this completes, all VMs are at state zero. Redeploy in this order:

```
ansible-bootstrap → ansible-preflight → ansible-k8s → ansible-longhorn
→ ansible-gitlab → ansible-argocd → ansible-sonarqube → ansible-monitoring
```

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
