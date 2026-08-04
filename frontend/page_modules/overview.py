"""
page_modules/overview.py
------------------------
Per-user overview dashboard.
  - Personalised welcome banner with username
  - User's own project count from GET /projects?owner=<username>
  - Platform component grid (live from GET /components)
  - Deployment activity Gantt (live from GET /jobs)
"""

from datetime import datetime, timedelta, timezone
import time

import plotly.graph_objects as go
import streamlit as st

from components import page_header, metric_card, small_spacer, large_spacer
from utils.api_client import BASE_URL, get_platform_status, list_components, list_jobs

import requests as _req

# ── tool config ───────────────────────────────────────────────────────────────

_TOOL_ORDER = [
    "kubernetes_cluster",
    "longhorn",
    "gitlab",
    "argocd",
    "monitoring",
    "sonarqube",
]

_LABELS = {
    "kubernetes_cluster": "Kubernetes",
    "longhorn":           "Longhorn",
    "gitlab":             "GitLab",
    "argocd":             "ArgoCD",
    "monitoring":         "Monitoring",
    "sonarqube":          "SonarQube",
}

_COLORS = {
    "kubernetes_cluster": "#326CE5",
    "longhorn":           "#FF9933",
    "gitlab":             "#FC6D26",
    "argocd":             "#EF7B4D",
    "monitoring":         "#E6522C",
    "sonarqube":          "#4E9BCD",
}

_ICONS = {
    "kubernetes_cluster": "☸️",
    "longhorn":           "💾",
    "gitlab":             "🦊",
    "argocd":             "🐙",
    "monitoring":         "📈",
    "sonarqube":          "🧪",
}

_DESC = {
    "kubernetes_cluster": "Control plane + workers",
    "longhorn":           "Distributed block storage",
    "gitlab":             "GitLab CE + Container Registry",
    "argocd":             "GitOps continuous delivery",
    "monitoring":         "Grafana + Prometheus",
    "sonarqube":          "Code quality & security",
}


# ── helpers ───────────────────────────────────────────────────────────────────

def _fetch_platform():
    try:
        return get_platform_status(), list_components()
    except Exception:
        return None, None


def _fetch_user_projects(username: str) -> int:
    try:
        r = _req.get(f"{BASE_URL}/projects", params={"owner": username}, timeout=6)
        r.raise_for_status()
        return len(r.json())
    except Exception:
        return 0


def _parse_ts(ts: str):
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except Exception:
        return None


# ── page ──────────────────────────────────────────────────────────────────────

