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
    workers = [{"name": ..., "ip": ..., "password": ..., "sudo_user": ...}, ...]
    """
    try:
        k8s = parsed["all"]["children"]["k8s_cluster"]["children"]
        cp_name, cp_data = next(iter(k8s["control_plane"]["hosts"].items()))
        cp_ip = cp_data.get("ansible_host", "")
        workers = [
            {"name": n, "ip": d.get("ansible_host", ""), "password": "", "sudo_user": ""}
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
        return "controlplane", "", [{"name": "worker1", "ip": "", "password": "", "sudo_user": ""}], \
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
    
    for idx, node in enumerate(all_nodes):
        if node["ip"]:
            cmd = f"ssh -i {ssh_key} {ssh_user}@{node['ip']}"
            
            st.markdown(
                f"""
                <div style="background:#FFFFFF;border:1px solid #12B76A;border-radius:8px;
                            padding:10px 14px;margin-bottom:10px;">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <span style="font-weight:700;font-size:0.88rem;color:#221C33;">{node['name']}</span>
                    <span style="font-size:0.72rem;color:#8B85A0;background:#F0EBFF;
                                 padding:3px 8px;border-radius:12px;">{node['role']}</span>
                  </div>
                  <div style="font-size:0.75rem;color:#5A5278;margin-bottom:8px;">
                    IP: <code style="background:#F8F5FF;padding:2px 6px;border-radius:4px;">{node['ip']}</code>
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            
            # Use Streamlit's built-in code display with native copy
            col1, col2 = st.columns([0.9, 0.1])
            with col1:
                st.code(cmd, language="bash")
            with col2:
                if st.button("📋", key=f"copy_{node['name']}_{idx}", help="Click to copy command"):
                    st.session_state[f"copied_{idx}"] = True
                    # Use st.write with custom component for clipboard
                    st.toast(f"Copied command for {node['name']}!", icon="✅")
    
    st.markdown("</div>", unsafe_allow_html=True)


# ── main page ─────────────────────────────────────────────────────────────────

