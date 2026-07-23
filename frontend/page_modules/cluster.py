"""
page_modules/cluster.py
-----------------------
Kubernetes cluster page.

Flow:
  1. Inventory pre-loaded from hosts.yml via GET /inventory.
    2. "Start Deployment" → POST /cluster/create (k8s).
  3. Live log polling every 3 s while running.
  4. After success → verification card (containerd + calico) + nodes table.
"""

import time

import requests as _requests
import streamlit as st

from components import page_header, console_logs, small_spacer, large_spacer
from utils.api_client import (
    create_cluster,
    get_cluster_nodes,
    get_cluster_verify,
    get_component,
    get_inventory,
    get_job_logs,
    get_workflow,
    list_workflows,
    verify_health,
    get_cluster_config,
    save_cluster_config,
)

# ── constants ─────────────────────────────────────────────────────────────────

_STEP_ICONS = {"queued": "○", "running": "●", "success": "●", "failed": "●"}
_STEP_LABELS = {"k8s": "Kubernetes"}


# ── helpers ───────────────────────────────────────────────────────────────────

def _load_inventory():
    try:
        inv    = get_inventory()
        parsed = inv.get("parsed", {})
        k8s    = parsed["all"]["children"]["k8s_cluster"]["children"]
        cp_ip  = next(iter(k8s["control_plane"]["hosts"].values())).get("ansible_host", "")
        workers = [
            {"name": n, "ip": d.get("ansible_host", "")}
            for n, d in k8s["workers"]["hosts"].items()
        ]
        v = parsed["all"].get("vars", {})
        return cp_ip, workers, v.get("ansible_user", "root"), v.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa")
    except Exception:
        return "", [], "root", "~/.ssh/id_rsa"


def _poll_workflow(workflow_id):
    try:
        wf = get_workflow(workflow_id)
    except Exception as exc:
        return None, [f"[error] {exc}"]
    lines = []
    for job in wf.get("jobs", []):
        if job.get("component") == "bootstrap":
            continue
        lines.append(f"── {_STEP_LABELS.get(job.get('component',''), job.get('component',''))} ──────────────────")
        try:
            lines.extend(get_job_logs(job["id"], offset=0).get("lines", []))
        except Exception:
            lines.append("[could not fetch logs]")
    return wf, lines


# ── verification card ─────────────────────────────────────────────────────────

def _render_verify():
    """Verification card: node readiness and metrics-server check."""
    st.markdown(
        "<div style='font-weight:700;font-size:0.95rem;color:#221C33;margin-bottom:0.6rem;'>"
        "Health Verification</div>",
        unsafe_allow_html=True,
    )

    checking = st.session_state.get("cluster_verify_checking", False)
    result   = st.session_state.get("cluster_verify_result")

    c_btn, _ = st.columns([1, 3])
    with c_btn:
        if st.button(
            "Checking…" if checking else "Verify Cluster Health",
            key="btn_cluster_verify",
            disabled=checking,
            use_container_width=True,
        ):
            st.session_state.cluster_verify_checking = True
            st.rerun()

    if checking:
        with st.spinner("Running Kubernetes health checks…"):
            try:
                st.session_state.cluster_verify_result = verify_health("k8s")
            except Exception as exc:
                st.session_state.cluster_verify_result = {
                    "verified": False,
                    "error": str(exc),
                }
            st.session_state.cluster_verify_checking = False
            st.rerun()

    if result:
        err = result.get("error")
        if err:
            if result.get("expected_count", 0):
                st.warning(f"Health check pending: {err}")
            else:
                st.error(f"Health check failed: {err}")

        # Nodes Ready check
        nodes_ready = result.get("all_ready", False)
        ready_percent = result.get("ready_percent")
        if ready_percent is None:
            expected_count = result.get("expected_count", 0) or 0
            ready_count = result.get("ready_count", 0) or 0
            ready_percent = int(round((ready_count / expected_count) * 100)) if expected_count else 0
        nr_color = "#12B76A" if nodes_ready else "#EF4444"
        nr_icon = "✅" if nodes_ready else "❌"
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:12px;padding:10px 14px;margin-bottom:8px;"
            f"background:{nr_color}11;border:1px solid {nr_color}44;border-left:4px solid {nr_color};border-radius:10px;'>"
            f"<span style='font-size:1.3rem;'>{nr_icon}</span>"
            f"<div style='flex:1;'><div style='font-weight:700;font-size:0.9rem;color:#221C33;'>Nodes Ready</div>"
            f"<div style='font-size:0.75rem;color:#8B85A0;'>{result.get('ready_count', 0)}/{result.get('expected_count', 0)} nodes are in Ready state ({ready_percent}%)</div>"
            f"<div style='margin-top:8px;height:8px;background:#EDE7FB;border-radius:999px;overflow:hidden;'>"
            f"<div style='width:{ready_percent}%;height:8px;background:{nr_color};border-radius:999px;'></div></div></div></div>",
            unsafe_allow_html=True,
        )

        # Metrics Server check
        metrics_ok = result.get("metrics_available", False)
        m_color = "#12B76A" if metrics_ok else "#EF4444"
        m_icon = "✅" if metrics_ok else "❌"
        st.markdown(
            f"<div style='display:flex;align-items:center;gap:12px;padding:10px 14px;margin-bottom:8px;"
            f"background:{m_color}11;border:1px solid {m_color}44;border-left:4px solid {m_color};border-radius:10px;'>"
            f"<span style='font-size:1.3rem;'>{m_icon}</span>"
            f"<div style='flex:1;'><div style='font-weight:700;font-size:0.9rem;color:#221C33;'>Metrics Server</div>"
            f"<div style='font-size:0.75rem;color:#8B85A0;'>{'Metrics data available' if metrics_ok else 'Metrics server not responding'}</div></div></div>",
            unsafe_allow_html=True,
        )

        if result.get("verified"):
            st.success("✅ Cluster verification passed! Dependent components are now unlocked.")
    else:
        st.info("Click **Verify Cluster Health** to confirm nodes are Ready and metrics are responding.")



