"""
app.py
------
Entry point for the Semaflow internal-ops dashboard.

Run with:
    uv run streamlit run app.py
    
or with the full path:
    streamlit run /home/chakster/Documents/Internship-Devops/frontend/app.py
"""

import streamlit as st

from theme import inject_base_css, PURPLE
from page_modules import (
    render_overview,
    render_cluster,
    render_gitlab,
    render_sonarqube,
    render_argocd,
    render_longhorn,
    render_monitoring,
    render_projects,
    render_settings,
)

# Page Configuration
st.set_page_config(
    page_title="Semaflow · Technical Operations",
    page_icon="🛠️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Inject custom CSS
inject_base_css()

# Navigation Items
NAV_ITEMS = [
    ("Overview", "🏠", render_overview),
    ("Cluster", "🧩", render_cluster),
    ("GitLab", "🦊", render_gitlab),
    ("SonarQube", "🧪", render_sonarqube),
    ("ArgoCD", "🐙", render_argocd),
    ("Longhorn", "💾", render_longhorn),
    ("Monitoring", "📈", render_monitoring),
    ("Projects", "📁", render_projects),
]

def _init_state():
    """Initialize session state variables."""
    st.session_state.setdefault("authenticated", False)
    st.session_state.setdefault("username", "")
    st.session_state.setdefault("nav", "Overview")


def render_login():
    """Render the login page."""
    st.markdown(
        f"""
        <div style="display:flex;justify-content:center;align-items:center;min-height:75vh;">
          <div style="background:white;border:1px solid #EDE8F8;border-radius:20px;
                      padding:48px 40px;width:400px;box-shadow:0 10px 40px rgba(90,40,180,0.15);">
            <div style="text-align:center;margin-bottom:32px;">
              <div style="width:64px;height:64px;background:linear-gradient(135deg, {PURPLE} 0%, #5B21B6 100%);
                          border-radius:16px;display:flex;align-items:center;justify-content:center;
                          margin:0 auto 20px auto;font-size:2rem;box-shadow:0 6px 20px rgba(124,58,237,0.3);">🛠️</div>
              <div style="font-size:1.8rem;font-weight:800;color:#221C33;margin-bottom:6px;">Semaflow</div>
              <div style="font-size:0.85rem;color:#8B85A0;font-weight:500;">Technical Operations Platform</div>
            </div>
        """,
        unsafe_allow_html=True,
    )
    
    with st.form("login_form", clear_on_submit=False):
        username = st.text_input(
            "Username",
            placeholder="Enter username",
            label_visibility="visible"
        )
        password = st.text_input(
            "Password",
            placeholder="Enter password",
            type="password",
            label_visibility="visible"
        )
        st.markdown("<div style='margin-bottom:12px;'></div>", unsafe_allow_html=True)
        submitted = st.form_submit_button("Sign In", use_container_width=True, type="primary")
    
    st.markdown(
        "<div style='text-align:center;color:#8B85A0;font-size:0.8rem;margin-top:24px;'>"
        "Platform Operations Team"
        "</div></div></div>",
        unsafe_allow_html=True,
    )

    if submitted:
        if username.strip() and password.strip():
            st.session_state.authenticated = True
            st.session_state.username = username.strip()
            st.rerun()
        else:
            st.error("⚠️ Please enter both username and password")


def render_sidebar():
    """Render the sidebar with navigation."""
    with st.sidebar:
        # Branding
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:12px;padding:4px 4px 24px 4px;border-bottom:1px solid #ECE7F7;">
              <div style="width:42px;height:42px;background:linear-gradient(135deg, {PURPLE} 0%, #5B21B6 100%);
                          border-radius:12px;display:flex;align-items:center;justify-content:center;
                          color:white;font-size:1.3rem;box-shadow:0 3px 10px rgba(124,58,237,0.3);">🛠️</div>
              <div>
                <div style="font-weight:800;color:{PURPLE};line-height:1.2;font-size:1.1rem;">Semaflow</div>
                <div style="font-size:0.7rem;color:#8B85A0;letter-spacing:0.05em;font-weight:600;">PLATFORM</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
        
        # Navigation buttons
        for label, icon, _ in NAV_ITEMS:
            active = st.session_state.nav == label
            if st.button(
                f"{icon}  {label}",
                key=f"nav_{label}",
                use_container_width=True,
                type="primary" if active else "secondary",
            ):
                st.session_state.nav = label
                st.rerun()

        st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
        
        # Settings
        if st.button(
            "⚙️  Settings",
            use_container_width=True,
            type="primary" if st.session_state.nav == "Settings" else "secondary"
        ):
            st.session_state.nav = "Settings"
            st.rerun()

        # User Info & Logout - at bottom
        st.markdown("<div style='flex-grow:1;'></div>", unsafe_allow_html=True)
        st.markdown("<hr style='margin:24px 0 16px 0;'>", unsafe_allow_html=True)
        
        username = st.session_state.username or "Admin"
        
        # User Profile Card
        st.markdown(
            f"""
            <div style="background:#F6F3FC;border-radius:12px;padding:12px;margin-bottom:12px;">
              <div style="display:flex;align-items:center;gap:10px;">
                <div style="width:36px;height:36px;background:linear-gradient(135deg, #12B76A 0%, #0D9456 100%);
                            border-radius:50%;display:flex;align-items:center;justify-content:center;
                            color:white;font-weight:700;font-size:0.9rem;">
                  {username[0].upper()}
                </div>
                <div style="flex:1;">
                  <div style="font-weight:700;color:#221C33;font-size:0.9rem;">{username}</div>
                  <div style="font-size:0.72rem;color:#8B85A0;">Administrator</div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        
        if st.button("🚪 Logout", use_container_width=True, type="secondary"):
            st.session_state.authenticated = False
            st.session_state.username = ""
            st.session_state.nav = "Overview"
            st.rerun()


def main():
    """Main application entry point."""
    _init_state()

    # Show login page if not authenticated
    if not st.session_state.authenticated:
        render_login()
        return

    # Style the native Streamlit collapse button to make it more visible
    st.markdown(
        """
        <style>
        /* Make the native Streamlit sidebar toggle button more prominent */
        button[kind="header"] {
            background-color: #7C3AED !important;
            color: white !important;
            border-radius: 8px !important;
            padding: 0.5rem !important;
            box-shadow: 0 2px 8px rgba(124, 58, 237, 0.3) !important;
        }
        
        button[kind="header"]:hover {
            background-color: #6D28D9 !important;
            box-shadow: 0 4px 12px rgba(124, 58, 237, 0.4) !important;
        }
        
        /* Style the collapse control when sidebar is collapsed */
        [data-testid="collapsedControl"] {
            background-color: #7C3AED !important;
            border-radius: 0 8px 8px 0 !important;
            padding: 1rem 0.5rem !important;
        }
        
        [data-testid="collapsedControl"]:hover {
            background-color: #6D28D9 !important;
        }
        
        [data-testid="collapsedControl"] button {
            color: white !important;
        }
        
        [data-testid="collapsedControl"] svg {
            fill: white !important;
        }
        
        /* Ensure sidebar has smooth transitions */
        section[data-testid="stSidebar"] {
            transition: all 0.3s ease-in-out;
        }
        
        /* Make the main content area responsive to sidebar state */
        .main .block-container {
            transition: padding-left 0.3s ease-in-out;
        }
        
        /* Add helper text near the toggle */
        [data-testid="collapsedControl"]::before {
            content: "Menu";
            position: absolute;
            left: 100%;
            top: 50%;
            transform: translateY(-50%);
            margin-left: 8px;
            background: #7C3AED;
            color: white;
            padding: 4px 12px;
            border-radius: 4px;
            font-size: 0.85rem;
            font-weight: 600;
            white-space: nowrap;
            pointer-events: none;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # Render sidebar with navigation
    render_sidebar()

    # Render selected page
    routes = {label: fn for label, _, fn in NAV_ITEMS}
    routes["Settings"] = render_settings
    
    render_fn = routes.get(st.session_state.nav, render_overview)
    render_fn()


if __name__ == "__main__":
    main()
