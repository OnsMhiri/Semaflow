"""
pages_content.py
-----------------
One render_* function per screen. Every function is self-contained:
it pulls its own mock data and draws itself. app.py just calls the
right one based on the selected nav item.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

import mock_data as md
from theme import badge, card_open, CARD_CLOSE, page_header, log_line, PURPLE, GREEN, RED, ORANGE

# ----------------------------------------------------------------------
# small shared chart helper so every plotly figure matches the theme
# ----------------------------------------------------------------------

def _style_fig(fig, height=260):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=10, b=10),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="sans-serif", color="#221C33", size=12),
        showlegend=False,
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="#EFEAF9", zeroline=False)
    return fig


def _status_badge(text: str) -> str:
    t = text.lower()
    if t in ("healthy", "success", "passed", "attached", "ready", "ok", "synced"):
        return badge(text, "green")
    if t in ("degraded", "failed", "fault", "notready", "out of sync"):
        return badge(text, "red")
    if t in ("running", "detached", "scan"):
        return badge(text, "blue")
    return badge(text, "orange")


# =========================================================================
# OVERVIEW
# =========================================================================
def render_overview():
    page_header("Overview Dashboard")

    c1, c2, c3, c4 = st.columns(4)
    tiles = [
        (c1, "Nodes Online", "5", "Current active nodes", "HEALTHY", "green"),
        (c2, "Deployment Status", "Synced", "ArgoCD auto cluster", "SYNCED", "green"),
        (c3, "Alerts", "2", "Critical Extra alerts", "DEGRADED", "red"),
        (c4, "Storage", "78%", "", "NEUTRAL", "muted"),
    ]
    for col, title, value, sub, tag, kind in tiles:
        with col:
            st.markdown(
                card_open()
                + f'<div class="sf-card-title">{title} {badge(tag, kind)}</div>'
                + f'<div class="sf-metric-value">{value}</div>'
                + (f'<div class="sf-metric-sub">{sub}</div>' if sub else "")
                + CARD_CLOSE,
                unsafe_allow_html=True,
            )
            if title == "Storage":
                st.progress(0.78)

    st.markdown("####")
    st.markdown("**Platform Components**")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            card_open()
            + f'<div class="sf-card-title">GitLab {badge("Deployed", "green")}</div>'
            + '<div style="display:flex;justify-content:space-between;">'
            + '<div><div class="sf-metric-sub">Version</div><b>16.3.4-ee</b></div>'
            + '<div><div class="sf-metric-sub">Uptime</div><b>99.98%</b></div></div>'
            + CARD_CLOSE,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            card_open()
            + f'<div class="sf-card-title">ArgoCD {badge("Running", "green")}</div>'
            + '<div style="display:flex;justify-content:space-between;">'
            + '<div><div class="sf-metric-sub">Applications</div><b>24 active apps</b></div>'
            + '<div><div class="sf-metric-sub">Sync Policy</div><b>Automated</b></div></div>'
            + CARD_CLOSE,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            card_open(accent=True)
            + f'<div class="sf-card-title">Longhorn {badge("Degraded", "red")}</div>'
            + '<div><div class="sf-metric-sub">Alert</div><b style="color:#F04438;">Disk pressure</b></div>'
            + '<div style="margin-top:4px;"><div class="sf-metric-sub">Node ID</div><b>worker-03</b></div>'
            + CARD_CLOSE,
            unsafe_allow_html=True,
        )

    st.markdown("####")
    left, right = st.columns([1.5, 1])
    with left:
        st.markdown("**Deployment Activity**")
        df = md.deployment_activity()
        fig = go.Figure()
        fig.add_bar(x=df["Day"], y=df["Production"], name="Production", marker_color=PURPLE)
        fig.add_bar(x=df["Day"], y=df["Staging"], name="Staging", marker_color="#D9CCF5")
        fig.update_layout(barmode="group")
        st.plotly_chart(_style_fig(fig, 300), use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown("**Real-Time Logs**")
        html = "".join(log_line(ts, lvl, msg) for ts, lvl, msg in md.recent_logs())
        st.markdown(f'<div class="sf-console" style="max-height:300px;">{html}</div>', unsafe_allow_html=True)
        st.button("Open Cloud Shell", use_container_width=True)


# =========================================================================
# CLUSTER (provisioning)
# =========================================================================
def render_cluster():
    page_header("Provision New Kubernetes Cluster", "Configure your nodes and track deployment status in real-time.")

    left, right = st.columns([1, 1.3])
    with left:
        st.markdown(card_open() + '<div class="sf-card-title">Inventory</div>', unsafe_allow_html=True)
        st.text_area("Control-plane nodes", "10.0.0.1\n10.0.0.2", height=70, label_visibility="visible")
        st.text_area("Worker nodes", "10.0.1.1\n10.0.1.2\n10.0.1.3", height=90)
        st.caption("Comma-separated internal IP addresses")
        st.markdown(CARD_CLOSE, unsafe_allow_html=True)

        st.markdown("####")
        st.markdown(card_open() + '<div class="sf-card-title">Deployment Steps</div>', unsafe_allow_html=True)
        steps = [
            ("Bootstrap Nodes", "done"),
            ("Preflight Checks", "done"),
            ("Kubernetes Installation", "active"),
            ("Network Addons & Storage", "pending"),
        ]
        for name, state in steps:
            icon = {"done": "✅", "active": "🔄", "pending": "⬜"}[state]
            st.markdown(f"{icon}  **{name}**")
            if state == "active":
                st.caption("Deploying kube-apiserver on control-plane...")
        st.markdown(CARD_CLOSE, unsafe_allow_html=True)

        st.markdown("####")
        c1, c2 = st.columns(2)
        c1.metric("Timeout Action", "8 min")
        c2.success("Nodes up")

    with right:
        st.markdown('<div class="sf-card-title" style="margin-top:6px;">Deployment Logs</div>', unsafe_allow_html=True)
        logs = [
            ("12:00:11", "OK", "[PLAY 1] Bootstrap nodes... OK"),
            ("12:00:45", "OK", "[PLAY 2] Preflight checks... OK"),
            ("12:00:46", "WARN", "Kernel version mismatch on worker-1"),
            ("12:00:52", "OK", "[PLAY 3] Installing k8s... RUNNING"),
            ("12:01:10", "INFO", "Checking connectivity to etcd cluster..."),
            ("12:01:18", "INFO", "Provisioning control-plane-0 certificate authorities..."),
            ("12:01:24", "INFO", "Generating kubeconfig for admin user..."),
        ]
        html = "".join(log_line(ts, lvl, msg) for ts, lvl, msg in logs)
        st.markdown(f'<div class="sf-console" style="max-height:420px;">{html}</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.button("Export Logs", use_container_width=True)
        c2.button("Copy", use_container_width=True)

    st.markdown("####")
    st.markdown("**Cluster Nodes**")
    df = md.cluster_nodes()
    st.dataframe(df, use_container_width=True, hide_index=True)


# =========================================================================
# GITLAB
# =========================================================================
def render_gitlab():
    page_header("GitLab Instance Control", "Manage repositories, CI/CD pipelines, and instance health.")
    st.button("🚀  Deploy GitLab")

    c1, c2 = st.columns([1.2, 1])
    with c1:
        st.markdown(
            card_open()
            + f'<div class="sf-card-title">Deployment Status {badge("Stable", "green")}</div>'
            + '<div style="display:flex;gap:40px;">'
            + '<div><div class="sf-metric-sub">Uptime</div><b class="sf-metric-value" style="font-size:1.3rem;">99.98%</b></div>'
            + '<div><div class="sf-metric-sub">Pod Replicas</div><b class="sf-metric-value" style="font-size:1.3rem;">3/3</b></div>'
            + '<div><div class="sf-metric-sub">Memory Load</div><b class="sf-metric-value" style="font-size:1.3rem;">4.2 GiB</b></div>'
            + '</div>' + CARD_CLOSE,
            unsafe_allow_html=True,
        )
        df = md.deployment_activity()
        fig = px.bar(df, x="Day", y="Production", color_discrete_sequence=[PURPLE])
        st.plotly_chart(_style_fig(fig, 180), use_container_width=True, config={"displayModeBar": False})
    with c2:
        st.markdown(
            card_open()
            + '<div class="sf-card-title">Repository</div>'
            + '<div class="sf-metric-sub">GIT URL</div>'
            + '<code>gitlab.com/devops/infra-as-code</code>'
            + '<div style="margin-top:10px;" class="sf-metric-sub">Branch</div>'
            + f'<b>🌿 main</b> {badge("PROTECTED", "muted")}'
            + '<div style="margin-top:10px;" class="sf-metric-sub">Latest Commit</div>'
            + '<b>#7a2c61</b><br>feat: add argo rollout templates for production'
            + '<div class="sf-metric-sub" style="margin-top:2px;">robin-devops · 2 hours ago</div>'
            + CARD_CLOSE,
            unsafe_allow_html=True,
        )

    st.markdown("####")
    st.markdown("**Recent CI Jobs**")
    jobs = md.gitlab_ci_jobs()
    show = jobs.copy()
    show["Status"] = show["Status"].apply(lambda s: _status_badge(s))
    st.write(show.to_html(escape=False, index=False), unsafe_allow_html=True)

    st.markdown("####")
    st.markdown("**Instance Runner Logs**")
    html = "".join(log_line(ts, lvl, msg) for ts, lvl, msg in md.gitlab_runner_logs())
    st.markdown(f'<div class="sf-console">{html}</div>', unsafe_allow_html=True)


# =========================================================================
# SONARQUBE
# =========================================================================
def render_sonarqube():
    page_header("Code Analysis Overview")
    st.caption("PROJECT: main-api-service · MASTER · Last scan 14 mins ago")

    c1, c2, c3, c4 = st.columns(4)
    metrics = [
        (c1, "Bugs", "12", "+3 since last scan", "red"),
        (c2, "Vulnerabilities", "0", "Stable", "green"),
        (c3, "Code Smells", "148", "-12 improved", "orange"),
        (c4, "Coverage", "84.2%", "Pass", "green"),
    ]
    for col, title, val, sub, kind in metrics:
        with col:
            st.markdown(
                card_open() + f'<div class="sf-card-title">{title}</div>'
                + f'<div class="sf-metric-value">{val}</div>'
                + f'<div class="sf-metric-sub">{sub}</div>' + CARD_CLOSE,
                unsafe_allow_html=True,
            )
    st.button("🔄  Scan Now")

    st.markdown("####")
    left, right = st.columns([1.5, 1])
    with left:
        st.markdown("**Technical Debt Trend**")
        df = md.sonar_debt_trend()
        fig = px.line(df, x="Day", y="Debt (hrs)", color_discrete_sequence=[PURPLE])
        fig.update_traces(line_shape="spline")
        st.plotly_chart(_style_fig(fig, 240), use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown("**Language Distribution**")
        df = md.sonar_language_distribution()
        fig = px.bar(df, x="Share", y="Language", orientation="h", color_discrete_sequence=[PURPLE])
        st.plotly_chart(_style_fig(fig, 150), use_container_width=True, config={"displayModeBar": False})
        st.markdown("**Health Snapshot**")
        st.markdown(f"🟢 **A** Reliability Rating  \n🟠 **B** Security Rating  \n🟣 **A** Maintainability Rating")

    st.markdown("####")
    st.markdown("**Recent Issues**")
    for _, row in md.sonarqube_issues().iterrows():
        kind = "red" if row["Severity"] == "BUG" else "orange"
        c1, c2 = st.columns([5, 1])
        with c1:
            st.markdown(f'{badge(row["Severity"], kind)} &nbsp; **{row["Title"]}**  \n<span style="color:#8B85A0;font-size:0.8rem;">{row["Meta"]}</span>', unsafe_allow_html=True)
        with c2:
            st.button("Assign", key=f'assign_{row["Title"][:12]}')


# =========================================================================
# ARGOCD
# =========================================================================
def render_argocd():
    page_header("ArgoCD Application Controller")

    c1, c2, c3, c4 = st.columns(4)
    c1.markdown(card_open() + '<div class="sf-card-title">Total Applications</div><div class="sf-metric-value">24</div>' + CARD_CLOSE, unsafe_allow_html=True)
    c2.markdown(card_open() + f'<div class="sf-card-title">Health Status</div><div class="sf-metric-value">22 {badge("Healthy","green")}</div>' + CARD_CLOSE, unsafe_allow_html=True)
    c3.markdown(card_open() + f'<div class="sf-card-title">Sync Status</div><div class="sf-metric-value">3 {badge("Out of Sync","red")}</div>' + CARD_CLOSE, unsafe_allow_html=True)
    c4.markdown(card_open() + '<div class="sf-card-title">Clusters Connected</div><div class="sf-metric-value">06</div>' + CARD_CLOSE, unsafe_allow_html=True)

    st.markdown("####")
    left, right = st.columns([1, 1.6])
    apps = md.argocd_apps()
    with left:
        st.markdown("**Application Registry**")
        options = apps["Application"].tolist()
        selected = st.radio("Select application", options, label_visibility="collapsed")
        for _, row in apps.iterrows():
            hc = "green" if row["Health"] == "Healthy" else "red"
            sc = "green" if row["Sync"] == "Synced" else "red"
            marker = "➡️" if row["Application"] == selected else "  "
            st.caption(f'{marker} {row["Cluster"]}  ·  {badge(row["Health"], hc)} {badge(row["Sync"], sc)}', unsafe_allow_html=True)

    with right:
        row = apps[apps["Application"] == selected].iloc[0]
        st.markdown(f"### {row['Application']}")
        st.caption(f"🔗 github.com/org/{row['Application']}.git")
        st.button("🔄  Sync")

        st.markdown("**Resource Topology**")
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=[0, 1, 2, 2, 2],
            y=[1, 1, 2, 1, 0],
            mode="markers+text",
            text=[row["Application"], "api-deployment", "api-pod-9x2k", "api-service", "api-endpoints"],
            textposition="top center",
            marker=dict(size=22, color=[PURPLE, "#B9A8ED", GREEN, "#B9A8ED", "#B9A8ED"]),
        ))
        for a, b in [(0, 1), (1, 2), (1, 3), (3, 4)]:
            fig.add_shape(type="line", x0=[0,1,2,2,2][a], y0=[1,1,2,1,0][a], x1=[0,1,2,2,2][b], y1=[1,1,2,1,0][b], line=dict(color="#D9CCF5"))
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        st.plotly_chart(_style_fig(fig, 220), use_container_width=True, config={"displayModeBar": False})

        st.markdown("**Recent Sync Events**")
        html = "".join(log_line(ts, lvl, msg) for ts, lvl, msg in md.argocd_sync_events())
        st.markdown(f'<div class="sf-console">{html}</div>', unsafe_allow_html=True)


# =========================================================================
# LONGHORN
# =========================================================================
def render_longhorn():
    page_header("Longhorn Block Storage", "Cloud-native distributed block storage for Kubernetes clusters.")
    st.button("➕  Create Volume")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(card_open() + '<div class="sf-card-title">Total Storage Capacity</div><div class="sf-metric-value">1.45 TiB</div>' + CARD_CLOSE, unsafe_allow_html=True)
        st.progress(0.65)
        st.caption("942 GiB used · 65%")
    c2.markdown(card_open() + '<div class="sf-card-title">Active Volumes</div><div class="sf-metric-value">42</div><div class="sf-metric-sub">↑ 4 new this week</div>' + CARD_CLOSE, unsafe_allow_html=True)
    c3.markdown(card_open() + f'<div class="sf-card-title">System Health</div><div class="sf-metric-value">{badge("Healthy","green")}</div><div class="sf-metric-sub">All 3 replicas synchronized</div>' + CARD_CLOSE, unsafe_allow_html=True)

    st.markdown("####")
    st.markdown("**Attached Volumes**")
    df = md.longhorn_volumes()
    show = df.copy()
    show["Status"] = show["Status"].apply(_status_badge)
    st.write(show.to_html(escape=False, index=False), unsafe_allow_html=True)

    st.markdown("####")
    st.markdown("**System Events**")
    html = "".join(log_line(ts, lvl, msg) for ts, lvl, msg in md.longhorn_events())
    st.markdown(f'<div class="sf-console">{html}</div>', unsafe_allow_html=True)


# =========================================================================
# MONITORING
# =========================================================================
def render_monitoring():
    page_header("Monitoring Dashboard", "Real-time performance metrics via Grafana & Prometheus")
    st.radio("Range", ["Last 1h", "Last 6h", "Last 24h", "Custom"], horizontal=True, label_visibility="collapsed")

    c1, c2 = st.columns([1.4, 1])
    with c1:
        st.markdown('<div class="sf-card-title">CPU USAGE (AGGREGATED)</div>', unsafe_allow_html=True)
        st.markdown('<div class="sf-metric-value">34.2% <span class="sf-metric-sub">of 64 Cores</span></div>', unsafe_allow_html=True)
        df = md.monitoring_cpu_series()
        fig = px.area(df, x="Time", y="CPU %", color_discrete_sequence=[PURPLE])
        st.plotly_chart(_style_fig(fig, 220), use_container_width=True, config={"displayModeBar": False})
    with c2:
        st.markdown('<div class="sf-card-title">MEMORY USAGE</div>', unsafe_allow_html=True)
        st.markdown('<div class="sf-metric-value">12.8 GiB</div>', unsafe_allow_html=True)
        st.caption("Allocated")
        st.progress(0.72)
        st.caption("16.8 GiB")
        st.caption("Buffer / Cache")
        st.progress(0.18)
        st.caption("2.1 GiB")

    st.markdown("####")
    c1, c2 = st.columns([1.4, 1])
    with c1:
        st.markdown('<div class="sf-card-title">NETWORK I/O</div>', unsafe_allow_html=True)
        df = md.monitoring_network_series()
        fig = px.line(df, x="Time", y=["Inbound (MB/s)", "Outbound (MB/s)"], color_discrete_sequence=[PURPLE, "#D9CCF5"])
        fig.update_layout(showlegend=True)
        st.plotly_chart(_style_fig(fig, 200), use_container_width=True, config={"displayModeBar": False})
    with c2:
        st.markdown('<div class="sf-card-title">POD STATUS</div> ' + badge("All Healthy", "green"), unsafe_allow_html=True)
        grid = md.pod_status_grid()
        color = {"ok": "#12B76A", "warn": "#F79009", "err": "#F04438"}
        cells = "".join(
            f'<span style="display:inline-block;width:34px;height:34px;margin:4px;border-radius:6px;'
            f'background:{color[p["status"]]};color:white;font-size:0.65rem;text-align:center;line-height:34px;">{p["name"]}</span>'
            for p in grid
        )
        st.markdown(f'<div>{cells}</div>', unsafe_allow_html=True)

    st.markdown("####")
    st.markdown("**Prometheus Scrape Events**")
    html = "".join(log_line(ts, lvl, msg) for ts, lvl, msg in md.prometheus_events())
    st.markdown(f'<div class="sf-console">{html}</div>', unsafe_allow_html=True)


# =========================================================================
# PROJECTS
# =========================================================================
def render_projects():
    page_header("Projects & Pipelines", "Real-time status of CI/CD orchestration and technical debt metrics.")
    c1, c2 = st.columns(2)
    c1.button("➕  New Pipeline", use_container_width=True)
    c2.button("🕐  View History", use_container_width=True)

    left, right = st.columns([1.3, 1])
    with left:
        st.markdown("**Recent Pipeline Runs**")
        for _, row in md.pipeline_runs().iterrows():
            kind = "green" if row["Status"] == "Passed" else "red"
            c1, c2, c3 = st.columns([3, 1, 1])
            c1.markdown(f'**{row["Pipeline"]}**  \n<span style="color:#8B85A0;font-size:0.8rem;">Triggered by: {row["Trigger"]}</span>', unsafe_allow_html=True)
            c2.markdown(badge(row["Status"], kind), unsafe_allow_html=True)
            c3.caption(row["When"])
    with right:
        st.markdown(f'**Detailed Issues** {badge("High", "red")}', unsafe_allow_html=True)
        st.markdown(
            card_open(accent=True)
            + '<b>SonarQube Analysis Failed</b><br>'
            + '<span class="sf-metric-sub">Remediation:</span><br>'
            + '<span style="font-size:0.82rem;">Check SonarQube logs for connectivity issues with the database. Ensure the container <code>sonarqube-db-svc</code> is responding on port 5432.</span>'
            + CARD_CLOSE,
            unsafe_allow_html=True,
        )
        c1, c2 = st.columns(2)
        c1.button("Retry Analysis", use_container_width=True)
        c2.button("Ignore", use_container_width=True)

    st.markdown("####")
    left, right = st.columns(2)
    with left:
        st.markdown("**Pipeline Velocity Trends**")
        df = md.pipeline_velocity()
        fig = px.bar(df, x="Week", y="Runs", color_discrete_sequence=[PURPLE])
        st.plotly_chart(_style_fig(fig, 200), use_container_width=True, config={"displayModeBar": False})
    with right:
        st.markdown("**Deployment Health Index**")
        st.markdown('<div class="sf-metric-value">94.2%</div><div class="sf-metric-sub">Compared to 88.1% in the previous sprint</div>', unsafe_allow_html=True)
        st.progress(0.94)
        st.caption("📍 Primary: EU-Central-1")


# =========================================================================
# SETTINGS
# =========================================================================
def render_settings():
    page_header("Platform Settings", "Manage global configurations, integrations, and platform state.")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown(card_open() + f'<div class="sf-card-title">⚙️ API Configuration {badge("v1.4 Stable","muted")}</div>', unsafe_allow_html=True)
        st.text_input("API Endpoint", "https://api.ops.internship.dev/v1")
        st.text_input("Timeout (ms)", "10000")
        st.text_input("Auth Token", "••••••••••••••••••••", type="password")
        st.caption("Never share your API keys in public repositories.")
        st.markdown(CARD_CLOSE, unsafe_allow_html=True)
    with c2:
        st.markdown(card_open() + '<div class="sf-card-title">👤 User Management</div>', unsafe_allow_html=True)
        st.markdown("🟣 **Jane Doe**  \n<span class='sf-metric-sub'>ADMIN</span>", unsafe_allow_html=True)
        st.markdown("🟢 **Alex Smith**  \n<span class='sf-metric-sub'>OPERATOR</span>", unsafe_allow_html=True)
        st.button("➕  Add Team Member")
        st.markdown(CARD_CLOSE, unsafe_allow_html=True)

    st.markdown("####")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(card_open() + '<div class="sf-card-title">🔔 Notification Preferences</div>', unsafe_allow_html=True)
        st.toggle("Slack Alerts — Real-time incident reporting", value=True)
        st.toggle("Email Digest — Daily system health summary", value=False)
        st.markdown(CARD_CLOSE, unsafe_allow_html=True)
    with c2:
        st.markdown(
            '<div class="sf-card" style="border-color:#FBD5D2;background:#FFF7F6;">'
            '<div class="sf-card-title" style="color:#F04438;">⚠️ Platform Reset</div>'
            '<div style="font-size:0.82rem;color:#8B85A0;margin-bottom:10px;">'
            'Clears all configuration files, database records, and logs. This action cannot be undone.</div>',
            unsafe_allow_html=True,
        )
        st.button("🗑️  Reset Platform", type="primary")
        st.markdown(CARD_CLOSE, unsafe_allow_html=True)

    st.markdown("####")
    c1, c2, c3 = st.columns([3, 1, 1])
    c2.button("Discard Changes", use_container_width=True)
    c3.button("Save All Changes", type="primary", use_container_width=True)
