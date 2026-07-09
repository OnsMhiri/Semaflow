# ansible-monitoring

Prometheus & Grafana deployment on Kubernetes via Helm (kube-prometheus-stack).

## Usage

```bash
cd ansible-monitoring
ansible-playbook site.yml
```

## Access

- **Grafana:** `http://<WORKER2_IP>:30030` → `admin` / `admin`
- **Prometheus:** `http://<WORKER2_IP>:30091`
