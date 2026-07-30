"""
page_modules/landing.py
-----------------------
Introductory landing page for the Semaflow project.
"""

import streamlit as st
import base64
from pathlib import Path
from theme import PURPLE

def get_base64_image(image_path):
    try:
        with open(image_path, "rb") as img_file:
            encoded = base64.b64encode(img_file.read()).decode()
            ext = Path(image_path).suffix.lower().strip('.')
            if ext == 'webp':
                mime = 'image/webp'
            elif ext == 'png':
                mime = 'image/png'
            elif ext == 'jpg' or ext == 'jpeg':
                mime = 'image/jpeg'
            else:
                mime = 'image/png'
            return f"data:{mime};base64,{encoded}"
    except Exception:
        return ""

def render_landing():
    """Render the premium introductory landing page for Semaflow."""
    
    # Paths to images
    img_dir = Path(__file__).resolve().parents[2] / "Images"
    kube_img = get_base64_image(img_dir / "Kubernetes_logo_without_workmark.svg.webp")
    gitlab_img = get_base64_image(img_dir / "GitLab_logo.svg.webp")
    argo_img = get_base64_image(img_dir / "argo.png")
    grafana_img = get_base64_image(img_dir / "Grafana_logo.svg.webp")
    sonarqube_img = get_base64_image(img_dir / "Sonarqube-Logo-Vector.svg-.png")
    dataa_img = get_base64_image(img_dir / "dataa.png")
    longhorn_img = get_base64_image(img_dir / "longhorn-horizontal-color.png")
    platform_img = get_base64_image(img_dir / "platform.png")
    
    st.markdown(
        f"""
<style>
#MainMenu, footer, header {{ visibility: hidden; }}

.stApp {{
    background-color: #0F0C29 !important;
    background-image: 
        radial-gradient(circle at 20% 40%, rgba(124, 58, 237, 0.25) 0%, transparent 40%),
        radial-gradient(circle at 80% 60%, rgba(91, 33, 182, 0.25) 0%, transparent 40%),
        linear-gradient(to right, #0F0C29, #1c1543, #18182b) !important;
    color: #FFFFFF !important;
    overflow: hidden;
}}

.stMarkdown p, .stMarkdown span, .stMarkdown div {{
    color: #FFFFFF !important;
}}

.main .block-container {{
    padding-top: 3rem !important;
    max-width: 1200px !important;
    text-align: center;
}}

.landing-container {{
    animation: fadeIn 1s ease-out forwards;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 70vh;
}}

@keyframes fadeIn {{
    from {{ opacity: 0; transform: translateY(20px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}

.badge {{
    background: rgba(124, 58, 237, 0.2);
    border: 1px solid rgba(124, 58, 237, 0.5);
    backdrop-filter: blur(10px);
    padding: 10px 24px;
    border-radius: 30px;
    font-size: 1rem;
    font-weight: 700;
    color: #FFFFFF;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    margin-bottom: 2rem;
    box-shadow: 0 4px 15px rgba(124, 58, 237, 0.3);
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 12px;
}}

.hero-title {{
    font-size: 6rem;
    font-weight: 900;
    background: linear-gradient(135deg, #FFFFFF 0%, #D8B4FE 50%, #9F7AEA 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 0.5rem;
    letter-spacing: -2px;
    line-height: 1.1;
    filter: drop-shadow(0 4px 10px rgba(0,0,0,0.5));
}}

.hero-slogan {{
    font-size: 2rem;
    font-weight: 600;
    color: #FFFFFF;
    margin-bottom: 1.5rem;
    letter-spacing: 0.5px;
}}

.hero-subtitle {{
    font-size: 1.5rem;
    color: #FFFFFF !important;
    max-width: 800px;
    margin: 0 auto 4rem auto;
    line-height: 1.8;
    font-weight: 600;
    text-shadow: 0 2px 4px rgba(0,0,0,0.5);
}}

.features-grid {{
    display: flex;
    gap: 2rem;
    margin-bottom: 4rem;
    justify-content: center;
    flex-wrap: wrap;
}}

.feature-card {{
    background: rgba(30, 25, 70, 0.6);
    border: 1px solid rgba(255, 255, 255, 0.15);
    backdrop-filter: blur(12px);
    border-radius: 20px;
    padding: 2rem 1.5rem;
    width: 240px;
    transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
    display: flex;
    flex-direction: column;
    align-items: center;
}}

.feature-card:hover {{
    transform: translateY(-10px) scale(1.02);
    background: rgba(45, 38, 100, 0.8);
    border-color: rgba(167, 139, 250, 0.6);
    box-shadow: 0 20px 40px rgba(124, 58, 237, 0.3);
}}

.feature-icon {{
    width: 80px;
    height: 80px;
    margin-bottom: 1.5rem;
    object-fit: contain;
    filter: drop-shadow(0 4px 6px rgba(0,0,0,0.4));
}}

.feature-title {{
    font-weight: 800;
    font-size: 1.3rem;
    color: #FFFFFF;
    margin-bottom: 0.5rem;
    text-transform: uppercase;
    letter-spacing: 1px;
}}

.feature-desc {{
    font-size: 0.95rem;
    color: #FFFFFF;
    line-height: 1.4;
    font-weight: 400;
}}

.btn-container {{
    margin-top: 2rem;
}}

.stButton button[kind="primary"] {{
    background: linear-gradient(135deg, {PURPLE} 0%, #5B21B6 100%) !important;
    color: white !important;
    border: none !important;
    padding: 1.2rem 4rem !important;
    font-size: 1.4rem !important;
    font-weight: 800 !important;
    border-radius: 40px !important;
    box-shadow: 0 10px 30px rgba(124, 58, 237, 0.5) !important;
    transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1) !important;
    text-transform: uppercase !important;
    letter-spacing: 2px !important;
}}

.stButton button[kind="primary"]:hover {{
    transform: translateY(-3px) scale(1.05) !important;
    box-shadow: 0 15px 40px rgba(124, 58, 237, 0.7) !important;
}}

</style>

<div class="landing-container">
<div class="badge">
<img src="{dataa_img}" alt="Data Engineering Logo" style="height: 32px; object-fit: contain;">
<span>Data Engineering & Semantics Unit</span>
</div>
<div style="display:flex;align-items:center;justify-content:center;gap:1.5rem;margin-bottom:0.5rem;">
<img src="{platform_img}" alt="Semaflow Logo" style="width:90px;height:90px;object-fit:contain;filter:drop-shadow(0 4px 16px rgba(124,58,237,0.5));">
<h1 class="hero-title" style="margin-bottom:0;">Semaflow</h1>
</div>
<div class="hero-slogan">Seamlessly Orchestrate Your Engineering Operations</div>

<div style="max-width:750px;margin:0 auto 4rem auto;text-align:center;">
<span style="font-size:1.1rem;color:#ffffff;line-height:1.7;font-weight:400;display:block;">A platform built for the <strong>Data Engineering & Semantics Unit</strong> to deploy and manage a full DevOps stack — Kubernetes, GitLab CI/CD, ArgoCD, SonarQube, and Grafana — on your infrastructure.</span>
</div>

<div class="features-grid">
<div class="feature-card">
<img class="feature-icon" src="{kube_img}" alt="Kubernetes">
<div class="feature-title">Kubernetes</div>
<div class="feature-desc">Native integration for scalable deployments</div>
</div>
<div class="feature-card">
<img class="feature-icon" src="{gitlab_img}" alt="GitLab">
<div class="feature-title">GitLab CI/CD</div>
<div class="feature-desc">Automated testing and build pipelines</div>
</div>
<div class="feature-card">
<img class="feature-icon" src="{argo_img}" alt="ArgoCD">
<div class="feature-title">ArgoCD</div>
<div class="feature-desc">GitOps-driven continuous delivery</div>
</div>
<div class="feature-card">
<img class="feature-icon" src="{longhorn_img}" alt="Longhorn">
<div class="feature-title">Longhorn</div>
<div class="feature-desc">Distributed block storage for Kubernetes</div>
</div>
<div class="feature-card">
<img class="feature-icon" src="{sonarqube_img}" alt="SonarQube">
<div class="feature-title">SonarQube</div>
<div class="feature-desc">Continuous code quality and security checks</div>
</div>
<div class="feature-card">
<img class="feature-icon" src="{grafana_img}" alt="Grafana">
<div class="feature-title">Monitoring</div>
<div class="feature-desc">Deep observability with Grafana & Prometheus</div>
</div>
</div>
</div>
""",
        unsafe_allow_html=True
    )
    
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        if st.button("Enter Platform", type="primary", use_container_width=True):
            st.session_state.seen_landing = True
            st.rerun()
