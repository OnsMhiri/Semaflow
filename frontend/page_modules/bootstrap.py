"""
page_modules/bootstrap.py
--------------------------
Bootstrap page:
  • Ansible controller verification card (real check via GET /system/ansible)
  • Inventory form  — control plane + N workers + SSH settings
  • Live deployment logs when running
  • SSH quick-connect commands after successful deployment
"""

import time
import requests as _requests
import streamlit as st

from components import page_header, console_logs, small_spacer, large_spacer
from utils.api_client import (
    deploy_component,
    get_ansible_info,
    get_inventory,
    get_job_logs,
    set_inventory,
)


# ── helpers ───────────────────────────────────────────────────────────────────

def _fetch_inventory() -> dict:
    try:
        return get_inventory()
    except Exception:
        return {}


def _parse_inventory(parsed: dict):
    """
    Returns (cp_name, cp_ip, workers, ssh_user, ssh_key, python_interp).
    workers = [{"name": ..., "ip": ...}, ...]
    """
    try:
        k8s = parsed["all"]["children"]["k8s_cluster"]["children"]
        cp_name, cp_data = next(iter(k8s["control_plane"]["hosts"].items()))
        cp_ip = cp_data.get("ansible_host", "")
        workers = [
            {"name": n, "ip": d.get("ansible_host", "")}
            for n, d in k8s["workers"]["hosts"].items()
        ]
        v = parsed["all"].get("vars", {})
        return (
            cp_name, cp_ip, workers,
            v.get("ansible_user", "root"),
            v.get("ansible_ssh_private_key_file", "~/.ssh/id_rsa"),
            v.get("ansible_python_interpreter", "/usr/bin/python3"),
        )
    except (KeyError, StopIteration, TypeError):
        return "controlplane", "", [{"name": "worker1", "ip": ""}], \
               "root", "~/.ssh/id_rsa", "/usr/bin/python3"


# ── ansible controller card ───────────────────────────────────────────────────

def _render_ansible_check():
    """Top card: real Ansible version check with a Verify button."""
    info = st.session_state.get("ansible_info")       # None = not checked yet
    checking = st.session_state.get("ansible_checking", False)

    # ── card wrapper ──────────────────────────────────────────────────────────
    st.markdown(
        """
        <div style="background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;
                    padding:1.2rem 1.6rem;margin-bottom:1.2rem;">
          <div style="font-size:1rem;font-weight:700;color:#221C33;margin-bottom:0.6rem;">
            Ansible Controller
          </div>
        """,
        unsafe_allow_html=True,
    )

    c_status, c_meta, c_btn = st.columns([1.6, 2.4, 1])

    with c_status:
        if info is None:
            st.markdown(
                "<div style='font-size:0.85rem;color:#8B85A0;padding-top:6px;'>Not verified yet</div>",
                unsafe_allow_html=True,
            )
        elif info.get("installed"):
            st.markdown(
                "<div style='display:inline-flex;align-items:center;gap:6px;"
                "background:#E7F9F0;border:1px solid #12B76A;border-radius:20px;"
                "padding:4px 12px;font-size:0.82rem;font-weight:700;color:#0D9456;'>"
                "Installed</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                "<div style='display:inline-flex;align-items:center;gap:6px;"
                "background:#FEF3E4;border:1px solid #F79009;border-radius:20px;"
                "padding:4px 12px;font-size:0.82rem;font-weight:700;color:#DC6803;'>"
                "Not Found</div>",
                unsafe_allow_html=True,
            )

    with c_meta:
        if info and info.get("installed"):
            st.markdown(
                f"<div style='font-size:0.82rem;color:#5A5278;padding-top:6px;'>"
                f"<b>v{info['version']}</b> &nbsp;·&nbsp; "
                f"<code style='font-size:0.78rem;'>{info['path']}</code></div>",
                unsafe_allow_html=True,
            )
        elif info and not info.get("installed"):
            st.markdown(
                "<div style='font-size:0.82rem;color:#B54708;padding-top:6px;'>"
                "Install with: <code>pip install ansible</code> or your package manager</div>",
                unsafe_allow_html=True,
            )

    with c_btn:
        if st.button(
            "Verify" if not checking else "Checking…",
            key="btn_verify_ansible",
            use_container_width=True,
            disabled=checking,
        ):
            st.session_state.ansible_checking = True
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    # run the actual check after rerun so the button shows "Checking…" first
    if checking:
        try:
            st.session_state.ansible_info = get_ansible_info()
        except _requests.ConnectionError:
            st.session_state.ansible_info = {
                "installed": False, "version": "", "path": "",
                "raw": "Backend unreachable",
            }
        st.session_state.ansible_checking = False
        st.rerun()