# ── nodes table ───────────────────────────────────────────────────────────────

def _render_nodes():
    """Nodes table: name, role, ready, CPU%, RAM% from kubectl."""
    st.markdown(
        "<div style='font-weight:700;font-size:0.95rem;color:#221C33;"
        "margin:1rem 0 0.5rem;'>Cluster Nodes</div>",
        unsafe_allow_html=True,
    )

    refreshing = st.session_state.get("cluster_nodes_refreshing", False)

    c_btn2, _ = st.columns([1, 3])
    with c_btn2:
        if st.button(
            "Loading…" if refreshing else "Refresh Nodes",
            key="btn_cluster_nodes",
            disabled=refreshing,
            use_container_width=True,
        ):
            st.session_state.cluster_nodes_refreshing = True
            st.rerun()

    if refreshing:
        with st.spinner("Fetching node data via kubectl…"):
            try:
                st.session_state.cluster_nodes_data = get_cluster_nodes()
            except Exception as exc:
                st.session_state.cluster_nodes_data = {"nodes": [], "error": str(exc)}
            st.session_state.cluster_nodes_refreshing = False
            st.rerun()

    data  = st.session_state.get("cluster_nodes_data")
    if not data:
        st.info("Click **Refresh Nodes** to fetch live node status from the cluster.")
        return

    if data.get("error"):
        st.warning("Cluster nodes are not reachable. Ensure the VMs are running and SSH is accessible.")

    nodes = data.get("nodes", [])
    if not nodes:
        st.warning("No nodes returned — cluster may still be initialising.")
        return

    # header
    st.markdown(
        "<div style='display:grid;grid-template-columns:2fr 1fr 1fr 1.2fr 1fr 1.2fr;"
        "gap:8px;padding:8px 12px;background:#F0EBFF;border-radius:8px;"
        "font-size:0.75rem;font-weight:700;color:#5A5278;margin-bottom:6px;'>"
        "<span>NODE</span><span>ROLE</span><span>STATUS</span>"
        "<span>CPU USAGE</span><span>CPU CORES</span><span>RAM USAGE</span>"
        "</div>",
        unsafe_allow_html=True,
    )

    for n in nodes:
        ready      = n.get("ready", False)
        s_color    = "#12B76A" if ready else "#EF4444"
        s_label    = "Ready" if ready else "NotReady"
        cpu_pct    = n.get("cpu_pct", "—")
        cpu_raw    = n.get("cpu_raw", "—")
        ram_pct    = n.get("ram_pct", "—")

        # colour cpu/ram bar if numeric
        def _bar(val):
            try:
                v = int(val)
                c = "#12B76A" if v < 60 else "#F79009" if v < 85 else "#EF4444"
                return (
                    f"<div style='display:flex;align-items:center;gap:4px;'>"
                    f"<div style='flex:1;height:6px;background:#E0D8F5;border-radius:4px;'>"
                    f"<div style='width:{v}%;height:6px;background:{c};"
                    f"border-radius:4px;'></div></div>"
                    f"<span style='font-size:0.75rem;color:#5A5278;'>{v}%</span></div>"
                )
            except Exception:
                return f"<span style='font-size:0.75rem;color:#B8B2CE;'>{val}</span>"

        st.markdown(
            f"<div style='display:grid;grid-template-columns:2fr 1fr 1fr 1.2fr 1fr 1.2fr;"
            f"gap:8px;padding:10px 12px;border-bottom:1px solid #F0EBFF;"
            f"align-items:center;'>"
            f"<span style='font-size:0.85rem;font-weight:600;color:#221C33;'>{n['name']}</span>"
            f"<span style='font-size:0.75rem;color:#8B85A0;'>{n.get('role','—')}</span>"
            f"<span style='font-size:0.75rem;font-weight:700;color:{s_color};'>{s_label}</span>"
            f"{_bar(cpu_pct)}"
            f"<span style='font-size:0.75rem;color:#8B85A0;text-align:center;'>{cpu_raw}</span>"
            f"{_bar(ram_pct)}"
            f"</div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        f"<div style='font-size:0.72rem;color:#B8B2CE;margin-top:6px;'>"
        f"kubelet version: {nodes[0].get('version','—') if nodes else '—'} &nbsp;·&nbsp; "
        f"{len(nodes)} node(s) total &nbsp;·&nbsp; "
        f"{sum(1 for n in nodes if n.get('ready'))} ready</div>",
        unsafe_allow_html=True,
    )