def render_bootstrap():
    page_header(
        "Bootstrap",
        "Verify Ansible controller and configure VM inventory",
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

    if "worker_rows" not in st.session_state:
        st.session_state.worker_rows = workers_saved or [{"name": "worker1", "ip": "", "password": "", "sudo_user": ""}]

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

        # control plane
        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:0.8rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "Control Plane</div>",
            unsafe_allow_html=True,
        )
        c1, c2, c3, c4 = st.columns([1.6, 2, 2, 1.8])
        with c1:
            st.text_input("Hostname", value=cp_name, placeholder="controlplane", key="cp_name")
        with c2:
            st.text_input("IP Address", value=cp_ip, placeholder="192.168.1.10", key="cp_ip")
        with c3:
            st.text_input(
                "Password",
                value="",
                type="password",
                placeholder="VM root password",
                key="cp_password",
                help="Root password used once for SSH key setup via sshpass",
            )
        with c4:
            st.text_input(
                "Sudo Username",
                value="cp",
                placeholder="e.g. cp, ubuntu",
                key="cp_sudo_user",
                help=(
                    "Non-root login account on this VM used to inject the SSH key "
                    "when direct root/password login is disabled. Each VM can use "
                    "a different account — this one is specific to the control plane."
                ),
            )
        st.markdown("</div>", unsafe_allow_html=True)

        # workers
        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:0.8rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "Worker Nodes</div>",
            unsafe_allow_html=True,
        )
        for i, row in enumerate(st.session_state.worker_rows):
            wc1, wc2, wc3, wc4, wc5 = st.columns([1.6, 2, 1.8, 1.8, 0.9])
            with wc1:
                st.text_input(
                    "Hostname",
                    value=row["name"], placeholder=f"worker{i+1}",
                    key=f"w_name_{i}",
                    label_visibility="visible" if i == 0 else "collapsed",
                )
            with wc2:
                st.text_input(
                    "IP Address",
                    value=row["ip"], placeholder="192.168.1.11",
                    key=f"w_ip_{i}",
                    label_visibility="visible" if i == 0 else "collapsed",
                )
            with wc3:
                st.text_input(
                    "Password",
                    value="",
                    type="password",
                    placeholder="VM root password",
                    key=f"w_password_{i}",
                    label_visibility="visible" if i == 0 else "collapsed",
                    help="Root password used once for SSH key setup via sshpass",
                )
            with wc4:
                st.text_input(
                    "Sudo Username",
                    value=row.get("sudo_user", ""),
                    placeholder=f"e.g. w{i+1}, ubuntu",
                    key=f"w_sudo_user_{i}",
                    label_visibility="visible" if i == 0 else "collapsed",
                    help=(
                        "Non-root login account on this specific VM used to inject "
                        "the SSH key. Each worker can use a different account."
                    ),
                )
            with wc5:
                is_last = i == len(st.session_state.worker_rows) - 1
                if st.button("➕" if is_last else "🗑️", key=f"w_btn_{i}", use_container_width=True):
                    # sync widget values back to list before mutating
                    for j in range(len(st.session_state.worker_rows)):
                        st.session_state.worker_rows[j]["name"]      = st.session_state.get(f"w_name_{j}",      st.session_state.worker_rows[j]["name"])
                        st.session_state.worker_rows[j]["ip"]        = st.session_state.get(f"w_ip_{j}",        st.session_state.worker_rows[j]["ip"])
                        st.session_state.worker_rows[j]["password"]  = st.session_state.get(f"w_password_{j}",  "")
                        st.session_state.worker_rows[j]["sudo_user"] = st.session_state.get(f"w_sudo_user_{j}", st.session_state.worker_rows[j].get("sudo_user", ""))
                    if is_last:
                        n = len(st.session_state.worker_rows) + 1
                        st.session_state.worker_rows.append({"name": f"worker{n}", "ip": "", "password": "", "sudo_user": ""})
                    elif len(st.session_state.worker_rows) > 1:
                        st.session_state.worker_rows.pop(i)
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

        # SSH / ansible settings
        st.markdown(
            "<div style='background:#FFFFFF;border:1px solid #E0D8F5;border-radius:14px;"
            "padding:1.2rem 1.4rem 0.8rem;margin-bottom:1rem;'>"
            "<div style='font-size:0.95rem;font-weight:700;color:#221C33;margin-bottom:0.8rem;'>"
            "SSH &amp; Ansible Settings</div>",
            unsafe_allow_html=True,
        )
        s1, s2 = st.columns(2)
        with s1:
            st.text_input("SSH User", value=ssh_user, placeholder="root", key="ssh_user")
        with s2:
            st.text_input("Private Key Path", value=ssh_key, placeholder="~/.ssh/id_rsa", key="ssh_key")
        s3, s4 = st.columns(2)
        with s3:
            st.text_input(
                "Python Interpreter", value=python_interp,
                placeholder="/usr/bin/python3", key="python_interp",
            )
        with s4:
            st.text_input(
                "Default Sudo Username (fallback)",
                value="",
                placeholder="e.g. ubuntu — leave blank to require per-VM usernames above",
                key="ssh_sudo_user",
                help=(
                    "Used only as a fallback for any VM whose own 'Sudo Username' field "
                    "above (Control Plane / Worker Nodes) is left blank. Since each VM here "
                    "typically has a different login account, prefer setting it per-VM above "
                    "rather than relying on this shared default."
                ),
            )
        st.markdown("</div>", unsafe_allow_html=True)

        # save button
        col_save, col_deploy = st.columns(2)
        with col_save:
            if st.button("Save Inventory", type="secondary", use_container_width=True):
                # Keep sudo_user alongside name/ip so it survives the reset below;
                # it isn't sent to the backend (not part of the ansible inventory
                # schema) but the UI should retain it just like it does for name/ip.
                workers_full = [
                    {"name": st.session_state.get(f"w_name_{i}", "").strip(),
                     "ip":   st.session_state.get(f"w_ip_{i}",   "").strip(),
                     "sudo_user": st.session_state.get(f"w_sudo_user_{i}", "").strip()}
                    for i in range(len(st.session_state.worker_rows))
                    if st.session_state.get(f"w_name_{i}", "").strip()
                    and st.session_state.get(f"w_ip_{i}",   "").strip()
                ]
                workers_payload = [{"name": w["name"], "ip": w["ip"]} for w in workers_full]
                cp_n = st.session_state.get("cp_name", "").strip()
                cp_i = st.session_state.get("cp_ip",   "").strip()

                errors = []
                if not cp_n:  errors.append("Control-plane hostname is required.")
                if not cp_i:  errors.append("Control-plane IP is required.")
                if not workers_payload: errors.append("At least one worker with hostname and IP is required.")

                if errors:
                    for e in errors:
                        st.error(e)
                else:
                    try:
                        result = set_inventory({
                            "control_plane": {"name": cp_n, "ip": cp_i},
                            "workers": workers_payload,
                            "ssh_user":                   st.session_state.get("ssh_user",       "root").strip(),
                            "ssh_private_key_file":        st.session_state.get("ssh_key",        "~/.ssh/id_rsa").strip(),
                            "ansible_python_interpreter":  st.session_state.get("python_interp",  "/usr/bin/python3").strip(),
                        })
                        # ── update session state so right panel reflects new data immediately
                        st.session_state.inventory_data = result
                        st.session_state.worker_rows    = [
                            {**w, "password": ""} for w in workers_full
                        ]
                        st.success("Inventory saved successfully.")
                        st.rerun()
                    except _requests.HTTPError as exc:
                        st.error(f"Backend error {exc.response.status_code}: {exc.response.json().get('detail', str(exc))}")
                    except _requests.ConnectionError:
                        st.error("Cannot reach the backend. Is it running on port 8000?")

        with col_deploy:
            deploy_disabled = bootstrap_status == "running" or not cp_ip
            deploy_label = "Running..." if bootstrap_status == "running" else "Run Bootstrap"

            if st.button(deploy_label, type="primary", use_container_width=True, disabled=deploy_disabled):
                # Build per-VM password map: {ip: password}
                cp_i   = st.session_state.get("cp_ip",       "").strip()
                cp_pwd = st.session_state.get("cp_password", "").strip()
                cp_sudo = st.session_state.get("cp_sudo_user", "").strip()
                vm_passwords: dict = {}
                vm_sudo_users: dict = {}
                if cp_i and cp_pwd:
                    vm_passwords[cp_i] = cp_pwd
                if cp_i and cp_sudo:
                    vm_sudo_users[cp_i] = cp_sudo
                for i in range(len(st.session_state.worker_rows)):
                    w_ip    = st.session_state.get(f"w_ip_{i}",        "").strip()
                    w_pwd   = st.session_state.get(f"w_password_{i}",  "").strip()
                    w_sudo  = st.session_state.get(f"w_sudo_user_{i}", "").strip()
                    if w_ip and w_pwd:
                        vm_passwords[w_ip] = w_pwd
                    if w_ip and w_sudo:
                        vm_sudo_users[w_ip] = w_sudo
                # Global fallback sudo user, used for any VM without its own entry above
                sudo_user = st.session_state.get("ssh_sudo_user", "").strip()
                try:
                    job = deploy_component(
                        "bootstrap",
                        vm_passwords=vm_passwords,
                        ssh_sudo_user=sudo_user,
                        vm_sudo_users=vm_sudo_users,
                    )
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