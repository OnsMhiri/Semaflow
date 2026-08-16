<div align="center">
  <h2>Semaflow: Longhorn Distributed Storage</h2>
</div>

## Component Overview
The **ansible-longhorn** component deploys Longhorn, a highly available, cloud-native distributed block storage system for Kubernetes stateful workloads.

---

Automated Longhorn distributed storage deployment on Kubernetes.

## Structure

```
ansible-longhorn/
├── ansible.cfg
├── group_vars/all.yml
├── roles/
│   ├── storage_prep/         Format & mount the extra disk on every worker, install iscsi/nfs deps
│   │   └── tasks/main.yml
│   └── deploy/                Helm install + NodePort patch + replica check + PVC test
│       ├── tasks/main.yml
│       └── templates/longhorn-test-pvc.yaml.j2
└── site.yml
```

## What it does

1. **storage_prep** (on every host in the `workers` group):
   - Installs `open-iscsi` and `nfs-common`, enables `iscsid`
   - Formats `{{ longhorn_disk_device }}` (default `/dev/vdb`) with ext4 — **skipped automatically if the disk is already formatted**, so re-running the playbook is safe and won't wipe existing data
   - Mounts it on `{{ longhorn_mount_dir }}` (default `/var/lib/longhorn`) and persists the mount in `/etc/fstab`
2. **deploy** (on the control-plane):
   - Adds the Longhorn Helm repo and creates the `longhorn-system` namespace
   - Installs Longhorn via Helm with `defaultReplicaCount` / `defaultClassReplicaCount` set from `longhorn_replica_count` (default `2`)
   - Waits for the Longhorn manager pods to be `Running`
   - Patches the `longhorn-frontend` service to `NodePort` (default port `30000`)
   - Verifies the `numberOfReplicas` configured on the `longhorn` StorageClass
   - Creates a test PVC against the `longhorn` StorageClass, waits for it to reach `Bound`, then deletes it

## Usage

```bash
cd ansible-longhorn
ansible-playbook site.yml
```

## Configuration

Key variables in `group_vars/all.yml`:

| Variable | Default | Description |
|---|---|---|
| `longhorn_disk_device` | `/dev/vdb` | Extra block device on each worker to dedicate to Longhorn |
| `longhorn_fs_type` | `ext4` | Filesystem used to format the device |
| `longhorn_mount_dir` | `/var/lib/longhorn` | Mount point used by Longhorn |
| `longhorn_replica_count` | `2` | Number of replicas per volume (spread across workers) |
| `longhorn_nodeport` | `30000` | NodePort exposing the Longhorn UI |

## Access

- **URL:** `http://<CONTROLPLANE_IP>:30000` (no authentication)

> Requires every host in the `workers` inventory group to have a free, unpartitioned extra disk (`/dev/vdb` by default) attached before running this playbook.

---
*Part of the Semaflow Platform. Developed by Ons Mhiri and Ahmad Chakcha, and maintained at the Data Engineering & Semantics Unit.*