def render_overview():
    username  = st.session_state.get("username", "")
    full_name = st.session_state.get("full_name", "") or username

    # ── auto-refresh for live updates ─────────────────────────────────────────
    # Check if there are any active jobs and auto-refresh every 3 seconds
    if "overview_last_refresh" not in st.session_state:
        st.session_state.overview_last_refresh = time.time()
    
    # ── personalised welcome banner ───────────────────────────────────────────
    hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 18 else "Good evening"

    user_project_count = _fetch_user_projects(username)

    st.markdown(
        f"""
        <div style="background:linear-gradient(135deg,#7C3AED 0%,#5B21B6 100%);
                    border-radius:16px;padding:1.4rem 1.8rem;margin-bottom:1.4rem;
                    display:flex;justify-content:space-between;align-items:center;
                    box-shadow:0 4px 20px rgba(124,58,237,0.25);">
          <div>
            <div style="font-size:1.25rem;font-weight:800;color:#fff;
                        letter-spacing:-0.02em;">{greeting}, {full_name} 👋</div>
            <div style="font-size:0.82rem;color:rgba(255,255,255,0.7);margin-top:4px;">
              You have <b style="color:#fff;">{user_project_count}</b> project
              {"s" if user_project_count != 1 else ""} on this platform.
            </div>
          </div>
          <div style="font-size:0.75rem;color:rgba(255,255,255,0.55);text-align:right;">
            <div style="font-weight:700;color:rgba(255,255,255,0.8);">Semaflow</div>
            <div>DevOps Operations Platform</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── fetch platform data ───────────────────────────────────────────────────
    platform, all_components = _fetch_platform()

    if platform is None:
        st.warning(
            "Cannot reach the backend on port 8000. "
            "Run: `uvicorn backend.app.main:app --reload --port 8000`",
            icon="🔌",
        )
        return

    comp_by_name = {c["name"]: c for c in all_components}
    tools = [comp_by_name[n] for n in _TOOL_ORDER if n in comp_by_name]

    deployed_raw  = platform.get("deployed",  [])
    remaining_raw = platform.get("remaining", [])

    def _names(lst):
        return [
            item["name"] if isinstance(item, dict) else item
            for item in lst
            if (isinstance(item, dict) and item.get("name") in _TOOL_ORDER)
            or (isinstance(item, str) and item in _TOOL_ORDER)
        ]

    deployed_names  = _names(deployed_raw)
    remaining_names = _names(remaining_raw)
    total           = len(_TOOL_ORDER)
    running_tools   = [t for t in tools if t["status"] == "running"]
    failed_tools    = [t for t in tools if t["status"] == "failed"]

    # Also check for actual running jobs from the job system
    try:
        active_jobs = [j for j in list_jobs(owner=username) if j.get("status") == "running"]
        # If there are active jobs but no running tools, there might be a status sync issue
        if active_jobs and not running_tools:
            running_tools = active_jobs  # Use job count as fallback
    except Exception:
        active_jobs = []

    # ── top metrics ───────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card(
            title="Deployed",
            value=str(len(deployed_names)),
            subtitle=f"of {total} tools",
            badge_text="LIVE" if deployed_names else "NONE",
            badge_kind="green" if deployed_names else "gray",
        )
    with c2:
        metric_card(
            title="Running",
            value=str(len(running_tools)),
            subtitle="jobs in progress",
            badge_text="ACTIVE" if running_tools else "IDLE",
            badge_kind="blue" if running_tools else "gray",
        )
    with c3:
        metric_card(
            title="Failed",
            value=str(len(failed_tools)),
            subtitle="need attention",
            badge_text="OK" if not failed_tools else "CHECK",
            badge_kind="green" if not failed_tools else "red",
        )
    with c4:
        pct = int(len(deployed_names) / total * 100) if total else 0
        st.markdown(
            f"""
            <div style='background:#fff;border:1px solid #E0D8F5;border-radius:14px;padding:1.2rem;min-height:140px;display:flex;flex-direction:column;align-items:center;justify-content:center;'>
                <div style='font-size:0.8rem;color:#5A5278;font-weight:700;margin-bottom:0.8rem;align-self:flex-start;'>Working Percent</div>
                <div style='width:74px;height:74px;border-radius:50%;background:conic-gradient(#12B76A {pct}%, #E0D8F5 0);display:flex;align-items:center;justify-content:center;'>
                    <div style='width:56px;height:56px;background:#fff;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:1.1rem;color:#221C33;'>
                        {pct}%
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True
        )

    large_spacer()

    # ── component grid ────────────────────────────────────────────────────────
    st.markdown(
        '<div style="font-size:1rem;font-weight:700;color:#221C33;margin-bottom:0.7rem;">'
        "Platform Components</div>",
        unsafe_allow_html=True,
    )
    small_spacer()

    _BADGE = {
        "deployed":  "#12B76A",
        "running":   "#2563EB",
        "failed":    "#EF4444",
        "remaining": "#9CA3AF",
    }

    rows = [tools[i:i+3] for i in range(0, len(tools), 3)]
    for row in rows:
        cols = st.columns(3)
        for col, comp in zip(cols, row):
            name       = comp["name"]
            status     = comp["status"]
            color      = _COLORS[name]
            badge_color = _BADGE.get(status, "#9CA3AF")
            job_id     = comp.get("last_job_id") or "—"
            updated    = (comp.get("last_updated") or "")[:10] or "—"

            with col:
                st.markdown(
                    f"""
                    <div style="background:#fff;border:1px solid #E0D8F5;
                                border-left:4px solid {color};border-radius:14px;
                                padding:1rem 1.1rem;min-height:115px;">
                      <div style="display:flex;justify-content:space-between;
                                  align-items:center;margin-bottom:8px;">
                        <div style="display:flex;align-items:center;gap:7px;">
                          <span style="font-size:1.3rem;">{_ICONS[name]}</span>
                          <span style="font-weight:700;font-size:0.9rem;
                                       color:#221C33;">{_LABELS[name]}</span>
                        </div>
                        <span style="background:{badge_color}22;color:{badge_color};
                                     border:1px solid {badge_color}55;border-radius:20px;
                                     font-size:0.7rem;font-weight:700;padding:2px 9px;">
                          {status.upper()}
                        </span>
                      </div>
                      <div style="font-size:0.78rem;color:#8B85A0;
                                  margin-bottom:6px;line-height:1.4;">{_DESC[name]}</div>
                      <div style="font-size:0.68rem;color:#C4BFDA;">
                        last job: <code style="font-size:0.66rem;">
                        {job_id[:14] if job_id != "—" else "—"}</code>
                        &nbsp;·&nbsp; {updated}
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        small_spacer()

    large_spacer()

    # ── deployment activity Gantt ─────────────────────────────────────────────
    st.markdown(
        "<div style='font-size:1rem;font-weight:700;color:#221C33;"
        "margin-bottom:0.5rem;'>📊 Deployment Activity</div>",
        unsafe_allow_html=True,
    )

    range_opt = st.radio(
        "range", ["Last 24 h", "Last 7 d", "All time"],
        horizontal=True, label_visibility="collapsed", key="deploy_range",
    )

    try:
        jobs = list_jobs(owner=username)  # Filter by current user
    except Exception:
        jobs = []

    jobs = [j for j in jobs if j.get("started_at")]

    if not jobs:
        st.info("No deployment jobs recorded yet. Deploy a component to see activity here.")
        return

    now = datetime.now(timezone.utc)
    cutoff = {
        "Last 24 h": now - timedelta(hours=24),
        "Last 7 d":  now - timedelta(days=7),
        "All time":  datetime.min.replace(tzinfo=timezone.utc),
    }[range_opt]

    filtered = [j for j in jobs if (_parse_ts(j["started_at"]) or now) >= cutoff]

    if not filtered:
        st.info("No deployments in the selected period.")
        return

    _JOB_LABEL = {
        "k8s": "Kubernetes", "bootstrap": "Bootstrap",
        "preflight": "Preflight", "reset": "Reset",
        **{k: v for k, v in _LABELS.items()},
    }
    _JOB_COLOR = {
        "success": "#12B76A", "failed": "#EF4444",
        "running": "#3B82F6", "queued": "#9CA3AF",
    }

    fig = go.Figure()
    for j in sorted(filtered, key=lambda x: x.get("started_at", "")):
        t_start = _parse_ts(j["started_at"])
        t_end   = _parse_ts(j.get("finished_at")) or now
        label   = _JOB_LABEL.get(j["component"], j["component"].replace("_", " ").title())
        color   = _JOB_COLOR.get(j["status"], "#9CA3AF")
        dur_s   = max(int((t_end - t_start).total_seconds()), 1)
        fig.add_trace(go.Bar(
            name=label, x=[dur_s], y=[label],
            base=[t_start.timestamp() * 1000],
            orientation="h", marker_color=color,
            hovertemplate=(
                f"<b>{label}</b><br>Status: {j['status']}<br>"
                f"Started: {str(t_start)[:19]}<br>Duration: {dur_s}s<extra></extra>"
            ),
            showlegend=False,
        ))

    all_starts = [_parse_ts(j["started_at"]).timestamp() * 1000 for j in filtered]
    all_ends   = [(_parse_ts(j.get("finished_at")) or now).timestamp() * 1000 for j in filtered]
    x_min = min(all_starts) - 5000
    x_max = max(all_ends)   + 5000
    span  = max(x_max - x_min, 1)
    tick_vals = [int(x_min + span * i / 5) for i in range(6)]
    tick_text = [
        datetime.fromtimestamp(v / 1000, tz=timezone.utc).strftime("%d/%m %H:%M")
        for v in tick_vals
    ]

    for s_key, color in _JOB_COLOR.items():
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers",
            marker=dict(size=10, color=color, symbol="square"),
            name=s_key.title(), showlegend=True,
        ))

    fig.update_layout(
        barmode="overlay",
        plot_bgcolor="#F8F5FF", paper_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=0, r=0, t=8, b=0),
        height=max(180, len(filtered) * 36 + 60),
        xaxis=dict(tickvals=tick_vals, ticktext=tick_text,
                   tickfont=dict(size=10, color="#8B85A0"),
                   gridcolor="#E0D8F5", showgrid=True, zeroline=False),
        yaxis=dict(tickfont=dict(size=11, color="#5A5278"),
                   gridcolor="#E0D8F5", autorange="reversed"),
        hoverlabel=dict(bgcolor="white", bordercolor="#E0D8F5", font_size=12),
        legend=dict(orientation="h", x=0, y=-0.18,
                    font=dict(size=11, color="#5A5278")),
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

    # ── auto-refresh for dynamic updates ──────────────────────────────────────
    # Automatically refresh every 3 seconds when there are running jobs
    if running_tools:
        time.sleep(3)
        st.rerun()