# ── main page ─────────────────────────────────────────────────────────────────

def render_cluster():
    page_header(
        "Kubernetes Cluster",
        "Deploy and manage your Kubernetes control plane and worker nodes",
        icon="☸️",
    )

    # load inventory once
    if "cluster_inv_loaded" not in st.session_state:
        cp_ip, workers, ssh_user, ssh_key = _load_inventory()
        st.session_state.cluster_cp_ip     = cp_ip
        st.session_state.cluster_workers   = workers
        st.session_state.cluster_ssh_user  = ssh_user
        st.session_state.cluster_ssh_key   = ssh_key
        st.session_state.cluster_inv_loaded = True

    workflow_id = st.session_state.get("cluster_workflow_id")
    wf_status   = st.session_state.get("cluster_wf_status", "idle")
    inv_ready   = bool(st.session_state.get("cluster_cp_ip"))
    deploy_attempted = st.session_state.get("cluster_deploy_attempted", False)

    # ── sync wf_status from backend state (survives page refresh) ────────────
    try:
        k8s_comp = get_component("kubernetes_cluster")
        backend_status = k8s_comp.get("status", "remaining")
        
        # If backend shows "running" but we don't have workflow_id, try to recover it
        if backend_status == "running" and not workflow_id:
            # Try to get active workflows and find the one for kubernetes_cluster
            try:
                workflows = list_workflows()
                for wf in workflows:
                    if wf.get("status") == "running":
                        components = wf.get("components", [])
                        if "k8s" in components or "kubernetes_cluster" in [j.get("component") for j in wf.get("jobs", [])]:
                            workflow_id = wf["id"]
                            st.session_state.cluster_workflow_id = workflow_id
                            st.session_state.cluster_wf_status = "running"
                            wf_status = "running"
                            break
            except Exception:
                pass
        
        # Sync status from backend component state
        if backend_status == "deployed" and wf_status not in ("running",):
            wf_status = "success"
            st.session_state.cluster_wf_status = "success"
        elif backend_status == "failed" and (workflow_id or deploy_attempted):
            wf_status = "failed"
            st.session_state.cluster_wf_status = "failed"
        elif backend_status == "running" and workflow_id:
            # We have workflow_id and backend confirms it's running
            wf_status = "running"
            st.session_state.cluster_wf_status = "running"
    except Exception:
        pass

    # Avoid showing stale error state on fresh page/account loads with no deployment attempt.
    if not workflow_id and not deploy_attempted and wf_status == "failed":
        wf_status = "idle"
        st.session_state.cluster_wf_status = "idle"

    if not inv_ready:
        st.warning("No inventory found. Go to **Bootstrap** first to enter your VM IPs.", icon="⚠️")

    small_spacer()

    col_left, col_right = st.columns([1, 1.4], gap="large")

    # ── LEFT ──────────────────────────────────────────────────────────────────
    with col_left:

        # LOAD CONFIG
        if "k8s_config" not in st.session_state:
            try:
                st.session_state.k8s_config = get_cluster_config()
            except Exception as e:
                st.error(f"Failed to load cluster configuration from backend: {e}")
                st.stop()
        
        cfg = st.session_state.k8s_config

        # ── Versions Form ─────────────────────────────────────────────────────────
        st.markdown(
            "<div style='background:#E7F9F0;border:1px solid #12B76A;border-left:4px solid #12B76A;border-radius:8px;"
            "padding:1rem 1.4rem;margin-bottom:1.2rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#0D9456;margin-bottom:0.4rem;'>"
            "ℹ️ Versions</div>"
            "<div style='font-size:0.85rem;color:#0D9456;line-height:1.4;'>"
            "Validated defaults are pre-filled. If you change versions manually, make sure Kubernetes, "
            "containerd, and Calico remain compatible with each other before proceeding.</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:0.8rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "Component Versions</div>",
            unsafe_allow_html=True,
        )
        
        vc1, vc2 = st.columns(2)
        with vc1:
            k8s_v = st.text_input("Kubernetes", value=cfg.get("kubernetes_version"), key="k8s_v")
            calico_v = st.text_input("Calico", value=cfg.get("calico_version"), key="calico_v")
        with vc2:
            containerd_v = st.text_input("containerd", value=cfg.get("containerd_version"), key="containerd_v")
            
        if k8s_v != "v1.32" or containerd_v != "2.0.4" or calico_v != "v3.27.3":
            st.warning("⚠️ You are using non-default versions. Ensure compatibility before deploying.")

        st.markdown("</div>", unsafe_allow_html=True)

        # ── Network Form ─────────────────────────────────────────────────────────
        st.markdown(
            "<div style='background:#FFF4ED;border:1px solid #F79009;border-left:4px solid #F79009;border-radius:8px;"
            "padding:1rem 1.4rem;margin-bottom:1.2rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#DC6803;margin-bottom:0.4rem;'>"
            "ℹ️ Network</div>"
            "<div style='font-size:0.85rem;color:#DC6803;line-height:1.4;'>"
            "Network ranges must not overlap your lab/physical network or each other.</div>"
            "</div>",
            unsafe_allow_html=True,
        )

        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:1rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "Cluster Network Configuration</div>",
            unsafe_allow_html=True,
        )
        
        pod_cidr = st.text_input("Pod CIDR", value=cfg.get("pod_cidr"), key="pod_cidr")
        svc_cidr = st.text_input("Service CIDR", value=cfg.get("service_cidr"), key="svc_cidr")
        
        st.markdown("</div>", unsafe_allow_html=True)

        # ── Save Config ──────────────────────────────────────────────────────────
        if st.button("Save Configuration", type="secondary", use_container_width=True):
            payload = {
                "kubernetes_version": k8s_v,
                "containerd_version": containerd_v,
                "calico_version": calico_v,
                "pod_cidr": pod_cidr,
                "service_cidr": svc_cidr,
            }
            try:
                updated = save_cluster_config(payload)
                st.session_state.k8s_config = updated
                st.success("Configuration saved.")
            except Exception as e:
                import requests
                if isinstance(e, requests.HTTPError):
                    st.error(f"Save failed: {e.response.json().get('detail', str(e))}")
                else:
                    st.error(f"Save failed: {e}")

        # workflow steps card
        if workflow_id:
            try:
                wf, _ = _poll_workflow(workflow_id)
            except Exception:
                wf = None
            if wf:
                st.session_state.cluster_wf_status = wf["status"]
                wf_status = wf["status"]
                st.markdown(
                    "<div style='background:#FFF;border:1px solid #E0D8F5;border-radius:14px;"
                    "padding:1.2rem 1.4rem 1rem;margin-bottom:1rem;'>"
                    "<div style='font-weight:700;font-size:0.95rem;color:#221C33;"
                    "margin-bottom:0.8rem;'>Workflow Steps</div>",
                    unsafe_allow_html=True,
                )
                job_map = {j["component"]: j for j in wf.get("jobs", [])}
                for step in [s for s in wf.get("components", ["k8s"]) if s != "bootstrap"]:
                    job   = job_map.get(step)
                    s     = job["status"] if job else "queued"
                    icon  = _STEP_ICONS.get(s, "⏳")
                    label = _STEP_LABELS.get(step, step)
                    st.markdown(
                        f"<div style='display:flex;align-items:center;gap:10px;"
                        f"padding:6px 0;font-size:0.88rem;'>"
                        f"<span style='font-size:1.1rem;'>{icon}</span><b>{label}</b>"
                        f"<span style='margin-left:auto;font-size:0.78rem;"
                        f"color:#8B85A0;'>{s}</span></div>",
                        unsafe_allow_html=True,
                    )
                st.markdown("</div>", unsafe_allow_html=True)

        if wf_status == "success":
            st.success("Cluster deployed successfully.")
            # Auto trigger verification if not run yet
            if not st.session_state.get("cluster_verify_result") and not st.session_state.get("cluster_verify_checking"):
                st.session_state.cluster_verify_checking = True
                st.rerun()
        elif wf_status == "failed":
            st.error("Deployment failed — check logs.")
        elif wf_status == "running":
            st.info("Deployment in progress…")

        small_spacer()

        # deploy button
        already_done = wf_status == "success"
        if st.button(
            "Deployed" if already_done else "Start Deployment",
            type="primary",
            use_container_width=True,
            disabled=(already_done or not inv_ready),
        ):
            try:
                wf_data = create_cluster(["k8s"])
                st.session_state.cluster_workflow_id = wf_data["id"]
                st.session_state.cluster_wf_status   = "running"
                st.session_state.cluster_deploy_attempted = True
                st.session_state.cluster_log_lines   = []
                st.rerun()
            except _requests.HTTPError as exc:
                st.error(f"Backend error {exc.response.status_code}: {exc.response.json().get('detail', str(exc))}")
            except _requests.ConnectionError:
                st.error("Cannot reach the backend on port 8000.")

        if already_done:
            if st.button("Re-deploy", use_container_width=True, type="secondary"):
                for k in ("cluster_wf_status", "cluster_workflow_id", "cluster_log_lines",
                          "cluster_verify_result", "cluster_nodes_data", "cluster_deploy_attempted"):
                    st.session_state.pop(k, None)
                st.rerun()

    # ── RIGHT ─────────────────────────────────────────────────────────────────
    with col_right:
        if workflow_id:
            st.markdown(
                "<div style='font-weight:700;font-size:0.95rem;color:#221C33;"
                "margin-bottom:0.5rem;'>Live Deployment Logs</div>",
                unsafe_allow_html=True,
            )
            wf, log_lines = _poll_workflow(workflow_id)
            existing = st.session_state.get("cluster_log_lines", [])
            if log_lines != existing:
                st.session_state.cluster_log_lines = log_lines

            console_logs(
                [(str(i), "INFO", l) for i, l in enumerate(st.session_state.cluster_log_lines)],
                max_height=760,
                title="",
            )
            if wf and wf.get("status") == "running":
                time.sleep(3)
                st.rerun()
        else:
            st.info("Logs will appear here once deployment starts.")

    # ── POST-DEPLOY: verification + nodes (full width below) ──────────────────
    if wf_status == "success":
        large_spacer()
        st.markdown(
            "<hr style='border:none;border-top:1px solid #E0D8F5;margin:0.5rem 0 1.2rem;'>",
            unsafe_allow_html=True,
        )

        vcol, ncol = st.columns([1, 1.6], gap="large")
        with vcol:
            _render_verify()
        with ncol:
            _render_nodes()
