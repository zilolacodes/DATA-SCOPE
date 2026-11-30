"""
DATA-SCOPE: local checks for training data.
Checks a dataset for problems that hurt model training, and compares two
versions of a dataset row by row. Files are read, never modified.
"""

import streamlit as st

from styles.theme import ICONS, inject_theme_css, theme_button_html
from ui.state import init_state
from ui.components import render_privacy_popover
from ui.explorer import render_single_explorer
from ui.compare import render_compare_workspace

# ==============================================================================
# PAGE CONFIGURATION & SESSION STATE
# ==============================================================================
st.set_page_config(
    page_title="DATA-SCOPE · Training data checks",
    layout="wide",
    initial_sidebar_state="collapsed",
)

init_state()

# Streamlit 1.66 native theme detection
is_dark = getattr(st.context.theme, "type", "light") == "dark"
inject_theme_css(is_dark)

# ==============================================================================
# GLOBAL APPLICATION HEADER & NAVIGATION SHELL
# ==============================================================================
hdr_col_brand, hdr_col_nav, hdr_col_privacy = st.columns(
    [3.5, 4.6, 1.9], vertical_alignment="center"
)

with hdr_col_brand:
    st.markdown(f"""
    <div class="datascope-navbar-brand">
        <div class="datascope-brand-logo">
            {ICONS["brand_database"]}
        </div>
        <div class="datascope-brand-text">
            <div class="datascope-brand-name">DATA-SCOPE</div>
            <div class="datascope-brand-tagline">
                <span class="datascope-pulse-pip"></span>
                Training data checks · Runs locally
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

with hdr_col_nav:
    mode_selection = st.segmented_control(
        "Mode",
        options=["Check a dataset", "Compare versions"],
        default="Check a dataset",
        label_visibility="collapsed",
        key="nav_mode",
        help="Check one file, or compare a previous and a new version of a file."
    )
    if not mode_selection:
        mode_selection = "Check a dataset"

with hdr_col_privacy:
    theme_col, privacy_col = st.columns([0.42, 1], gap="small", vertical_alignment="center")
    with theme_col:
        st.html(theme_button_html())
    with privacy_col:
        render_privacy_popover()

# ==============================================================================
# HERO: what the product does, in one line
# ==============================================================================
st.markdown(f"""
<div class="datascope-hero-stage">
    <div class="datascope-hero-grid">
        <div class="datascope-hero-content">
            <div class="datascope-hero-badge">
                <span class="datascope-pulse-pip"></span>
                Runs on this computer · Nothing is uploaded
            </div>
            <h1 class="datascope-hero-title">
                Know your data is ready <span class="datascope-gradient-text">before you train.</span>
            </h1>
            <p class="datascope-hero-subtitle">
                Find missing labels, leakage, placeholder values and broken categories in seconds, or compare two versions of a file row by row. Your file is read, never changed.
            </p>
        </div>
        <div class="datascope-hero-telemetry">
            <div class="datascope-telemetry-card">
                <div class="datascope-telemetry-header">
                    <span class="datascope-telemetry-title">
                        <span class="datascope-telemetry-icon-bolt">{ICONS['bolt']}</span>
                        At a glance
                    </span>
                    <span class="datascope-telemetry-status">Local</span>
                </div>
                <div class="datascope-telemetry-row">
                    <span class="datascope-telemetry-label">
                        <span class="datascope-telemetry-icon">{ICONS['layers']}</span>
                        Processing
                    </span>
                    <span class="datascope-telemetry-val">On this computer</span>
                </div>
                <div class="datascope-telemetry-row">
                    <span class="datascope-telemetry-label">
                        <span class="datascope-telemetry-icon">{ICONS['lock']}</span>
                        Your file
                    </span>
                    <span class="datascope-telemetry-val datascope-telemetry-highlight">Read only, never changed</span>
                </div>
                <div class="datascope-telemetry-row">
                    <span class="datascope-telemetry-label">
                        <span class="datascope-telemetry-icon">{ICONS['taxonomy']}</span>
                        Checks
                    </span>
                    <span class="datascope-telemetry-val">Labels, leakage, missing values</span>
                </div>
                <div class="datascope-telemetry-row">
                    <span class="datascope-telemetry-label">
                        <span class="datascope-telemetry-icon">{ICONS['file_text']}</span>
                        File size
                    </span>
                    <span class="datascope-telemetry-val">CSV, Parquet, Excel · 200 MB</span>
                </div>
            </div>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

# ==============================================================================
# APPLICATION ROUTING
# ==============================================================================
if mode_selection == "Compare versions":
    render_compare_workspace()
else:
    render_single_explorer()
