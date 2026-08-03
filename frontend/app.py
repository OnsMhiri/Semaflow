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
import requests as _requests
import base64
from pathlib import Path

from theme import inject_base_css, PURPLE

def _get_platform_logo_b64():
    img_path = Path(__file__).resolve().parent.parent / "Images" / "platform.png"
    try:
        with open(img_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except Exception:
        return ""
from utils.api_client import auth_login, auth_signup, get_gate_status
from utils.session import init_session, save_session, clear_session, check_session_timeout
from page_modules import (
    render_landing,
    render_overview,
    render_bootstrap,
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
_logo_b64 = _get_platform_logo_b64()
st.set_page_config(
    page_title="Semaflow · Technical Operations",
    page_icon=f"data:image/png;base64,{_logo_b64}" if _logo_b64 else "🛠️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Navigation Items
NAV_ITEMS = [
    ("Overview",    "🏠",  render_overview),
    ("Bootstrap",   "🚀",  render_bootstrap),
    ("Kubernetes",  "☸️",  render_cluster),
    ("Longhorn",    "💾",  render_longhorn),
    ("GitLab",      "🦊",  render_gitlab),
    ("SonarQube",   "🧪",  render_sonarqube),
    ("ArgoCD",      "🐙",  render_argocd),
    ("Monitoring",  "📈",  render_monitoring),
    ("Projects",    "📁",  render_projects),
]

LABEL_TO_GATE = {
    "Kubernetes": "kubernetes_cluster",
    "Longhorn": "longhorn",
    "ArgoCD": "argocd",
    "SonarQube": "sonarqube",
    "Monitoring": "monitoring"
}

def _init_state():
    """Initialize session state variables."""
    # Initialize session from query params (persists across refresh)
    init_session()
    
    # Other state variables
    st.session_state.setdefault("nav", "Overview")
    st.session_state.setdefault("dark_mode", False)
    # If user is authenticated (has valid session), skip landing page
    if st.session_state.get("authenticated", False):
        st.session_state.setdefault("seen_landing", True)
    else:
        st.session_state.setdefault("seen_landing", False)


# Initialize state
_init_state()

# Inject custom CSS with dark mode support
inject_base_css(dark_mode=st.session_state.get("dark_mode", False))


def render_login():
    """Render the login page — polished two-column Sign In / Sign Up layout."""

    st.markdown(
        f"""
        <style>
        #MainMenu, footer, header {{ visibility: hidden; }}

        /* ── Page background with subtle grid pattern ── */
        .stApp {{
            background-color: #F0EBFF !important;
            background-image:
                radial-gradient(circle at 20% 20%, rgba(124,58,237,0.08) 0%, transparent 50%),
                radial-gradient(circle at 80% 80%, rgba(91,141,239,0.07) 0%, transparent 50%),
                linear-gradient(135deg, #F0EBFF 0%, #EAF0FE 100%) !important;
        }}

        .main .block-container {{
            padding-top: 2.5rem !important;
            max-width: 960px !important;
        }}

        /* ── Top banner ── */
        .lp-banner {{
            background: linear-gradient(135deg, {PURPLE} 0%, #5B21B6 100%);
            border-radius: 20px;
            padding: 2rem 2.5rem;
            margin-bottom: 2rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            box-shadow: 0 8px 32px rgba(124,58,237,0.25);
            position: relative;
            overflow: hidden;
        }}

        .lp-banner::before {{
            content: "";
            position: absolute;
            top: -40px; right: -40px;
            width: 180px; height: 180px;
            border-radius: 50%;
            background: rgba(255,255,255,0.06);
        }}

        .lp-banner::after {{
            content: "";
            position: absolute;
            bottom: -30px; left: 30%;
            width: 140px; height: 140px;
            border-radius: 50%;
            background: rgba(255,255,255,0.04);
        }}

        .lp-banner-left {{
            display: flex;
            align-items: center;
            gap: 1.2rem;
            z-index: 1;
        }}

        .lp-banner-icon {{
            width: 56px; height: 56px;
            background: rgba(255,255,255,0.18);
            border-radius: 14px;
            display: flex; align-items: center; justify-content: center;
            font-size: 1.8rem;
            border: 1px solid rgba(255,255,255,0.25);
            backdrop-filter: blur(4px);
        }}

        .lp-banner-name {{
            font-size: 1.6rem;
            font-weight: 800;
            color: #FFFFFF;
            letter-spacing: -0.03em;
            line-height: 1.15;
        }}

        .lp-banner-tagline {{
            font-size: 0.82rem;
            color: rgba(255,255,255,0.7);
            font-weight: 500;
            margin-top: 2px;
            letter-spacing: 0.01em;
        }}

        .lp-banner-pills {{
            display: flex;
            gap: 0.6rem;
            z-index: 1;
            flex-wrap: wrap;
            justify-content: flex-end;
        }}

        .lp-pill {{
            background: rgba(255,255,255,0.14);
            border: 1px solid rgba(255,255,255,0.22);
            border-radius: 20px;
            padding: 5px 14px;
            font-size: 0.75rem;
            font-weight: 600;
            color: rgba(255,255,255,0.9);
            white-space: nowrap;
        }}

        /* ── Cards ── */
        .lp-card {{
            background: #FFFFFF;
            border: 1px solid #E0D8F5;
            border-radius: 18px;
            padding: 2rem 2.2rem 2.2rem;
            box-shadow:
                0 2px 4px rgba(80,30,160,0.04),
                0 8px 28px rgba(80,30,160,0.09);
        }}

        .lp-card-badge {{
            display: inline-flex;
            align-items: center;
            gap: 6px;
            background: #F0EBFF;
            border: 1px solid #D4C5F5;
            border-radius: 20px;
            padding: 4px 12px;
            font-size: 0.72rem;
            font-weight: 700;
            color: {PURPLE};
            letter-spacing: 0.04em;
            text-transform: uppercase;
            margin-bottom: 0.9rem;
        }}

        .lp-card-title {{
            font-size: 1.25rem;
            font-weight: 800;
            color: #1A1433;
            letter-spacing: -0.02em;
            margin-bottom: 4px;
        }}

        .lp-card-sub {{
            font-size: 0.83rem;
            color: #8B85A0;
            margin-bottom: 1.5rem;
            line-height: 1.5;
        }}

        .lp-divider-line {{
            height: 1px;
            background: linear-gradient(90deg, transparent, #E0D8F5, transparent);
            margin: 1.2rem 0;
        }}

        /* ── Inputs ── */
        .stTextInput label {{
            font-weight: 600 !important;
            font-size: 0.83rem !important;
            color: #3D3560 !important;
            letter-spacing: 0.01em !important;
        }}

        .stTextInput input {{
            border-radius: 10px !important;
            border: 1.5px solid #DDD6F3 !important;
            font-size: 0.91rem !important;
            background: #FAFAFF !important;
            color: #1A1433 !important;
            padding: 0.55rem 0.85rem !important;
            transition: all 0.2s ease !important;
        }}

        .stTextInput input:focus {{
            border-color: {PURPLE} !important;
            background: #FFFFFF !important;
            box-shadow: 0 0 0 3px rgba(124,58,237,0.1) !important;
        }}

        .stTextInput input::placeholder {{
            color: #B8B2CE !important;
        }}

        /* ── Buttons ── */
        .stForm .stButton button[kind="primary"] {{
            border-radius: 10px !important;
            font-weight: 700 !important;
            font-size: 0.93rem !important;
            padding: 0.6rem 1rem !important;
            letter-spacing: 0.01em !important;
            box-shadow: 0 4px 14px rgba(124,58,237,0.3) !important;
            transition: all 0.2s ease !important;
        }}

        .stForm .stButton button[kind="primary"]:hover {{
            box-shadow: 0 6px 20px rgba(124,58,237,0.4) !important;
            transform: translateY(-1px) !important;
        }}

        /* ── Column separator ── */
        .lp-col-sep {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 8px;
            padding-top: 3rem;
        }}

        .lp-col-sep-line {{
            flex: 1;
            width: 1px;
            background: linear-gradient(180deg, transparent, #D4C5F5 30%, #D4C5F5 70%, transparent);
            min-height: 80px;
        }}

        .lp-col-sep-or {{
            font-size: 0.72rem;
            font-weight: 700;
            color: #B8B2CE;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            background: #F0EBFF;
            border: 1px solid #DDD6F3;
            border-radius: 50%;
            width: 28px; height: 28px;
            display: flex; align-items: center; justify-content: center;
        }}

        /* ── Footer ── */
        .lp-footer {{
            text-align: center;
            margin-top: 1.6rem;
            font-size: 0.78rem;
            color: #A097BC;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    col_back, _ = st.columns([1, 6])
    with col_back:
        if st.button("← Back", use_container_width=True):
            st.session_state.seen_landing = False
            st.rerun()

    # ── Top branded banner ────────────────────────────────────────────────────
    _login_logo = f'<img src="data:image/png;base64,{_logo_b64}" style="width:48px;height:48px;object-fit:contain;" alt="Semaflow">' if _logo_b64 else '🛠️'
    st.markdown(
        f"""
        <div class="lp-banner">
            <div class="lp-banner-left">
                <div class="lp-banner-icon" style="background:transparent;border:none;">{_login_logo}</div>
                <div>
                    <div class="lp-banner-name">Semaflow</div>
                    <div class="lp-banner-tagline">DevOps Operations Platform</div>
                </div>
            </div>
            <div class="lp-banner-pills">
                <div class="lp-pill">☸️ Kubernetes</div>
                <div class="lp-pill">🦊 GitLab CI/CD</div>
                <div class="lp-pill">🐙 ArgoCD GitOps</div>
                <div class="lp-pill">📈 Monitoring</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── Two columns: Sign In | separator | Sign Up ────────────────────────────
    col_left, col_mid, col_right = st.columns([10, 1, 10], gap="small")

    # ── Sign In ───────────────────────────────────────────────────────────────
    with col_left:
        st.markdown(
            """
            <div class="lp-card">
                <div class="lp-card-badge">🔑 &nbsp;Existing User</div>
                <div class="lp-card-title">Sign In</div>
                <div class="lp-card-sub">Welcome back. Enter your credentials to access the platform.</div>
                <div class="lp-divider-line"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Username", placeholder="your-username", key="login_username")
            password = st.text_input("Password", placeholder="••••••••", type="password", key="login_password")
            st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
            submitted = st.form_submit_button("Sign In →", use_container_width=True, type="primary")

        if submitted:
            if username.strip() and password.strip():
                try:
                    data = auth_login(username.strip(), password.strip())
                    # Save session with persistence
                    save_session(data["username"], data.get("full_name", data["username"]))
                    st.rerun()
                except _requests.HTTPError as exc:
                    if exc.response.status_code == 401:
                        st.error("Invalid username or password.")
                    else:
                        st.error(f"Backend error: {exc.response.status_code}")
                except _requests.ConnectionError:
                    st.error("Cannot reach the backend. Is it running on port 8000?")
            else:
                st.error("Please enter your username and password.")

    # ── Column separator ──────────────────────────────────────────────────────
    with col_mid:
        st.markdown(
            """
            <div class="lp-col-sep">
                <div class="lp-col-sep-line"></div>
                <div class="lp-col-sep-or">or</div>
                <div class="lp-col-sep-line"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # ── Sign Up ───────────────────────────────────────────────────────────────
    with col_right:
        st.markdown(
            """
            <div class="lp-card">
                <div class="lp-card-badge">✨ &nbsp;New User</div>
                <div class="lp-card-title">Sign Up</div>
                <div class="lp-card-sub">Create your account and join the platform team.</div>
                <div class="lp-divider-line"></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        with st.form("signup_form", clear_on_submit=True):
            col_a, col_b = st.columns(2)
            with col_a:
                full_name = st.text_input("Full Name", placeholder="Jane Smith", key="signup_fullname")
            with col_b:
                email = st.text_input("Email", placeholder="jane@company.com", key="signup_email")
            su_username = st.text_input("Username", placeholder="jane-smith", key="signup_username")
            su_password = st.text_input("Password", placeholder="••••••••", type="password", key="signup_password")
            st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)
            su_submitted = st.form_submit_button("Create Account →", use_container_width=True, type="primary")

        if su_submitted:
            if not all([full_name.strip(), email.strip(), su_username.strip(), su_password.strip()]):
                st.error("Please fill in all fields.")
            else:
                try:
                    auth_signup(
                        full_name=full_name.strip(),
                        email=email.strip(),
                        username=su_username.strip(),
                        password=su_password.strip(),
                    )
                    st.success("Account created! Sign in on the left.")
                except _requests.HTTPError as exc:
                    detail = exc.response.json().get("detail", "Signup failed.")
                    st.error(detail)
                except _requests.ConnectionError:
                    st.error("Cannot reach the backend. Is it running on port 8000?")

    # ── Footer ────────────────────────────────────────────────────────────────
    st.markdown(
        '<div class="lp-footer">© 2026 Semaflow · Platform Operations Team</div>',
        unsafe_allow_html=True,
    )


def render_sidebar():
    """Render the vertical sidebar with navigation."""
    with st.sidebar:
        # ── Branding ──────────────────────────────────────────────────────
        _logo_html = f'<img src="data:image/png;base64,{_logo_b64}" style="width:44px;height:44px;object-fit:contain;" alt="Semaflow">' if _logo_b64 else '🛠️'
        st.markdown(
            f"""
            <div style="display:flex;align-items:center;gap:12px;padding:8px 4px 20px 4px;
                        border-bottom:1px solid #ECE7F7;margin-bottom:16px;">
              <div style="flex-shrink:0;">{_logo_html}</div>
              <div>
                <div style="font-weight:800;color:{PURPLE};line-height:1.2;font-size:1.05rem;letter-spacing:-0.01em;">Semaflow</div>
                <div style="font-size:0.68rem;color:#8B85A0;letter-spacing:0.04em;font-weight:600;text-transform:uppercase;">Ops Platform</div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # ── Nav section label ──────────────────────────────────────────────
        st.markdown(
            "<div style='font-size:0.68rem;font-weight:700;color:#B8B2CC;letter-spacing:0.08em;"
            "text-transform:uppercase;padding:0 2px;margin-bottom:8px;'>Navigation</div>",
            unsafe_allow_html=True,
        )

        # ── Nav buttons ────────────────────────────────────────────────────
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

        # ── Divider ────────────────────────────────────────────────────────
        st.markdown("<hr style='margin:16px 0 14px;border-color:#ECE7F7;opacity:0.6;'>", unsafe_allow_html=True)

        # ── User card ──────────────────────────────────────────────────────
        username = st.session_state.username or "Admin"
        st.markdown(
            f"""
            <div style="background:linear-gradient(135deg,#F6F3FC,#EDE8F8);border:1px solid #E0D8F5;
                        border-radius:12px;padding:10px 12px;margin-bottom:10px;">
              <div style="display:flex;align-items:center;gap:10px;">
                <div style="width:34px;height:34px;background:linear-gradient(135deg,#12B76A,#0D9456);
                            border-radius:50%;display:flex;align-items:center;justify-content:center;
                            color:white;font-weight:700;font-size:0.85rem;flex-shrink:0;">
                  {username[0].upper()}
                </div>
                <div>
                  <div style="font-weight:700;color:#221C33;font-size:0.88rem;line-height:1.2;">{username}</div>
                  <div style="font-size:0.7rem;color:#8B85A0;font-weight:500;">Administrator</div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2 = st.columns(2)
        with col1:
            if st.button("⚙️ Settings", key="btn_settings", use_container_width=True, type="secondary"):
                st.session_state.nav = "Settings"
                st.rerun()
        with col2:
            if st.button("🚪 Logout", key="btn_logout", use_container_width=True, type="secondary"):
                clear_session()
                st.rerun()


def main():
    """Main application entry point."""
    # Show landing page first if not seen
    if not st.session_state.get("seen_landing", False):
        render_landing()
        return

    # Check session timeout
    if not check_session_timeout():
        render_login()
        return
    
    if not st.session_state.authenticated:
        render_login()
        return

    render_sidebar()

    # Render selected page
    routes = {label: fn for label, _, fn in NAV_ITEMS}
    routes["Settings"] = render_settings

    render_fn = routes.get(st.session_state.nav, render_overview)
    render_fn()


if __name__ == "__main__":
    main()
