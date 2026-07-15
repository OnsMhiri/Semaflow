"""
pages/cluster.py
----------------
Kubernetes cluster provisioning and management page.
"""

import streamlit as st
import mock_data as md
from components import page_header, console_logs, status_badge, render_table


def render_cluster():
    """Render the cluster provisioning page."""
    page_header("Provision Kubernetes Cluster")

    # Ansible Controller Check
    st.markdown('<div class="sf-card">', unsafe_allow_html=True)
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        st.markdown('<div class="sf-card-title">Ansible Controller Status</div>', unsafe_allow_html=True)
    with col2:
        ansible_installed = st.session_state.get("ansible_verified", True)
        if ansible_installed:
            st.markdown(f'{status_badge("Verified")}', unsafe_allow_html=True)
        else:
            st.markdown(f'{status_badge("Not Found")}', unsafe_allow_html=True)
    with col3:
        if st.button("🔍 Verify", key="verify_ansible", use_container_width=True):
            st.session_state.ansible_verified = True
            st.success("✓ Ansible controller verified")
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    if not st.session_state.get("ansible_verified", True):
        st.warning("⚠️ Please verify Ansible controller before proceeding")
        st.stop()

    st.markdown("####")

    left, right = st.columns([1, 1.3])
    
    # Left column - Configuration
    with left:
        st.markdown('<div class="sf-card">', unsafe_allow_html=True)
        st.markdown('<div class="sf-card-title">Node Configuration</div>', unsafe_allow_html=True)
        
        # Initialize session state for IPs
        if "control_plane_ips" not in st.session_state:
            st.session_state.control_plane_ips = ["10.0.0.1", "10.0.0.2"]
        if "worker_ips" not in st.session_state:
            st.session_state.worker_ips = ["10.0.1.1", "10.0.1.2", "10.0.1.3"]
        
        # Control Plane IPs
        st.markdown("**Control Plane Nodes**")
        for i, ip in enumerate(st.session_state.control_plane_ips):
            col1, col2 = st.columns([5, 1])
            with col1:
                new_ip = st.text_input(
                    f"Control {i+1}",
                    value=ip,
                    key=f"cp_{i}",
                    label_visibility="collapsed"
                )
                st.session_state.control_plane_ips[i] = new_ip
            with col2:
                if len(st.session_state.control_plane_ips) > 1:
                    if st.button("❌", key=f"rm_cp_{i}", use_container_width=True):
                        st.session_state.control_plane_ips.pop(i)
                        st.rerun()
        
        if st.button("➕ Add Control Plane", use_container_width=True, type="secondary"):
            st.session_state.control_plane_ips.append("")
            st.rerun()
        
        st.markdown("####")
        
        # Worker IPs
        st.markdown("**Worker Nodes**")
        for i, ip in enumerate(st.session_state.worker_ips):
            col1, col2 = st.columns([5, 1])
            with col1:
                new_ip = st.text_input(
                    f"Worker {i+1}",
                    value=ip,
                    key=f"worker_{i}",
                    label_visibility="collapsed"
                )
                st.session_state.worker_ips[i] = new_ip
            with col2:
                if len(st.session_state.worker_ips) > 1:
                    if st.button("❌", key=f"rm_worker_{i}", use_container_width=True):
                        st.session_state.worker_ips.pop(i)
                        st.rerun()
        
        if st.button("➕ Add Worker", use_container_width=True, type="secondary"):
            st.session_state.worker_ips.append("")
            st.rerun()
        
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown("####")
        
        # Deployment Button
        if st.button("🚀 Start Deployment", use_container_width=True, type="primary"):
            st.session_state.deployment_started = True
            st.success("✓ Deployment initiated")
        
        st.markdown("####")
        
        # Deployment Steps
        if st.session_state.get("deployment_started", False):
            st.markdown('<div class="sf-card">', unsafe_allow_html=True)
            st.markdown('<div class="sf-card-title">Progress</div>', unsafe_allow_html=True)
            
            steps = [
                ("Bootstrap", "done", "✅"),
                ("Preflight", "done", "✅"),
                ("K8s Install", "active", "🔄"),
                ("Network", "pending", "⏳"),
            ]
            
            for name, state, icon in steps:
                col1, col2 = st.columns([0.15, 0.85])
                with col1:
                    st.markdown(f"<h3 style='margin:0;'>{icon}</h3>", unsafe_allow_html=True)
                with col2:
                    st.markdown(f"**{name}**")
                    if state == "active":
                        st.progress(0.65)
            
            st.markdown('</div>', unsafe_allow_html=True)

    
    # Right column - Deployment Logs
    with right:
        console_logs(
            [
                ("12:00:11", "OK", "[PLAY 1] Bootstrap nodes... OK"),
                ("12:00:45", "OK", "[PLAY 2] Preflight checks... OK"),
                ("12:00:46", "WARN", "Kernel version mismatch on worker-1"),
                ("12:00:52", "OK", "[PLAY 3] Installing k8s... RUNNING"),
                ("12:01:10", "INFO", "Checking connectivity to etcd cluster..."),
                ("12:01:18", "INFO", "Provisioning control-plane-0 certificates..."),
                ("12:01:24", "INFO", "Generating kubeconfig for admin user..."),
            ],
            max_height=500,
            title="Deployment Logs"
        )

    st.markdown("####")
    
    # Cluster Nodes Table
    st.markdown('<div class="sf-card-title">Cluster Nodes</div>', unsafe_allow_html=True)
    st.markdown('<div style="margin-top:12px;"></div>', unsafe_allow_html=True)
    
    df = md.cluster_nodes()
    render_table(df, status_columns=["Status"])

