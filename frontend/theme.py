"""
theme.py
--------
All visual styling for the Semaflow dashboard lives here: global CSS
injection plus small reusable HTML-snippet helpers (badges, cards,
stat tiles, log lines). Keeping this separate from page logic means
every page renders with the exact same look with zero repeated CSS.
"""

import streamlit as st

# Color Palette
PURPLE = "#7C3AED"
PURPLE_DARK = "#5B21B6"
PURPLE_LIGHT = "#D9CCF5"
BG = "#F6F3FC"
CARD_BG = "#FFFFFF"
TEXT = "#221C33"
MUTED = "#8B85A0"
GREEN = "#12B76A"
GREEN_BG = "#E7F9F0"
RED = "#F04438"
RED_BG = "#FDECEC"
ORANGE = "#F79009"
ORANGE_BG = "#FEF3E4"
BLUE = "#5B8DEF"
BLUE_BG = "#EAF0FE"


def inject_base_css(dark_mode: bool = False) -> None:
    """Inject base CSS with optional dark mode support."""
    
    # Dark mode colors
    if dark_mode:
        BG_COLOR = "#1A1625"
        CARD_BG_COLOR = "#2A2438"
        TEXT_COLOR = "#F5F3F8"  # Brighter for better visibility
        MUTED_COLOR = "#B8B1CC"  # Lighter muted text
        BORDER_COLOR = "#3A3350"
        SIDEBAR_BG = "linear-gradient(180deg, #221C33 0%, #1A1625 100%)"
        STRONG_TEXT = "#FFFFFF"
        LINK_COLOR = "#C5B3FF"  # Brighter purple
        METRIC_VALUE_COLOR = "#FFFFFF"  # Bright white for metrics
        CARD_TITLE_COLOR = "#C2BADB"  # Visible card titles
        INPUT_BG = "#1F1A2E"
        INPUT_TEXT = "#F5F3F8"
        BUTTON_SECONDARY_BG = "#3A3350"
        BUTTON_SECONDARY_TEXT = "#F5F3F8"
        TABLE_HOVER_BG = "#342D47"
    else:
        BG_COLOR = BG
        CARD_BG_COLOR = CARD_BG
        TEXT_COLOR = TEXT
        MUTED_COLOR = MUTED
        BORDER_COLOR = "#EDE8F8"
        SIDEBAR_BG = "linear-gradient(180deg, #FFFFFF 0%, #FDFCFF 100%)"
        STRONG_TEXT = "#221C33"
        LINK_COLOR = PURPLE
        METRIC_VALUE_COLOR = TEXT
        CARD_TITLE_COLOR = MUTED
        INPUT_BG = "#FFFFFF"
        INPUT_TEXT = TEXT
        BUTTON_SECONDARY_BG = "#FFFFFF"
        BUTTON_SECONDARY_TEXT = TEXT
        TABLE_HOVER_BG = BG
    
    st.markdown(
        f"""
        <style>
            /* ---------- CSS Custom Properties ---------- */
            :root {{
                --text-primary: {TEXT_COLOR};
                --text-strong: {STRONG_TEXT};
                --text-muted: {MUTED_COLOR};
                --bg-main: {BG_COLOR};
                --bg-card: {CARD_BG_COLOR};
                --border-color: {BORDER_COLOR};
                --link-color: {LINK_COLOR};
                --metric-value: {METRIC_VALUE_COLOR};
                --card-title: {CARD_TITLE_COLOR};
                --input-bg: {INPUT_BG};
                --input-text: {INPUT_TEXT};
            }}
            
            /* ---------- Sidebar Toggle ---------- */
            header[data-testid="stHeader"] {{
                background-color: transparent !important;
            }}

            #MainMenu {{ visibility: hidden !important; }}
            footer    {{ visibility: hidden !important; }}

            /* ---------- Global ---------- */
            .stApp {{ 
                background-color: {BG_COLOR}; 
                background-image: radial-gradient(circle at 50% 0%, rgba(124, 58, 237, 0.03) 0%, transparent 50%);
            }}

            /* ---------- Sidebar ---------- */
            section[data-testid="stSidebar"] {{
                background: {SIDEBAR_BG};
                border-right: 1px solid {BORDER_COLOR};
                box-shadow: 2px 0 12px rgba(124, 58, 237, 0.03);
            }}

            section[data-testid="stSidebar"] .block-container {{
                padding-top: 1.4rem;
                padding-left: 1rem;
                padding-right: 1rem;
            }}

            .block-container {{ 
                padding-top: 1.8rem; 
                padding-bottom: 3rem; 
                max-width: 1240px; 
            }}

            /* ---------- Sidebar nav buttons ---------- */
            div[data-testid="stSidebar"] button {{
                text-align: left !important;
                justify-content: flex-start !important;
                border-radius: 10px !important;
                font-weight: 600 !important;
                font-size: 0.88rem !important;
                padding: 0.55rem 0.85rem !important;
                transition: all 0.18s ease !important;
                margin-bottom: 2px !important;
            }}

            div[data-testid="stSidebar"] button:hover {{
                background-color: #EDE8F8 !important;
                transform: translateX(3px);
            }}

            div[data-testid="stSidebar"] button[kind="primary"] {{
                background: linear-gradient(135deg, {PURPLE} 0%, {PURPLE_DARK} 100%) !important;
                border: none !important;
                box-shadow: 0 2px 10px rgba(124,58,237,0.28) !important;
                color: white !important;
            }}

            div[data-testid="stSidebar"] button[kind="secondary"] {{
                background: transparent !important;
                border: none !important;
                color: #4A4270 !important;
            }}

            /* ---------- Typography ---------- */
            html, body, [class*="css"] {{
                font-family: -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
                color: {TEXT_COLOR};
                -webkit-font-smoothing: antialiased;
                -moz-osx-font-smoothing: grayscale;
            }}
            
            h1, h2, h3, h4 {{ 
                color: {TEXT_COLOR}; 
                font-weight: 700;
                letter-spacing: -0.02em;
            }}
            
            h1 {{ font-size: 1.75rem; }}
            h2 {{ font-size: 1.35rem; }}
            h3 {{ font-size: 1.1rem; }}

            /* ---------- Cards ---------- */
            .sf-card {{
                background: {CARD_BG_COLOR};
                border: 1px solid {BORDER_COLOR};
                border-radius: 16px;
                padding: 20px 22px;
                box-shadow: 0 2px 8px rgba(80, 40, 160, 0.04), 0 1px 3px rgba(80, 40, 160, 0.02);
                height: 100%;
                transition: all 0.2s ease;
            }}
            
            .sf-card:hover {{
                box-shadow: 0 4px 16px rgba(80, 40, 160, 0.08), 0 2px 6px rgba(80, 40, 160, 0.04);
                transform: translateY(-1px);
            }}
            
            /* Ensure ALL text inside cards is HIGHLY visible */
            .sf-card, 
            .sf-card div,
            .sf-card p,
            .sf-card b, 
            .sf-card strong {{
                color: {TEXT_COLOR} !important;
            }}
            
            /* Ensure spans and inline elements are visible */
            .sf-card span:not([class*="sf-badge"]):not([class*="sf-log"]) {{
                color: {TEXT_COLOR} !important;
            }}
            
            /* Preserve muted text for labels */
            .sf-card .sf-metric-sub {{
                color: {MUTED_COLOR} !important;
            }}
            
            .sf-card .sf-card-title {{
                color: {CARD_TITLE_COLOR} !important;
            }}
            
            .sf-card-accent {{
                border-left: 4px solid {ORANGE};
                background: linear-gradient(90deg, {ORANGE_BG} 0%, {CARD_BG_COLOR} 8%);
            }}
            
            .sf-card-title {{
                font-size: 0.8rem;
                font-weight: 700;
                letter-spacing: 0.04em;
                text-transform: uppercase;
                color: {CARD_TITLE_COLOR};
                margin-bottom: 12px;
                display: flex;
                align-items: center;
                gap: 8px;
            }}
            
            .sf-metric-value {{
                font-size: 2rem;
                font-weight: 800;
                color: {METRIC_VALUE_COLOR} !important;
                line-height: 1.1;
                letter-spacing: -0.03em;
            }}
            
            .sf-metric-sub {{
                font-size: 0.8rem;
                color: {MUTED_COLOR};
                margin-top: 6px;
                line-height: 1.4;
            }}
            
            .sf-info-item {{
                margin-bottom: 12px;
            }}

            /* ---------- Badges ---------- */
            .sf-badge {{
                display: inline-block;
                padding: 4px 12px;
                border-radius: 20px;
                font-size: 0.7rem;
                font-weight: 700;
                letter-spacing: 0.03em;
                text-transform: uppercase;
                transition: all 0.15s ease;
            }}
            
            .sf-badge-green {{ 
                background: {GREEN_BG}; 
                color: {GREEN} !important; 
                border: 1px solid rgba(18, 183, 106, 0.2);
            }}
            
            .sf-badge-red {{ 
                background: {RED_BG}; 
                color: {RED} !important; 
                border: 1px solid rgba(240, 68, 56, 0.2);
            }}
            
            .sf-badge-orange {{ 
                background: {ORANGE_BG}; 
                color: {ORANGE} !important; 
                border: 1px solid rgba(247, 144, 9, 0.2);
            }}
            
            .sf-badge-blue {{ 
                background: {BLUE_BG}; 
                color: {BLUE} !important; 
                border: 1px solid rgba(91, 141, 239, 0.2);
            }}
            
            .sf-badge-muted {{ 
                background: #F1EEF9; 
                color: {MUTED_COLOR} !important; 
                border: 1px solid rgba(139, 133, 160, 0.15);
            }}

            /* ---------- Terminal / log console ---------- */
            .sf-console {{
                background: linear-gradient(135deg, #1B1626 0%, #1F1A2E 100%);
                border-radius: 14px;
                padding: 16px 18px;
                font-family: "SFMono-Regular", Consolas, "Liberation Mono", "Courier New", monospace;
                font-size: 0.8rem;
                line-height: 1.7;
                color: #C9C3E0;
                max-height: 260px;
                overflow-y: auto;
                border: 1px solid #2A2438;
                box-shadow: inset 0 2px 8px rgba(0, 0, 0, 0.3);
            }}
            
            .sf-console::-webkit-scrollbar {{
                width: 8px;
            }}
            
            .sf-console::-webkit-scrollbar-track {{
                background: rgba(0, 0, 0, 0.2);
                border-radius: 4px;
            }}
            
            .sf-console::-webkit-scrollbar-thumb {{
                background: rgba(124, 58, 237, 0.3);
                border-radius: 4px;
            }}
            
            /* Preserve colored log text - DO NOT OVERRIDE */
            .sf-log-ok {{ color: {GREEN} !important; font-weight: 600; }}
            .sf-log-warn {{ color: {ORANGE} !important; font-weight: 600; }}
            .sf-log-err {{ color: {RED} !important; font-weight: 600; }}
            .sf-log-info {{ color: #8DA3F5 !important; font-weight: 600; }}
            .sf-log-ts {{ color: #6E6789 !important; opacity: 0.8; }}

            /* ---------- Top page header ---------- */
            .sf-page-title {{
                font-size: 1.5rem;
                font-weight: 800;
                color: {PURPLE_DARK};
                margin-bottom: 4px;
                letter-spacing: -0.03em;
            }}
            
            .sf-page-sub {{
                color: {MUTED};
                font-size: 0.88rem;
                margin-top: 4px;
                margin-bottom: 1.5rem;
                line-height: 1.5;
            }}

            /* ---------- Buttons ---------- */
            .stButton button {{
                border-radius: 10px !important;
                font-weight: 600 !important;
                transition: all 0.2s ease !important;
                border: 1px solid transparent !important;
            }}
            
            .stButton button[kind="primary"] {{
                background: linear-gradient(135deg, {PURPLE} 0%, {PURPLE_DARK} 100%) !important;
                box-shadow: 0 2px 8px rgba(124, 58, 237, 0.25) !important;
                color: white !important;
            }}
            
            .stButton button[kind="primary"]:hover {{
                box-shadow: 0 4px 16px rgba(124, 58, 237, 0.35) !important;
                transform: translateY(-1px);
            }}
            
            .stButton button[kind="secondary"] {{
                background: {BUTTON_SECONDARY_BG} !important;
                border: 1px solid {BORDER_COLOR} !important;
                color: {BUTTON_SECONDARY_TEXT} !important;
            }}
            
            .stButton button[kind="secondary"]:hover {{
                background: {BG_COLOR} !important;
                border-color: {PURPLE} !important;
                color: {TEXT_COLOR} !important;
            }}

            /* ---------- Progress bars ---------- */
            .stProgress > div > div > div > div {{ 
                background: linear-gradient(90deg, {PURPLE} 0%, {PURPLE_DARK} 100%);
                border-radius: 8px;
            }}
            
            .stProgress > div > div {{
                background-color: #F1EEF9;
                border-radius: 8px;
                height: 8px !important;
            }}

            /* ---------- Dataframes & Tables ---------- */
            div[data-testid="stDataFrame"] {{ 
                border-radius: 12px; 
                overflow: hidden; 
                border: 1px solid {BORDER_COLOR};
            }}
            
            table {{
                border-collapse: separate !important;
                border-spacing: 0 !important;
                width: 100% !important;
                border-radius: 12px !important;
                overflow: hidden !important;
                border: 1px solid {BORDER_COLOR} !important;
                background: {CARD_BG_COLOR} !important;
            }}
            
            thead {{
                background: linear-gradient(180deg, {BG_COLOR} 0%, {CARD_BG_COLOR} 100%) !important;
            }}
            
            thead tr {{
                background: transparent !important;
            }}
            
            thead th {{
                color: {TEXT_COLOR} !important;
                font-weight: 700 !important;
                font-size: 0.75rem !important;
                text-transform: uppercase !important;
                letter-spacing: 0.05em !important;
                padding: 14px 16px !important;
                border-bottom: 2px solid {BORDER_COLOR} !important;
                text-align: left !important;
            }}
            
            tbody tr {{
                border-bottom: 1px solid {BORDER_COLOR} !important;
                transition: all 0.15s ease !important;
            }}
            
            tbody tr:hover {{
                background: {TABLE_HOVER_BG} !important;
                transform: scale(1.002);
            }}
            
            tbody tr:last-child {{
                border-bottom: none !important;
            }}
            
            tbody td {{
                padding: 12px 16px !important;
                color: {TEXT_COLOR} !important;
                font-size: 0.9rem !important;
                vertical-align: middle !important;
            }}
            
            /* Make sure badges in tables are visible */
            tbody td .sf-badge {{
                vertical-align: middle;
            }}
            
            /* Alternating row colors for better readability */
            tbody tr:nth-child(even) {{
                background: {CARD_BG_COLOR} !important;
            }}
            
            tbody tr:nth-child(odd) {{
                background: {CARD_BG_COLOR} !important;
            }}
            
            tbody tr:nth-child(even):hover,
            tbody tr:nth-child(odd):hover {{
                background: {TABLE_HOVER_BG} !important;
            }}

            /* ---------- Inputs ---------- */
            .stTextInput input, .stTextArea textarea, .stSelectbox select {{
                border-radius: 10px !important;
                border: 1px solid {BORDER_COLOR} !important;
                transition: all 0.2s ease !important;
                background-color: {INPUT_BG} !important;
                color: {INPUT_TEXT} !important;
            }}
            
            .stTextInput input::placeholder,
            .stTextArea textarea::placeholder {{
                color: {MUTED_COLOR} !important;
                opacity: 0.7;
            }}
            
            .stTextInput input:focus, .stTextArea textarea:focus, .stSelectbox select:focus {{
                border-color: {PURPLE} !important;
                box-shadow: 0 0 0 3px rgba(124, 58, 237, 0.1) !important;
            }}
            
            /* Input labels */
            .stTextInput label, .stTextArea label, .stSelectbox label {{
                color: {TEXT_COLOR} !important;
                font-weight: 600 !important;
            }}

            /* ---------- Dividers ---------- */
            hr {{ 
                border-color: #ECE7F7; 
                margin: 2rem 0;
                opacity: 0.6;
            }}
            
            /* ---------- Metrics ---------- */
            div[data-testid="stMetricValue"] {{
                font-size: 1.5rem !important;
                font-weight: 700 !important;
                color: {METRIC_VALUE_COLOR} !important;
            }}
            
            div[data-testid="stMetricLabel"] {{
                color: {TEXT_COLOR} !important;
            }}
            
            div[data-testid="stMetricDelta"] {{
                font-size: 0.8rem !important;
            }}
            
            /* ---------- Charts & Plotly ---------- */
            .js-plotly-plot .plotly .main-svg {{
                overflow: visible !important;
            }}
            
            /* Make all chart text VISIBLE and DARK in light mode, LIGHT in dark mode */
            .js-plotly-plot .plotly text {{
                fill: {TEXT_COLOR} !important;
                font-size: 0.85rem !important;
                font-weight: 500 !important;
            }}
            
            .js-plotly-plot .plotly .xtick text,
            .js-plotly-plot .plotly .ytick text {{
                fill: {MUTED_COLOR} !important;
                font-size: 0.8rem !important;
            }}
            
            .js-plotly-plot .plotly .legendtext {{
                fill: {TEXT_COLOR} !important;
            }}
            
            /* Ensure plotly axis labels are visible */
            .js-plotly-plot .plotly .g-xtitle text,
            .js-plotly-plot .plotly .g-ytitle text {{
                fill: {TEXT_COLOR} !important;
            }}
            
            /* Make plotly grid lines visible but subtle */
            .js-plotly-plot .plotly .gridlayer line {{
                stroke: {BORDER_COLOR} !important;
            }}
            
            /* Better spacing between elements */
            .element-container {{
                margin-bottom: 0.5rem;
            }}
            
            .row-widget {{
                margin-bottom: 1rem;
            }}
            
            /* Fix any white text issues */
            .stMarkdown {{
                color: {TEXT_COLOR} !important;
            }}
            
            .stMarkdown p {{
                color: {TEXT_COLOR} !important;
            }}
            
            /* Captions should be muted but visible */
            .stCaption {{
                color: {MUTED_COLOR} !important;
            }}

            /* ---------- Tooltips ---------- */
            .stTooltipIcon {{
                color: {MUTED} !important;
            }}
            
            /* ---------- Radio & Checkbox ---------- */
            .stRadio label, .stCheckbox label {{
                font-weight: 500 !important;
            }}
            
            /* ---------- Tabs ---------- */
            .stTabs [data-baseweb="tab-list"] {{
                gap: 8px;
            }}
            
            .stTabs [data-baseweb="tab"] {{
                border-radius: 10px 10px 0 0 !important;
                padding: 0.5rem 1rem !important;
                font-weight: 600 !important;
            }}
            
            .stTabs [aria-selected="true"] {{
                background-color: {PURPLE} !important;
                color: white !important;
            }}
        </style>
        """,
        unsafe_allow_html=True,
    )



# Legacy helper functions (kept for backward compatibility)
# New code should use the components module instead

def badge(text: str, kind: str = "green") -> str:
    """Legacy badge function. Use components.badge instead."""
    return f'<span class="sf-badge sf-badge-{kind}">{text}</span>'


def card_open(accent: bool = False) -> str:
    """Legacy card open function. Use components.cards instead."""
    cls = "sf-card sf-card-accent" if accent else "sf-card"
    return f'<div class="{cls}">'


CARD_CLOSE = "</div>"


def page_header(title: str, subtitle: str = "") -> None:
    """Legacy page header function. Use components.page_header instead."""
    st.markdown(f'<div class="sf-page-title">{title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="sf-page-sub">{subtitle}</div>', unsafe_allow_html=True)


def log_line(ts: str, level: str, msg: str) -> str:
    """Legacy log line function. Use components.console_logs instead."""
    cls_map = {"OK": "sf-log-ok", "WARN": "sf-log-warn", "ERR": "sf-log-err", "INFO": "sf-log-info"}
    cls = cls_map.get(level, "sf-log-info")
    return f'<span class="sf-log-ts">[{ts}]</span> <span class="{cls}">{level}</span> {msg}<br>'
