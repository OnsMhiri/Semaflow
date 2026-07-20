"""
components/node_selector.py
---------------------------
Reusable node selection UI component with resource visibility.
Shows available CPU/RAM for each node to help users make informed decisions.
"""

import streamlit as st
from utils.api_client import get_cluster_nodes


def render_node_selector(key: str, label: str = "Select Target Node") -> str:
    """
    Render a node selection dropdown with resource information.
    
    Args:
        key: Unique key for the selectbox widget
        label: Label text for the selector
        
    Returns:
        Selected node name (e.g., "worker1") or empty string if none selected
    """
    
    # Fetch available nodes
    try:
        nodes_data = get_cluster_nodes()
        nodes = nodes_data.get("nodes", [])
        error = nodes_data.get("error")
        
        if error:
            # Show friendly message instead of raw SSH/connection errors
            st.markdown(
                "<div style='background:#FFF7E6;border:1.5px solid #F79009;border-radius:12px;"
                "padding:1rem 1.2rem;display:flex;align-items:flex-start;gap:0.8rem;margin-bottom:0.5rem;'>"
                "<div style='font-size:1.5rem;'>⚠️</div>"
                "<div>"
                "<div style='font-weight:700;color:#B45309;margin-bottom:2px;'>Cluster Not Reachable</div>"
                "<div style='font-size:0.82rem;color:#92400E;'>The Kubernetes cluster is not responding. "
                "Make sure all VMs are running and the cluster is fully deployed before selecting a node.</div>"
                "</div></div>",
                unsafe_allow_html=True
            )
            return ""
        
        if not nodes:
            st.markdown(
                "<div style='background:#EFF6FF;border:1.5px solid #3B82F6;border-radius:12px;"
                "padding:1rem 1.2rem;display:flex;align-items:flex-start;gap:0.8rem;margin-bottom:0.5rem;'>"
                "<div style='font-size:1.5rem;'>ℹ️</div>"
                "<div>"
                "<div style='font-weight:700;color:#1D4ED8;margin-bottom:2px;'>No Nodes Found</div>"
                "<div style='font-size:0.82rem;color:#1E40AF;'>No cluster nodes are available yet. "
                "Deploy the Kubernetes cluster first.</div>"
                "</div></div>",
                unsafe_allow_html=True
            )
            return ""
        
    except Exception:
        st.markdown(
            "<div style='background:#FFF7E6;border:1.5px solid #F79009;border-radius:12px;"
            "padding:1rem 1.2rem;display:flex;align-items:flex-start;gap:0.8rem;margin-bottom:0.5rem;'>"
            "<div style='font-size:1.5rem;'>⚠️</div>"
            "<div>"
            "<div style='font-weight:700;color:#B45309;margin-bottom:2px;'>Unable to Fetch Nodes</div>"
            "<div style='font-size:0.82rem;color:#92400E;'>Could not connect to the cluster. "
            "Check that the backend is running and inventory is configured.</div>"
            "</div></div>",
            unsafe_allow_html=True
        )
        return ""
    
    # Filter to worker nodes only (don't allow deployment on control plane)
    worker_nodes = [n for n in nodes if n["role"] == "worker" and n["ready"]]
    
    if not worker_nodes:
        st.warning("No worker nodes available. Ensure at least one worker node is ready.")
        return ""
    
    # Display node selection with resource info
    st.markdown(
        f"<div style='font-weight:700;font-size:0.95rem;color:#221C33;margin-bottom:0.8rem;'>"
        f"{label}</div>",
        unsafe_allow_html=True,
    )
    
    # Create node cards
    cols = st.columns(min(len(worker_nodes), 3))
    
    selected_node = st.session_state.get(f"{key}_selected_node", "")
    
    for idx, node in enumerate(worker_nodes):
        with cols[idx % 3]:
            node_name = node["name"]
            cpu_avail = node.get("cpu_available_pct", 0)
            ram_avail = node.get("ram_available_pct", 0)
            cpu_cores = node.get("cpu_cores", 0)
            mem_gb = node.get("mem_gb", 0)
            ip = node.get("ip", "—")
            
            # Determine color based on available resources
            if cpu_avail >= 60 and ram_avail >= 60:
                border_color = "#12B76A"  # Green - lots of resources
                bg_color = "#E7F9F0"
            elif cpu_avail >= 30 and ram_avail >= 30:
                border_color = "#F79009"  # Orange - moderate resources
                bg_color = "#FEF3E4"
            else:
                border_color = "#EF4444"  # Red - low resources
                bg_color = "#FEF2F2"
            
            is_selected = selected_node == node_name
            
            # Node card
            card_style = (
                f"border:2px solid {border_color if is_selected else '#E0D8F5'};"
                f"background:{bg_color if is_selected else '#FFF'};"
                f"border-radius:12px;padding:1rem;cursor:pointer;"
                f"transition:all 0.2s;margin-bottom:0.5rem;"
            )
            
            st.markdown(
                f"<div style='{card_style}'>"
                f"<div style='font-weight:700;font-size:0.9rem;color:#221C33;margin-bottom:6px;'>"
                f"{node_name}</div>"
                f"<div style='font-size:0.75rem;color:#8B85A0;margin-bottom:8px;'>"
                f"<code style='font-size:0.72rem;'>{ip}</code></div>"
                f"<div style='font-size:0.78rem;color:#5A5278;margin-bottom:4px;'>"
                f"<b>CPU:</b> {cpu_cores} cores · {cpu_avail}% available</div>"
                f"<div style='font-size:0.78rem;color:#5A5278;'>"
                f"<b>RAM:</b> {mem_gb} GB · {ram_avail}% available</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            
            if st.button(
                "Selected" if is_selected else "Select",
                key=f"{key}_btn_{node_name}",
                use_container_width=True,
                type="primary" if is_selected else "secondary",
            ):
                st.session_state[f"{key}_selected_node"] = node_name
                st.rerun()
    
    # Show selection summary
    if selected_node:
        node_info = next((n for n in worker_nodes if n["name"] == selected_node), None)
        if node_info:
            st.success(
                f"Deployment target: **{selected_node}** "
                f"({node_info['ip']}) — "
                f"{node_info.get('cpu_available_pct', 0)}% CPU, "
                f"{node_info.get('ram_available_pct', 0)}% RAM available"
            )
    
    return selected_node


def get_selected_node(key: str) -> str:
    """
    Get the currently selected node from session state.
    
    Args:
        key: The key used in render_node_selector
        
    Returns:
        Selected node name or empty string
    """
    return st.session_state.get(f"{key}_selected_node", "")


def clear_node_selection(key: str):
    """Clear the node selection for a given key."""
    if f"{key}_selected_node" in st.session_state:
        del st.session_state[f"{key}_selected_node"]
