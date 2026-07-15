"""
mock_data.py
------------
Centralized fake/demo data for the dashboard. In a real deployment,
swap these functions out for calls to GitLab / ArgoCD / SonarQube /
Longhorn / Prometheus APIs -- the page code doesn't need to change.
"""

import pandas as pd
import numpy as np

RNG = np.random.default_rng(42)


def deployment_activity():
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    return pd.DataFrame({
        "Day": days,
        "Production": [12, 18, 15, 24, 14, 19, 9],
        "Staging": [4, 6, 5, 8, 5, 7, 3],
    })


def recent_logs():
    return [
        ("2026-07-14 15:41:12", "INFO", "Bulk sync started for <b>worker-02</b> heartbeat"),
        ("2026-07-14 15:41:09", "OK", "ArgoCD sync started for namespace <b>prod</b>"),
        ("2026-07-14 15:40:52", "WARN", "CPU usage high on <b>worker-03</b> (94%)"),
        ("2026-07-14 15:40:38", "OK", "New image detected: <b>nginx:1.25.4-alpine</b>"),
        ("2026-07-14 15:40:12", "INFO", "GitLab runner <b>#4</b> active"),
        ("2026-07-14 15:39:47", "OK", "Backing sync completed (dur: <b>4923ms</b>)"),
    ]


def gitlab_ci_jobs():
    return pd.DataFrame([
        {"Job ID": "#412203", "Stage": "BUILD", "Name": "compile-binaries", "Status": "SUCCESS", "Duration": "3m 14s"},
        {"Job ID": "#412204", "Stage": "TEST", "Name": "unit-testing", "Status": "SUCCESS", "Duration": "1m 45s"},
        {"Job ID": "#412205", "Stage": "SCAN", "Name": "sonarqube-check", "Status": "RUNNING", "Duration": "--"},
        {"Job ID": "#412199", "Stage": "DEPLOY", "Name": "k8s-staging-rollout", "Status": "FAILED", "Duration": "42s"},
    ])


def gitlab_runner_logs():
    return [
        ("15:40:22", "INFO", "Checking for jobs... received"),
        ("15:40:24", "OK", "Job #412205 picked by runner-02"),
        ("15:40:26", "INFO", "Preparing the docker+machine executor"),
        ("15:40:31", "INFO", "Pulling docker image sonarsource/sonar-scanner-cli..."),
        ("15:40:52", "WARN", "Cache restore skipped, no cache found"),
        ("15:41:05", "INFO", "Running scanner for module core-api"),
    ]


def sonarqube_issues():
    return pd.DataFrame([
        {"Severity": "BUG", "Title": "Null pointer dereference in AuthService.java:142", "Meta": "Introduced 3 hours ago by j.smith"},
        {"Severity": "SMELL", "Title": "Cognitive complexity is too high in PaymentProcessor.java", "Meta": "Detected on master branch"},
        {"Severity": "SMELL", "Title": "Remove this unused private field 'tempBuffer'", "Meta": "Automated cleanup available"},
    ])


def sonar_language_distribution():
    return pd.DataFrame({"Language": ["Java", "TypeScript", "Python"], "Share": [72, 18, 10]})


def sonar_debt_trend():
    x = np.arange(0, 30)
    y = 60 - 0.9 * x + RNG.normal(0, 2, size=30)
    return pd.DataFrame({"Day": x, "Debt (hrs)": y})


def argocd_apps():
    return pd.DataFrame([
        {"Application": "core-api-service", "Cluster": "k8s-prod-cluster-01", "Health": "Healthy", "Sync": "Out of Sync"},
        {"Application": "payment-gateway", "Cluster": "k8s-prod-cluster-01", "Health": "Healthy", "Sync": "Synced"},
        {"Application": "auth-middleware", "Cluster": "k8s-staging-02", "Health": "Degraded", "Sync": "Synced"},
        {"Application": "frontend-v2", "Cluster": "k8s-prod-cluster-01", "Health": "Healthy", "Sync": "Synced"},
    ])