# ── SSH access commands after success ────────────────────────────────────────

def _render_ssh_access_commands():
    """Show clear SSH access commands after successful bootstrap deployment."""
    inv = st.session_state.get("inventory_data") or _fetch_inventory()
    parsed = inv.get("parsed", {})
    
    cp_name, cp_ip, workers, ssh_user, ssh_key, _ = _parse_inventory(parsed)
    
    st.markdown(
        """
        <div style="background:#E7F9F0;border:2px solid #12B76A;border-radius:12px;
                    padding:1.4rem 1.6rem;margin-top:1.2rem;">
          <div style="font-size:1.05rem;font-weight:700;color:#0D9456;margin-bottom:0.8rem;">
            Bootstrap Completed Successfully
          </div>
          <div style="font-size:0.85rem;color:#0D9456;margin-bottom:1rem;">
            Your VMs are now accessible. Use these commands to connect:
          </div>
        """,
        unsafe_allow_html=True,
    )
    
    all_nodes = [{"name": cp_name, "ip": cp_ip, "role": "Control Plane"}] + [
        {"name": w["name"], "ip": w["ip"], "role": "Worker"} for w in workers if w["ip"]
    ]
    
    for node in all_nodes:
        if node["ip"]:
            st.markdown(
                f"""
                <div style="background:#FFFFFF;border:1px solid #12B76A;border-radius:8px;
                            padding:10px 14px;margin-bottom:10px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <span style="font-weight:700;font-size:0.88rem;color:#221C33;">{node['name']}</span>
                    <span style="font-size:0.72rem;color:#8B85A0;background:#F0EBFF;
                                 padding:3px 8px;border-radius:12px;">{node['role']}</span>
                  </div>
                  <div style="font-size:0.75rem;color:#5A5278;margin-bottom:6px;">
                    IP: <code style="background:#F8F5FF;padding:2px 6px;border-radius:4px;">{node['ip']}</code>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.code(f"ssh -i {ssh_key} {ssh_user}@{node['ip']}", language="bash")
    
    st.markdown("</div>", unsafe_allow_html=True)


# ── main page ─────────────────────────────────────────────────────────────────

def render_bootstrap():
    page_header(
        "Bootstrap",
        "Configure your VM inventory and verify Ansible connectivity",
        icon="🚀",
    )

    # ── ansible controller check ──────────────────────────────────────────────
    _render_ansible_check()

    # ── load inventory once, then keep in session state ───────────────────────
    if "inventory_data" not in st.session_state:
        st.session_state.inventory_data = _fetch_inventory()

    inv    = st.session_state.inventory_data
    parsed = inv.get("parsed", {})
    cp_name, cp_ip, workers_saved, ssh_user, ssh_key, python_interp = _parse_inventory(parsed)

    if "nodes" not in st.session_state:
        # Combine cp and workers into a single list
        nodes = [{"name": cp_name, "ip": cp_ip, "user": ssh_user, "password": ""}]
        if workers_saved:
            for w in workers_saved:
                nodes.append({"name": w["name"], "ip": w["ip"], "user": ssh_user, "password": ""})
        st.session_state.nodes = nodes

    # ── check bootstrap deployment status ─────────────────────────────────────
    bootstrap_job_id = st.session_state.get("bootstrap_job_id")
    bootstrap_status = st.session_state.get("bootstrap_status", "idle")
    
    # Poll job status if running
    if bootstrap_job_id and bootstrap_status == "running":
        try:
            job_data = get_job_logs(bootstrap_job_id, offset=0)
            bootstrap_status = job_data.get("status", "running")
            st.session_state.bootstrap_status = bootstrap_status
            st.session_state.bootstrap_logs = job_data.get("lines", [])
        except Exception:
            pass

    # ── two-column layout ─────────────────────────────────────────────────────
    col_form, col_right = st.columns([1.1, 0.9], gap="large")

    # ── LEFT: form ────────────────────────────────────────────────────────────
    with col_form:

        # info banner
        st.markdown(
            """
            <div style='background:#E7F9F0;border:1px solid #12B76A;border-left:4px solid #12B76A;border-radius:8px;
                        padding:1rem 1.4rem;margin-bottom:1.2rem;'>
              <div style='font-size:0.95rem;font-weight:700;color:#0D9456;margin-bottom:0.4rem;'>
                ℹ️ Field Definitions & Best Practices
              </div>
              <div style='font-size:0.85rem;color:#0D9456;line-height:1.5;margin-bottom:0.6rem;'>
                <strong>Hostname:</strong> Must exactly match the machine's actual hostname. Use lowercase letters, numbers, and hyphens only (DNS-style RFC 1123).<br>
                <strong>IP Address:</strong> Valid IPv4/IPv6, reachable via SSH.<br>
                <strong>SSH User:</strong> Non-root user recommended. Must have sudo/privilege escalation.<br>
                <strong>SSH Password:</strong> Used once only to push the public key. Never stored, never logged.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:0.8rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "Cluster Nodes</div>",
            unsafe_allow_html=True,
        )

        import re
        valid_hostname = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")

        errors = []

        for i, row in enumerate(st.session_state.nodes):
            role_label = "Control Plane" if i == 0 else f"Worker {i}"
            st.markdown(f"<div style='font-size:0.85rem;font-weight:600;color:#5A5278;margin-bottom:4px;'>{role_label}</div>", unsafe_allow_html=True)
            
            c1, c2, c3, c4, c5 = st.columns([2, 2, 2, 2, 0.5])
            with c1:
                st.text_input(
                    "Hostname",
                    value=row["name"], placeholder="e.g. cp-01",
                    key=f"node_name_{i}",
                    label_visibility="collapsed",
                )
            with c2:
                st.text_input(
                    "IP Address",
                    value=row["ip"], placeholder="e.g. 10.0.0.10",
                    key=f"node_ip_{i}",
                    label_visibility="collapsed",
                )
            with c3:
                st.text_input(
                    "SSH User",
                    value=row.get("user", ""), placeholder="e.g. ubuntu",
                    key=f"node_user_{i}",
                    label_visibility="collapsed",
                )
            with c4:
                st.text_input(
                    "SSH Password",
                    value=row.get("password", ""), placeholder="(masked)", type="password",
                    key=f"node_pass_{i}",
                    label_visibility="collapsed",
                )
            with c5:
                if st.button("✕", key=f"node_btn_{i}", use_container_width=True):
                    # sync widget values
                    for j in range(len(st.session_state.nodes)):
                        st.session_state.nodes[j]["name"] = st.session_state.get(f"node_name_{j}", st.session_state.nodes[j]["name"])
                        st.session_state.nodes[j]["ip"]   = st.session_state.get(f"node_ip_{j}",   st.session_state.nodes[j]["ip"])
                        st.session_state.nodes[j]["user"] = st.session_state.get(f"node_user_{j}", st.session_state.nodes[j].get("user", ""))
                        st.session_state.nodes[j]["password"] = st.session_state.get(f"node_pass_{j}", st.session_state.nodes[j].get("password", ""))
                    if len(st.session_state.nodes) > 1:
                        st.session_state.nodes.pop(i)
                        st.rerun()

            # validate current row
            name = st.session_state.get(f"node_name_{i}", "").strip()
            if name and not valid_hostname.match(name):
                errors.append(f"Invalid hostname format for node {i+1}: {name}")
                st.error(f"⚠️ Hostname '{name}' must be lowercase alphanumeric with hyphens only.")

        if st.button("➕ Add Node", use_container_width=True):
            for j in range(len(st.session_state.nodes)):
                st.session_state.nodes[j]["name"] = st.session_state.get(f"node_name_{j}", st.session_state.nodes[j]["name"])
                st.session_state.nodes[j]["ip"]   = st.session_state.get(f"node_ip_{j}",   st.session_state.nodes[j]["ip"])
                st.session_state.nodes[j]["user"] = st.session_state.get(f"node_user_{j}", st.session_state.nodes[j].get("user", ""))
                st.session_state.nodes[j]["password"] = st.session_state.get(f"node_pass_{j}", st.session_state.nodes[j].get("password", ""))
            n = len(st.session_state.nodes)
            st.session_state.nodes.append({"name": f"node-{n+1}", "ip": "", "user": "ubuntu", "password": ""})
            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

        # SSH key / python settings (kept for ansible run)
        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:1rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "Advanced Ansible Settings</div>",
            unsafe_allow_html=True,
        )
        s1, s2 = st.columns(2)
        with s1:
            st.text_input("Private Key Path", value=ssh_key, placeholder="~/.ssh/id_rsa", key="ssh_key")
        with s2:
            st.text_input(
                "Python Interpreter", value=python_interp,
                placeholder="/usr/bin/python3", key="python_interp",
            )
        st.markdown("</div>", unsafe_allow_html=True)

        # save button
        col_save, col_deploy = st.columns(2)
        with col_save:
            # Check empty fields
            for i in range(len(st.session_state.nodes)):
                name = st.session_state.get(f"node_name_{i}", "").strip()
                ip = st.session_state.get(f"node_ip_{i}", "").strip()
                user = st.session_state.get(f"node_user_{i}", "").strip()
                if not name or not ip or not user:
                    errors.append(f"Node {i+1} has empty required fields.")

            if st.button("Save Inventory", type="secondary", use_container_width=True, disabled=len(errors) > 0):
                if errors:
                    st.error("Please fix errors before saving.")
                else:
                    cp_node = st.session_state.nodes[0]
                    cp_n = st.session_state.get("node_name_0", cp_node["name"]).strip()
                    cp_i = st.session_state.get("node_ip_0", cp_node["ip"]).strip()
                    cp_u = st.session_state.get("node_user_0", cp_node.get("user", "")).strip()
                    
                    workers_payload = []
                    for i in range(1, len(st.session_state.nodes)):
                        wn = st.session_state.get(f"node_name_{i}", "").strip()
                        wi = st.session_state.get(f"node_ip_{i}", "").strip()
                        if wn and wi:
                            workers_payload.append({"name": wn, "ip": wi})

                if errors:
                    for e in errors:
                        st.error(e)
                else:
                    try:
                        result = set_inventory({
                            "control_plane": {"name": cp_n, "ip": cp_i},
                            "workers": workers_payload,
                            "ssh_user":                    cp_u or "root",
                            "ssh_private_key_file":        st.session_state.get("ssh_key",        "~/.ssh/id_rsa").strip(),
                            "ansible_python_interpreter":  st.session_state.get("python_interp",  "/usr/bin/python3").strip(),
                        })
                        
                        # Sync back state
                        for i in range(len(st.session_state.nodes)):
                            st.session_state.nodes[i]["name"] = st.session_state.get(f"node_name_{i}", st.session_state.nodes[i]["name"])
                            st.session_state.nodes[i]["ip"]   = st.session_state.get(f"node_ip_{i}",   st.session_state.nodes[i]["ip"])
                            st.session_state.nodes[i]["user"] = st.session_state.get(f"node_user_{i}", st.session_state.nodes[i].get("user", ""))
                            st.session_state.nodes[i]["password"] = st.session_state.get(f"node_pass_{i}", st.session_state.nodes[i].get("password", ""))

                        st.session_state.inventory_data = result
                        st.success("Inventory saved successfully.")
                        st.rerun()
                    except _requests.HTTPError as exc:
                        st.error(f"Backend error {exc.response.status_code}: {exc.response.json().get('detail', str(exc))}")
                    except _requests.ConnectionError:
                        st.error("Cannot reach the backend. Is it running on port 8000?")
        
        with col_deploy:
            deploy_disabled = bootstrap_status == "running" or not st.session_state.nodes[0].get("ip")
            deploy_label = "Running..." if bootstrap_status == "running" else "Run Bootstrap"
            
            if st.button(deploy_label, type="primary", use_container_width=True, disabled=deploy_disabled):
                try:
                    job = deploy_component("bootstrap")
                    st.session_state.bootstrap_job_id = job["id"]
                    st.session_state.bootstrap_status = "running"
                    st.session_state.bootstrap_logs = []
                    st.rerun()
                except _requests.HTTPError as exc:
                    try:
                        error_detail = exc.response.json().get('detail', str(exc))
                    except Exception:
                        error_detail = f"HTTP {exc.response.status_code}: {exc.response.text}"
                    st.error(f"Deployment error: {error_detail}")
                except _requests.ConnectionError:
                    st.error("Cannot reach backend on port 8000.")

    # ── RIGHT: live logs or status ────────────────────────────────────────────
    with col_right:
        if bootstrap_job_id:
            st.markdown(
                "<div style='font-weight:700;font-size:0.95rem;color:#221C33;margin-bottom:0.5rem;'>"
                "Bootstrap Deployment Logs</div>",
                unsafe_allow_html=True,
            )
            
            if bootstrap_status == "running":
                st.info("Deployment in progress...")
            elif bootstrap_status == "success":
                st.success("Bootstrap completed successfully!")
            elif bootstrap_status == "failed":
                st.error("Bootstrap deployment failed.")
            
            logs = st.session_state.get("bootstrap_logs", [])
            if logs:
                console_logs(
                    [(str(i), "INFO", line) for i, line in enumerate(logs)],
                    max_height=450,
                    title="",
                )
            else:
                st.info("Waiting for logs...")
            
            # Auto-refresh while running
            if bootstrap_status == "running":
                time.sleep(3)
                st.rerun()
        else:
            st.info("Save your inventory and click **Run Bootstrap** to verify connectivity and system requirements.")

    # ── BOTTOM: SSH access commands after success ─────────────────────────────
    if bootstrap_status == "success":
        large_spacer()
        _render_ssh_access_commands()