def argocd_sync_events():
    return [
        ("14:02:11", "INFO", "Initiated sync manually by admin"),
        ("14:02:12", "INFO", "Comparing manifests for 'core-api-service'..."),
        ("14:02:15", "WARN", "Detected drift in deployment/api-deployment (replica count)"),
        ("14:02:16", "OK", "Applying updates to cluster k8s-prod-cluster-01..."),
    ]


def longhorn_volumes():
    return pd.DataFrame([
        {"Volume Name": "pvc-db-production-01", "Class": "longhorn-replicated", "Status": "Attached", "Attached To": "k8s-worker-03", "Size": "120 GiB", "Replicas": 3},
        {"Volume Name": "pvc-logs-elk-stack", "Class": "longhorn-fast", "Status": "Detached", "Attached To": "--", "Size": "500 GiB", "Replicas": 2},
        {"Volume Name": "pvc-redis-cache-01", "Class": "longhorn-ssd", "Status": "Fault", "Attached To": "k8s-worker-01", "Size": "20 GiB", "Replicas": 2},
    ])


def longhorn_events():
    return [
        ("14:22:01", "INFO", "Volume pvc-db-production-01 replica rebuild complete on node k8s-worker-01"),
        ("14:16:42", "WARN", "Replica 1 for pvc-redis-cache-01 is out of sync. Initiating recovery."),
        ("13:58:12", "INFO", "Snapshot longhorn-snap-2026-07-14-17 created for volume pvc-logs-elk-stack"),
        ("12:40:09", "OK", "Engine image v1.5.1 deployment verified on all 3 control-plane nodes"),
    ]


def monitoring_cpu_series():
    t = pd.date_range("2026-07-14 15:00", periods=30, freq="1min")
    y = 34 + 6 * np.sin(np.linspace(0, 6, 30)) + RNG.normal(0, 1.5, 30)
    return pd.DataFrame({"Time": t, "CPU %": y.clip(10, 90)})


def monitoring_network_series():
    t = pd.date_range("2026-07-14 15:00", periods=30, freq="1min")
    inbound = 2.0 + 0.6 * np.sin(np.linspace(0, 8, 30)) + RNG.normal(0, 0.2, 30)
    outbound = 0.7 + 0.3 * np.cos(np.linspace(0, 8, 30)) + RNG.normal(0, 0.1, 30)
    return pd.DataFrame({"Time": t, "Inbound (MB/s)": inbound, "Outbound (MB/s)": outbound})


def pod_status_grid():
    statuses = ["ok"] * 9 + ["warn", "err"]
    RNG.shuffle(statuses)
    return [{"name": f"P{i+1:02d}", "status": s} for i, s in enumerate(statuses)]


def prometheus_events():
    return [
        ("12:34:01", "OK", "Successfully scraped 'node-exporter-7f9b' in 42ms"),
        ("12:34:05", "INFO", "Updated target group 'kub-services' with 12 new endpoints"),
        ("12:34:12", "WARN", "High latency detected in scrape of 'redis-db-01'"),
        ("12:34:30", "INFO", "Prometheus alert manager synchronized labels for 4 instances"),
    ]


def pipeline_runs():
    return pd.DataFrame([
        {"Pipeline": "main-deployment-v42", "Trigger": "merge_request", "Status": "Passed", "When": "2m ago"},
        {"Pipeline": "feat-auth-fix", "Trigger": "push", "Status": "Failed", "When": "15m ago"},
        {"Pipeline": "hotfix-api-core", "Trigger": "manual_trigger", "Status": "Passed", "When": "1h ago"},
    ])


def pipeline_velocity():
    return pd.DataFrame({"Week": ["W1", "W2", "W3", "W4", "W5"], "Runs": [22, 30, 26, 41, 35]})


def cluster_nodes():
    return pd.DataFrame([
        {"Node": "k8s-control-01", "Role": "control-plane", "Status": "Ready", "CPU": "22%", "Memory": "41%"},
        {"Node": "k8s-worker-01", "Role": "worker", "Status": "Ready", "CPU": "58%", "Memory": "63%"},
        {"Node": "k8s-worker-02", "Role": "worker", "Status": "Ready", "CPU": "34%", "Memory": "47%"},
        {"Node": "k8s-worker-03", "Role": "worker", "Status": "NotReady", "CPU": "94%", "Memory": "88%"},
    ])
