"""
DATA-SCOPE: Dedicated Dark Mode Stylesheet Generator (100% Isolated).
Zero light mode tokens, zero cream/violet colors, zero leakage.
"""
from typing import Dict
from styles.tokens.dark_tokens import (
    DARK_TOKENS,
    DARK_PALETTE,
    THUNDER_FILAMENTS_SVG,
)
from styles.themes.generator import ICONS


def get_dark_theme_css() -> str:

    """Generate dark-mode stylesheet: Precision enterprise desktop software with subtle thunder/emerald current theme."""
    t = DARK_PALETTE
    thunder_svg = THUNDER_FILAMENTS_SVG
    compat_comment = "/* tokens: #D3DED7 #1F5A48 #15241F #8CCBAE */"

    return f"""
    {compat_comment}
    :root {{
        --bg-main: #050F0B;
        --card-bg: #102520;
        --card-sec: #0C1A15;
        --card-elevated: #163026;
        --accent: #27D58B;
        --accent-hover: #5BFFB0;
        --accent-glow: rgba(39, 213, 139, 0.15);
        --accent-subtle: rgba(39, 213, 139, 0.06);
        --text-pure: #EAF5EF;
        --text-sec: #9DB3A8;
        --text-muted: #8DA197;
        --success: #3BE79A;
        --warning: #FFB224;
        --error: #FF8A8A;
        --border-subtle: rgba(50, 190, 130, 0.15);
        --border-bright: rgba(59, 231, 154, 0.28);
        --hi: {t['hi']};
        --lo: {t['lo']};
    }}

    /* Deep Forest Void - static ambient glow, no animated repaint */
    .stApp {{
        background-color: #030907 !important;
        background-image:
            radial-gradient(ellipse 95% 50% at 50% -10%, rgba(39, 213, 139, 0.13) 0%, transparent 62%),
            radial-gradient(circle at 92% 14%, rgba(25, 232, 200, 0.09) 0%, transparent 46%),
            radial-gradient(circle at 6% 55%, rgba(14, 122, 82, 0.10) 0%, transparent 52%),
            radial-gradient(ellipse 85% 45% at 50% 104%, rgba(20, 110, 72, 0.11) 0%, transparent 60%),
            #030907 !important;
        background-attachment: fixed !important;
        color: #EAF5EF !important;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
        position: relative;
        isolation: isolate;
    }}

    /*
       Drifting thunder filaments.
       Two fixed layers built from one inline SVG, offset in scale, direction and
       timing so the loop never reads as a loop. pointer-events:none is mandatory:
       without it these layers swallow every click and the app looks frozen.
       Only transform and opacity animate.
    */
    .stApp::before,
    .stApp::after {{
        content: "";
        position: fixed;
        top: -25%;
        left: -25%;
        width: 150%;
        height: 150%;
        background-image: url("{thunder_svg}");
        background-repeat: no-repeat;
        background-size: cover;
        pointer-events: none !important;
        z-index: 0;
        will-change: transform, opacity;
    }}

    .stApp::before {{
        opacity: 0.16;
        animation: thunderDriftA 72s linear infinite;
    }}

    .stApp::after {{
        opacity: 0.10;
        transform: scaleX(-1) rotate(8deg);
        animation: thunderDriftB 97s linear infinite;
        animation-delay: -31s;
    }}

    /* Start state equals end state, so each cycle closes seamlessly. */
    @keyframes thunderDriftA {{
        0%   {{ transform: translate3d(0, 0, 0) scale(1.04); opacity: 0.13; }}
        25%  {{ opacity: 0.19; }}
        50%  {{ transform: translate3d(-3.5%, 2.2%, 0) scale(1.10); opacity: 0.15; }}
        75%  {{ opacity: 0.18; }}
        100% {{ transform: translate3d(0, 0, 0) scale(1.04); opacity: 0.13; }}
    }}

    @keyframes thunderDriftB {{
        0%   {{ transform: scaleX(-1) rotate(8deg) translate3d(0, 0, 0) scale(1.08); opacity: 0.08; }}
        33%  {{ opacity: 0.13; }}
        50%  {{ transform: scaleX(-1) rotate(8deg) translate3d(3%, -2.6%, 0) scale(1.02); opacity: 0.11; }}
        66%  {{ opacity: 0.12; }}
        100% {{ transform: scaleX(-1) rotate(8deg) translate3d(0, 0, 0) scale(1.08); opacity: 0.08; }}
    }}

    /* Content sits above the filaments. */
    /* The header stays out of this list: Streamlit fixes it over the page,
       and making it relative pushes all content down 60px in dark only. */
    [data-testid="stAppViewContainer"],
    section[data-testid="stSidebar"] {{
        position: relative;
        z-index: 1;
    }}

    /* Typography: Large Headings & Confident Hierarchy */
    h1, h2, h3, h4, h5, h6 {{
        color: #EAF5EF !important;
        letter-spacing: -0.03em !important;
        font-weight: 700 !important;
    }}

    p, span, div {{
        color: #9DB3A8;
    }}

    .datascope-pulse-pip {{
        display: inline-block;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: #27D58B;
        box-shadow: 0 0 6px #27D58B;
        margin-right: 6px;
        animation: pulsePipDark 3s infinite ease-in-out;
    }}

    @keyframes pulsePipDark {{
        0%, 100% {{ transform: scale(1); opacity: 0.85; }}
        50% {{ transform: scale(1.2); opacity: 1; }}
    }}

    /* Global Application Header / Navbar */
    .datascope-navbar-brand {{
        display: flex;
        align-items: center;
        gap: 14px;
    }}
    .datascope-brand-logo {{
        display: flex;
        align-items: center;
        justify-content: center;
        width: 44px;
        height: 44px;
        border-radius: 12px;
        background: linear-gradient(180deg, #163026 0%, #0C1A15 100%);
        border: 1px solid rgba(50, 190, 130, 0.20);
        border-top: 1px solid rgba(59, 231, 154, 0.35);
        color: #27D58B;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.08);
    }}
    .datascope-brand-text {{
        display: flex;
        flex-direction: column;
    }}
    .datascope-brand-name {{
        font-size: 1.55rem;
        font-weight: 800;
        letter-spacing: -0.035em;
        color: #EAF5EF;
        line-height: 1.1;
    }}
    .datascope-brand-tagline {{
        font-size: 0.65rem;
        font-weight: 700;
        letter-spacing: 0.12em;
        color: #27D58B;
        margin-top: 3px;
        display: flex;
        align-items: center;
    }}

    /* HERO STAGE: Precision Machined Signature Product Canvas */
    .datascope-hero-stage {{
        background: #102520;
        border-radius: 16px;
        border: 1px solid rgba(50, 190, 130, 0.15);
        border-top: 1px solid rgba(59, 231, 154, 0.32);
        box-shadow: 0 16px 45px -10px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.05);
        padding: 2.2rem 2.5rem;
        margin: 1.25rem 0 2rem 0;
        position: relative;
        overflow: hidden;
    }}
    /* Soft Electrical Wave Line */
    .datascope-hero-stage::before {{
        content: "";
        position: absolute;
        top: 0; left: 0; right: 0;
        height: 1px;
        background: linear-gradient(90deg, transparent 0%, rgba(59, 231, 154, 0.3) 35%, rgba(39, 213, 139, 0.75) 50%, rgba(59, 231, 154, 0.3) 65%, transparent 100%);
        pointer-events: none;
    }}
    .datascope-hero-stage::after {{
        content: "";
        position: absolute;
        top: -80px; right: -80px;
        width: 320px; height: 320px;
        background: radial-gradient(circle, rgba(39, 213, 139, 0.06) 0%, transparent 70%);
        pointer-events: none;
    }}
    .datascope-hero-grid {{
        display: grid;
        grid-template-columns: 1.45fr 1fr;
        gap: 2.5rem;
        align-items: center;
    }}
    @media (max-width: 900px) {{
        .datascope-hero-grid {{
            grid-template-columns: 1fr;
            gap: 1.8rem;
        }}
    }}
    .datascope-hero-content {{
        display: flex;
        flex-direction: column;
    }}
    .datascope-hero-badge {{
        display: inline-flex;
        align-items: center;
        background: #0C1A15;
        border: 1px solid rgba(50, 190, 130, 0.22);
        border-top: 1px solid rgba(59, 231, 154, 0.30);
        color: #27D58B;
        padding: 5px 16px;
        border-radius: 9999px;
        font-size: 0.70rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        width: fit-content;
        margin-bottom: 1.0rem;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05), 0 2px 6px rgba(0, 0, 0, 0.4);
    }}
    .datascope-hero-title {{
        font-size: 2.6rem !important;
        font-weight: 800 !important;
        line-height: 1.1 !important;
        letter-spacing: -0.035em !important;
        color: #EAF5EF !important;
        margin-bottom: 0.85rem !important;
    }}
    .datascope-gradient-text {{
        color: #27D58B;
        background: linear-gradient(135deg, #27D58B 0%, #5BFFB0 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}
    .datascope-hero-subtitle {{
        font-size: 0.98rem;
        line-height: 1.6;
        color: #9DB3A8;
        max-width: 560px;
        margin: 0;
    }}

    /* ENGINE TELEMETRY: Professional Monitoring Widget */
    .datascope-hero-telemetry {{
        display: flex;
        justify-content: flex-end;
        align-items: center;
        width: 100%;
    }}
    .datascope-telemetry-card {{
        background: #163026;
        border-radius: 14px;
        border: 1px solid rgba(50, 190, 130, 0.18);
        border-top: 1px solid rgba(59, 231, 154, 0.32);
        padding: 1.05rem 1.25rem;
        box-shadow: 0 10px 28px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.06);
        width: 100%;
        max-width: 375px;
        box-sizing: border-box;
    }}
    .datascope-telemetry-header {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding-bottom: 0.65rem;
        margin-bottom: 0.65rem;
        border-bottom: 1px solid rgba(50, 190, 130, 0.10);
    }}
    .datascope-telemetry-title {{
        font-size: 0.68rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        color: #EAF5EF;
        display: inline-flex;
        align-items: center;
        gap: 6px;
    }}
    .datascope-telemetry-icon-bolt svg {{
        stroke: #27D58B;
        width: 13px;
        height: 13px;
        display: block;
    }}
    .datascope-telemetry-status {{
        display: inline-flex;
        align-items: center;
        gap: 5px;
        font-size: 0.62rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #27D58B;
        background: #0C1A15;
        padding: 2.5px 8px;
        border-radius: 5px;
        border: 1px solid rgba(39, 213, 139, 0.30);
    }}
    .datascope-telemetry-status::before {{
        content: "";
        width: 5px;
        height: 5px;
        border-radius: 50%;
        background: #27D58B;
        box-shadow: 0 0 5px #27D58B;
        display: inline-block;
    }}
    .datascope-telemetry-row {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 0.36rem 0;
        font-size: 0.72rem;
        border-bottom: 1px solid rgba(50, 190, 130, 0.06);
    }}
    .datascope-telemetry-row:last-child {{
        border-bottom: none;
        padding-bottom: 0;
    }}
    .datascope-telemetry-label {{
        color: #9DB3A8;
        font-weight: 500;
        letter-spacing: 0.03em;
        font-size: 0.69rem;
        display: inline-flex;
        align-items: center;
        gap: 7px;
    }}
    .datascope-telemetry-icon svg {{
        stroke: #8DA197;
        width: 13px;
        height: 13px;
        display: block;
    }}
    .datascope-telemetry-val {{
        color: #EAF5EF;
        font-weight: 600;
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
        font-size: 0.71rem;
        letter-spacing: 0.01em;
    }}
    .datascope-telemetry-highlight {{
        color: #27D58B !important;
        font-weight: 700 !important;
    }}

    /* WORKBENCH & CONTAINER CARDS */
    .st-key-upload_card,
    .st-key-roles_card {{
        background: #102520 !important;
        border-radius: 16px !important;
        border: 1px solid rgba(50, 190, 130, 0.15) !important;
        border-top: 1px solid rgba(59, 231, 154, 0.28) !important;
        box-shadow: 0 16px 45px -10px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.04) !important;
        padding: 1.6rem 2.0rem 1.8rem 2.0rem !important;
        margin-bottom: 2rem !important;
        transition: border-color 0.25s ease, box-shadow 0.25s ease !important;
    }}
    .st-key-upload_card:hover,
    .st-key-roles_card:hover {{
        border-color: rgba(39, 213, 139, 0.32) !important;
        box-shadow: 0 20px 50px -8px rgba(0, 0, 0, 0.7) !important;
    }}

    .datascope-card-header {{
        margin-bottom: 1.25rem !important;
    }}
    .datascope-card-badge {{
        font-size: 0.68rem;
        font-weight: 800;
        letter-spacing: 0.12em;
        color: #27D58B;
        text-transform: uppercase;
        margin-bottom: 0.3rem;
    }}
    .datascope-card-badge-candidate {{
        color: #5BFFB0 !important;
    }}
    .datascope-card-title {{
        font-size: 1.45rem;
        font-weight: 800;
        color: #EAF5EF;
        letter-spacing: -0.025em;
        line-height: 1.2;
    }}
    .datascope-card-subtitle {{
        font-size: 0.86rem;
        color: #9DB3A8;
        margin-top: 0.25rem;
    }}

    /* Balanced 3-Column Layout: Delimiter (36%), Decimal separator (24%), CSV upload (40%) */
    .st-key-upload_card [data-testid="stHorizontalBlock"] {{
        display: flex !important;
        flex-direction: row !important;
        flex-wrap: nowrap !important;
        width: 100% !important;
        gap: 1.5rem !important;
        align-items: flex-start !important;
    }}
    .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {{
        min-width: 0 !important;
        display: flex !important;
        flex-direction: column !important;
    }}
    .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1) {{
        flex: 4.1 1 0px !important;
        width: 41% !important;
    }}
    .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) {{
        flex: 2.1 1 0px !important;
        width: 21% !important;
    }}
    .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(3) {{
        flex: 3.8 1 0px !important;
        width: 38% !important;
    }}

    /* Ensure Full Column Width for Controls */
    .st-key-upload_card [data-testid="stColumn"] [data-testid="stElementContainer"],
    .st-key-upload_card [data-testid="stColumn"] [data-testid="stVerticalBlock"] > div {{
        width: 100% !important;
        max-width: 100% !important;
    }}

    /* Labels Above Controls */
    .st-key-upload_card [data-testid="stWidgetLabel"] {{
        margin-bottom: 0.55rem !important;
        min-height: 24px !important;
        height: 24px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: flex-start !important;
    }}
    .st-key-upload_card [data-testid="stWidgetLabel"] label,
    .st-key-upload_card [data-testid="stWidgetLabel"] p {{
        font-size: 0.82rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.01em !important;
        color: #EAF5EF !important;
        white-space: nowrap !important;
        overflow: visible !important;
        margin: 0 !important;
    }}
    .st-key-upload_card [data-testid="stWidgetLabel"] button {{
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
        margin: 0 0 0 6px !important;
        width: 18px !important;
        height: 18px !important;
        min-height: 18px !important;
        transform: none !important;
    }}
    .st-key-upload_card [data-testid="stWidgetLabel"] svg {{
        stroke: #27D58B !important;
        fill: none !important;
        opacity: 0.85;
    }}

    /* HARDWARE SWITCHES: Inset Segmented Control Track */
    div[data-testid="stHorizontalBlock"]:has(.datascope-navbar-brand) div[role="radiogroup"] {{
        width: auto !important;
        min-width: 290px !important;
        padding: 4px 6px !important;
    }}
    div[data-testid="stHorizontalBlock"]:has(.datascope-navbar-brand) div[role="radiogroup"] button {{
        padding: 0 14px !important;
        font-size: 0.80rem !important;
    }}

    .st-key-upload_card [data-testid="stButtonGroup"] {{
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
        margin: 0 !important;
        height: auto !important;
        display: flex !important;
        flex-direction: column !important;
        width: 100% !important;
        max-width: 100% !important;
    }}
    .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"],
    div[data-baseweb="tab-list"],
    div[role="radiogroup"] {{
        background: #0C1A15 !important;
        border-radius: 9999px !important;
        padding: 3px !important;
        border: 1px solid rgba(50, 190, 130, 0.12) !important;
        border-top: 1px solid rgba(0, 0, 0, 0.6) !important;
        border-bottom: 1px solid rgba(50, 190, 130, 0.08) !important;
        box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.7), 0 1px 1px rgba(255, 255, 255, 0.02) !important;
        display: flex !important;
        width: 100% !important;
        max-width: 100% !important;
        height: 44px !important;
        box-sizing: border-box !important;
        align-items: stretch !important;
        gap: 3px !important;
    }}

    /* Segment Buttons / Inactive Hardware State */
    .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"],
    [data-testid="stButtonGroup"] button,
    div[data-baseweb="tab"],
    div[role="radiogroup"] label {{
        flex: 1 1 auto !important;
        min-width: 0 !important;
        height: 100% !important;
        background: transparent !important;
        border: 1px solid transparent !important;
        border-radius: 9999px !important;
        color: #8DA197 !important;
        font-weight: 600 !important;
        font-size: 0.80rem !important;
        padding: 0 4px !important;
        margin: 0 !important;
        display: inline-flex !important;
        align-items: center !important;
        justify-content: center !important;
        text-align: center !important;
        cursor: pointer !important;
        transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
        white-space: nowrap !important;
    }}
    .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"]:hover,
    [data-testid="stButtonGroup"] button:hover,
    div[data-baseweb="tab"]:hover,
    div[role="radiogroup"] label:hover {{
        color: #9DB3A8 !important;
        background: rgba(19, 39, 30, 0.4) !important;
    }}

    /* Elevated Active Hardware Tile */
    .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"][aria-checked="true"],
    .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"][aria-selected="true"],
    [data-testid="stButtonGroup"] button[aria-checked="true"],
    [data-testid="stButtonGroup"] button[aria-selected="true"],
    div[data-baseweb="tab"][aria-selected="true"],
    div[role="radiogroup"] label:has(input:checked),
    div[role="radiogroup"] label[data-checked="true"] {{
        background: linear-gradient(180deg, #174434 0%, #0C2A20 100%) !important;
        border: 1px solid rgba(39, 213, 139, 0.45) !important;
        border-top: 1.5px solid #27D58B !important;
        border-bottom: 1px solid rgba(0, 0, 0, 0.5) !important;
        border-radius: 9999px !important;
        color: #EAF5EF !important;
        font-weight: 700 !important;
        box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.18),
                    inset 0 -1.5px 2px rgba(0, 0, 0, 0.4),
                    0 3px 8px rgba(0, 0, 0, 0.6) !important;
        transform: translateY(-1px) !important;
    }}
    .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"] p,
    div[role="radiogroup"] div[data-testid="stMarkdownContainer"] p {{
        color: inherit !important;
        font-weight: inherit !important;
        font-size: 0.82rem !important;
        white-space: nowrap !important;
        overflow: visible !important;
        margin: 0 !important;
    }}
    div[role="radiogroup"] input[type="radio"] {{
        display: none !important;
    }}

    /* UPLOAD DROPZONE: Desktop Grade Ingestion Container */
    .st-key-upload_card [data-testid="stFileUploader"] {{
        background: transparent !important;
        border: none !important;
        box-shadow: none !important;
        padding: 0 !important;
        margin: 0 !important;
        height: auto !important;
        display: flex !important;
        flex-direction: column !important;
        width: 100% !important;
        max-width: 100% !important;
    }}
    .st-key-upload_card [data-testid="stFileUploaderDropzone"],
    .st-key-upload_card section[data-testid="stFileUploaderDropzone"] {{
        background: #0C1A15 !important;
        background-color: #0C1A15 !important;
        border-radius: 9999px !important;
        border: 1px solid rgba(50, 190, 130, 0.15) !important;
        border-top: 1px solid rgba(0, 0, 0, 0.6) !important;
        border-bottom: 1px solid rgba(50, 190, 130, 0.08) !important;
        padding: 4px 14px 4px 4px !important;
        min-height: 44px !important;
        height: 44px !important;
        box-sizing: border-box !important;
        box-shadow: inset 0 2px 5px rgba(0, 0, 0, 0.7), 0 1px 1px rgba(255, 255, 255, 0.02) !important;
        width: 100% !important;
        max-width: 100% !important;
        display: flex !important;
        flex-direction: row !important;
        align-items: center !important;
        justify-content: space-between !important;
        gap: 10px !important;
        transition: all 0.2s ease !important;
    }}
    .st-key-upload_card [data-testid="stFileUploaderDropzone"]:hover {{
        border: 1.5px dashed #27D58B !important;
    }}

    /* Tactile Industrial Upload Button */
    .st-key-upload_card [data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"] {{
        background: linear-gradient(180deg, #1B4D3A 0%, #0E3024 100%) !important;
        border: 1px solid rgba(39, 213, 139, 0.5) !important;
        border-top: 1.5px solid #27D58B !important;
        border-bottom: 1px solid rgba(0, 0, 0, 0.6) !important;
        border-radius: 9999px !important;
        box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.2),
                    inset 0 -1.5px 2px rgba(0, 0, 0, 0.4),
                    0 4px 12px rgba(0, 0, 0, 0.5) !important;
        color: #EAF5EF !important;
        font-weight: 700 !important;
        font-size: 0.82rem !important;
        padding: 0.35rem 1rem !important;
        height: 36px !important;
        min-height: 36px !important;
        white-space: nowrap !important;
        display: inline-flex !important;
        align-items: center !important;
        gap: 6px !important;
        transition: all 0.2s ease !important;
    }}
    .st-key-upload_card [data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"]:hover {{
        background: linear-gradient(180deg, #216048 0%, #133F30 100%) !important;
        border-color: #5BFFB0 !important;
        color: #FFFFFF !important;
        transform: translateY(-1px) !important;
        box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.25),
                    0 6px 16px rgba(0, 0, 0, 0.6) !important;
    }}
    .st-key-upload_card [data-testid="stFileUploaderDropzone"] [data-testid="stBaseButton-secondary"]:active {{
        transform: translateY(1px) !important;
        box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.7) !important;
    }}

    .st-key-upload_card [data-testid="stFileUploaderDropzoneInstructions"] {{
        display: flex !important;
        align-items: center !important;
        margin: 0 !important;
        padding: 0 4px !important;
        white-space: nowrap !important;
        overflow: visible !important;
    }}
    .st-key-upload_card [data-testid="stFileUploaderDropzoneInstructions"] span,
    .st-key-upload_card [data-testid="stFileUploaderDropzoneInstructions"] div,
    .st-key-upload_card [data-testid="stFileUploaderDropzone"] small {{
        color: #8DA197 !important;
        font-size: 0.76rem !important;
        font-weight: 600 !important;
        letter-spacing: 0.02em !important;
        margin: 0 !important;
        white-space: nowrap !important;
    }}

    /* Generic File Uploader Dropzone */
    [data-testid="stFileUploader"] {{
        background: #0C1A15 !important;
        border-radius: 16px !important;
        border: 1px solid rgba(50, 190, 130, 0.15) !important;
        padding: 1.25rem !important;
        box-shadow: inset 0 2px 6px rgba(0, 0, 0, 0.6) !important;
        transition: all 0.25s ease !important;
    }}
    [data-testid="stFileUploader"]:hover {{
        border: 1.5px dashed #27D58B !important;
    }}
    [data-testid="stFileUploaderDropzone"],
    section[data-testid="stFileUploaderDropzone"],
    [data-testid="stFileUploaderDropzone"] > div {{
        background: transparent !important;
        color: #9DB3A8 !important;
    }}

    /* BUTTON SYSTEM (Industrial Grade) */
    [data-testid="stBaseButton-primary"] {{
        background: linear-gradient(180deg, #1B4D3A 0%, #0E3024 100%) !important;
        border: 1px solid rgba(39, 213, 139, 0.5) !important;
        border-top: 1.5px solid #27D58B !important;
        border-bottom: 1px solid rgba(0, 0, 0, 0.6) !important;
        border-radius: 14px !important;
        padding: 0.65rem 1.75rem !important;
        box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.2),
                    inset 0 -1.5px 2px rgba(0, 0, 0, 0.4),
                    0 6px 18px rgba(0, 0, 0, 0.6) !important;
        color: #EAF5EF !important;
        font-weight: 700 !important;
        letter-spacing: -0.01em !important;
        transition: all 200ms ease !important;
        position: relative;
    }}
    [data-testid="stBaseButton-primary"]:hover {{
        background: linear-gradient(180deg, #216048 0%, #133F30 100%) !important;
        border-color: #5BFFB0 !important;
        color: #FFFFFF !important;
        box-shadow: inset 0 1px 1.5px rgba(255, 255, 255, 0.3),
                    0 10px 24px rgba(0, 0, 0, 0.75) !important;
        transform: translateY(-2px) !important;
    }}
    [data-testid="stBaseButton-primary"]:active {{
        transform: translateY(1px) !important;
        box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.7) !important;
    }}
    [data-testid="stBaseButton-primary"]:focus-visible {{
        outline: 2px solid #27D58B !important;
        outline-offset: 3px !important;
    }}
    [data-testid="stBaseButton-primary"] p {{
        color: #EAF5EF !important;
        font-weight: 700 !important;
        margin: 0 !important;
    }}

    [data-testid="stBaseButton-secondary"], [data-testid="stPopoverButton"] {{
        background: linear-gradient(180deg, #163026 0%, #0B1813 100%) !important;
        color: #EAF5EF !important;
        border-radius: 14px !important;
        border: 1px solid rgba(50, 190, 130, 0.18) !important;
        border-top: 1px solid rgba(255, 255, 255, 0.08) !important;
        border-bottom: 1px solid rgba(0, 0, 0, 0.45) !important;
        padding: 0.45rem 0.95rem !important;
        font-size: 0.84rem !important;
        font-weight: 600 !important;
        letter-spacing: -0.01em !important;
        box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.06),
                    0 4px 12px rgba(0, 0, 0, 0.5) !important;
        transition: all 200ms ease !important;
    }}
    [data-testid="stBaseButton-secondary"]:hover, [data-testid="stPopoverButton"]:hover {{
        background: linear-gradient(180deg, #193A2C 0%, #102A22 100%) !important;
        border-color: rgba(39, 213, 139, 0.4) !important;
        border-top-color: #27D58B !important;
        color: #FFFFFF !important;
        transform: translateY(-2px) !important;
        box-shadow: inset 0 1px 1px rgba(255, 255, 255, 0.12),
                    0 8px 18px rgba(0, 0, 0, 0.6) !important;
    }}
    [data-testid="stBaseButton-secondary"]:active, [data-testid="stPopoverButton"]:active {{
        transform: translateY(1px) !important;
        box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.7) !important;
    }}
    [data-testid="stBaseButton-secondary"]:focus-visible, [data-testid="stPopoverButton"]:focus-visible {{
        outline: 2px solid #27D58B !important;
        outline-offset: 3px !important;
    }}

    /* INPUTS & SELECTS */
    div[data-testid="stTextInput"] input, div[data-baseweb="select"] > div {{
        background: #0C1A15 !important;
        border-radius: 12px !important;
        border: 1px solid rgba(50, 190, 130, 0.18) !important;
        border-top: 1px solid rgba(0, 0, 0, 0.6) !important;
        border-bottom: 1px solid rgba(50, 190, 130, 0.08) !important;
        color: #EAF5EF !important;
        padding: 0.60rem 1.2rem !important;
        box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.6) !important;
        font-size: 0.88rem !important;
        transition: all 200ms ease !important;
    }}
    div[data-testid="stTextInput"] input:focus, div[data-baseweb="select"] > div:focus-within {{
        border-color: #27D58B !important;
        box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.5), 0 0 0 2px rgba(39, 213, 139, 0.18) !important;
        outline: none !important;
    }}
    div[data-baseweb="select"] svg {{
        fill: #27D58B !important;
    }}

    /* CHECKBOX */
    [data-testid="stCheckbox"] {{
        background: #0C1A15 !important;
        border: 1px solid rgba(50, 190, 130, 0.18) !important;
        border-radius: 9999px !important;
        padding: 0.38rem 1.0rem !important;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.4) !important;
        transition: all 200ms ease !important;
        width: fit-content !important;
        max-width: 100% !important;
        box-sizing: border-box !important;
    }}
    [data-testid="stCheckbox"]:hover {{
        border-color: rgba(39, 213, 139, 0.35) !important;
        transform: translateY(-1px) !important;
    }}
    [data-testid="stCheckbox"] label {{
        display: inline-flex !important;
        align-items: center !important;
        gap: 8px !important;
        cursor: pointer !important;
        margin: 0 !important;
        max-width: 100% !important;
    }}
    [data-testid="stCheckbox"] span[role="checkbox"] {{
        background: #050F0B !important;
        border: 1.5px solid rgba(50, 190, 130, 0.3) !important;
        border-radius: 4px !important;
        box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.6) !important;
        transition: all 0.2s ease !important;
        flex-shrink: 0 !important;
    }}
    [data-testid="stCheckbox"] span[role="checkbox"][aria-checked="true"] {{
        background: #27D58B !important;
        border-color: #27D58B !important;
    }}
    [data-testid="stCheckbox"] span[role="checkbox"][aria-checked="true"] svg {{
        fill: #050F0B !important;
    }}
    [data-testid="stCheckbox"] p {{
        font-size: 0.82rem !important;
        font-weight: 600 !important;
        color: #EAF5EF !important;
        margin: 0 !important;
        white-space: nowrap !important;
        overflow: hidden !important;
        text-overflow: ellipsis !important;
    }}

    /* METRIC CARDS */
    [data-testid="stMetric"] {{
        background: #102520 !important;
        border-radius: 14px !important;
        padding: 1.25rem 1.4rem !important;
        border: 1px solid rgba(50, 190, 130, 0.15) !important;
        border-top: 2px solid #27D58B !important;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.04) !important;
        transition: all 200ms ease !important;
    }}
    [data-testid="stMetric"]:hover {{
        transform: translateY(-2px) !important;
        border-color: rgba(39, 213, 139, 0.35) !important;
    }}
    [data-testid="stMetricLabel"] p {{
        font-size: 0.72rem !important;
        text-transform: uppercase !important;
        letter-spacing: 0.08em !important;
        font-weight: 700 !important;
        color: #8DA197 !important;
    }}
    [data-testid="stMetricValue"] div {{
        font-size: 2.1rem !important;
        font-weight: 800 !important;
        letter-spacing: -0.03em !important;
        color: #EAF5EF !important;
        line-height: 1.15 !important;
    }}

    /* DATA TABLE */
    [data-testid="stDataFrame"] {{
        border-radius: 14px !important;
        overflow: hidden !important;
        border: 1px solid rgba(50, 190, 130, 0.15) !important;
        border-top: 1px solid rgba(59, 231, 154, 0.25) !important;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.6) !important;
        background: #102520 !important;
    }}
    [data-testid="stDataFrame"]:hover {{
        border-color: rgba(39, 213, 139, 0.30) !important;
    }}

    /* WORKSPACE SECTION BANNER */
    .datascope-section-banner {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: #102520;
        border: 1px solid rgba(50, 190, 130, 0.15);
        border-top: 1px solid rgba(59, 231, 154, 0.25);
        padding: 0.85rem 1.6rem;
        border-radius: 14px;
        margin-bottom: 1.6rem;
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);
    }}
    .datascope-section-title {{
        font-size: 0.95rem;
        font-weight: 700;
        color: #EAF5EF;
        display: inline-flex;
        align-items: center;
        gap: 10px;
    }}
    .datascope-banner-icon {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: 28px;
        height: 28px;
        border-radius: 8px;
        background: #0C1A15;
        border: 1px solid rgba(50, 190, 130, 0.25);
        color: #27D58B;
    }}
    .datascope-section-pill {{
        background: #0C1A15;
        color: #27D58B;
        border: 1px solid rgba(39, 213, 139, 0.35);
        border-top: 1px solid rgba(59, 231, 154, 0.45);
        padding: 4px 14px;
        border-radius: 9999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.4);
    }}

    /* METADATA PILLS */
    .datascope-meta-pill-container {{
        display: flex;
        gap: 12px;
        flex-wrap: wrap;
        margin-bottom: 1.6rem;
        align-items: center;
    }}
    .datascope-meta-pill {{
        background: #102520;
        border: 1px solid rgba(50, 190, 130, 0.15);
        border-top: 1px solid rgba(59, 231, 154, 0.22);
        color: #EAF5EF;
        padding: 6px 15px;
        border-radius: 9999px;
        font-size: 0.76rem;
        font-weight: 600;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.4);
    }}
    .datascope-meta-pill-tag {{
        color: #27D58B;
        font-size: 0.68rem;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-right: 6px;
    }}

    /* EMPTY STATE BOX */
    .datascope-empty-state-box {{
        background: #102520;
        border-radius: 16px;
        border: 1px dashed rgba(50, 190, 130, 0.22);
        padding: 3rem 2rem;
        text-align: center;
        margin: 1.5rem 0;
        box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
    }}
    .datascope-empty-state-icon {{
        width: 48px;
        height: 48px;
        margin: 0 auto 1.25rem auto;
        border-radius: 12px;
        background: #0C1A15;
        border: 1px solid rgba(50, 190, 130, 0.25);
        display: flex;
        align-items: center;
        justify-content: center;
        color: #27D58B;
    }}
    .datascope-empty-state-title {{
        font-size: 1.15rem;
        font-weight: 700;
        color: #EAF5EF;
        margin-bottom: 0.5rem;
        letter-spacing: -0.015em;
    }}
    .datascope-empty-state-desc {{
        font-size: 0.88rem;
        color: #9DB3A8;
        max-width: 520px;
        margin: 0 auto;
        line-height: 1.5;
    }}

    /* FLOW CONNECTOR */
    .datascope-flow-connector {{
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 1.25rem auto 1.75rem auto;
        position: relative;
    }}
    .datascope-flow-connector::before {{
        content: "";
        position: absolute;
        top: 50%;
        left: 0; right: 0;
        height: 1px;
        background: linear-gradient(90deg, transparent 5%, rgba(39, 213, 139, 0.22) 50%, transparent 95%);
    }}
    .datascope-flow-pip {{
        position: relative;
        z-index: 2;
        width: 28px;
        height: 28px;
        border-radius: 50%;
        background: #163026;
        border: 1px solid rgba(50, 190, 130, 0.25);
        border-top: 1px solid rgba(59, 231, 154, 0.35);
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.5);
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    .datascope-flow-pip::after {{
        content: "";
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: #27D58B;
        box-shadow: 0 0 6px #27D58B;
    }}

    /* CHART STAGE */
    .datascope-chart-stage {{
        background: #102520;
        border-radius: 16px;
        border: 1px solid rgba(50, 190, 130, 0.15);
        border-top: 1px solid rgba(59, 231, 154, 0.28);
        padding: 1.8rem;
        box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.04);
        margin-bottom: 1.75rem;
    }}

    /* COMPARISON CARDS */
    .st-key-before_card, .st-key-after_card {{
        background: #102520 !important;
        border-radius: 16px !important;
        border: 1px solid rgba(50, 190, 130, 0.15) !important;
        border-top: 1px solid rgba(59, 231, 154, 0.28) !important;
        box-shadow: 0 16px 40px rgba(0, 0, 0, 0.6), inset 0 1px 0 rgba(255, 255, 255, 0.04) !important;
        padding: 1.8rem !important;
        margin-bottom: 1.5rem !important;
        transition: transform 0.2s ease, border-color 0.2s ease !important;
    }}
    .st-key-before_card:hover, .st-key-after_card:hover {{
        transform: translateY(-2px);
        border-color: rgba(39, 213, 139, 0.35) !important;
    }}

    /* DIRECTION BAR */
    .datascope-direction-bar {{
        background: #102520;
        border: 1px solid rgba(50, 190, 130, 0.15);
        border-top: 1px solid rgba(59, 231, 154, 0.25);
        border-radius: 14px;
        padding: 1rem 1.6rem;
        margin: 1.25rem 0 1.6rem 0;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 8px 24px rgba(0,0,0,0.5);
    }}
    .datascope-direction-left {{
        display: flex;
        align-items: center;
        gap: 10px;
    }}
    .datascope-direction-badge {{
        font-size: 0.74rem;
        font-weight: 700;
        color: #27D58B;
        letter-spacing: 0.08em;
        text-transform: uppercase;
    }}
    .datascope-direction-title {{
        color: #EAF5EF;
        font-size: 0.88rem;
    }}
    .datascope-direction-arrow {{
        color: #27D58B;
        margin: 0 6px;
    }}
    .datascope-direction-meta {{
        font-size: 0.78rem;
        color: #9DB3A8;
    }}
    .datascope-direction-count {{
        color: #EAF5EF;
    }}

    /* RESPONSIVENESS */
    @media (max-width: 1024px) and (min-width: 768px) {{
        .st-key-upload_card [data-testid="stHorizontalBlock"] {{
            flex-wrap: wrap !important;
            gap: 1.25rem !important;
        }}
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1) {{
            flex: 1 1 calc(50% - 0.75rem) !important;
            width: calc(50% - 0.75rem) !important;
        }}
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2) {{
            flex: 1 1 calc(50% - 0.75rem) !important;
            width: calc(50% - 0.75rem) !important;
        }}
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(3) {{
            flex: 1 1 100% !important;
            width: 100% !important;
        }}
    }}
    @media (max-width: 767px) {{
        .st-key-upload_card [data-testid="stHorizontalBlock"] {{
            flex-direction: column !important;
            gap: 1.25rem !important;
        }}
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"],
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(1),
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(2),
        .st-key-upload_card [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"]:nth-child(3) {{
            width: 100% !important;
            flex: 1 1 100% !important;
            max-width: 100% !important;
        }}
        .st-key-upload_card [data-testid="stWidgetLabel"] {{
            justify-content: flex-start !important;
            text-align: left !important;
        }}
        .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"] {{
            font-size: 0.74rem !important;
            padding: 0 2px !important;
        }}
        .st-key-upload_card [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"] p {{
            font-size: 0.74rem !important;
        }}
        .st-key-upload_card [data-testid="stFileUploaderDropzone"] {{
            flex-direction: row !important;
            align-items: center !important;
            justify-content: space-between !important;
            gap: 8px !important;
            min-height: 44px !important;
            height: 44px !important;
            border-radius: 9999px !important;
            padding: 4px 12px 4px 4px !important;
        }}
    }}

    /* =====================================================================
       INTERACTIVE THUNDER LAYER (dark only)
       The canvas engine (styles/themes/dark_fx.py) paints the circuit field
       behind the app. These rules move the page backdrop onto the html element, open the
       app surfaces so the field reads through them as frosted glass, and light
       card edges where the cursor is (--ds-mx / --ds-my, set by the engine).
       ===================================================================== */
    html {{
        background-color: #030907 !important;
        background-image:
            radial-gradient(circle, rgba(39, 213, 139, 0.11) 1px, transparent 1.5px),
            radial-gradient(ellipse 95% 50% at 50% -10%, rgba(39, 213, 139, 0.13) 0%, transparent 62%),
            radial-gradient(circle at 92% 14%, rgba(25, 232, 200, 0.09) 0%, transparent 46%),
            radial-gradient(circle at 6% 55%, rgba(14, 122, 82, 0.10) 0%, transparent 52%),
            radial-gradient(ellipse 85% 45% at 50% 104%, rgba(20, 110, 72, 0.11) 0%, transparent 60%) !important;
        /* 26px dot grid, offset so dots sit on multiples of 26 (matches dark_fx.py) */
        background-size: 26px 26px, 100% 100%, 100% 100%, 100% 100%, 100% 100% !important;
        background-position: -13px -13px, 0 0, 0 0, 0 0, 0 0 !important;
        background-attachment: fixed !important;
    }}
    body {{
        background: transparent !important;
    }}
    .stApp {{
        background: transparent !important;
        z-index: 1;
    }}
    /* The SVG drift is the no-JavaScript fallback; the canvas replaces it. */
    html[data-ds-fx="on"] .stApp::before,
    html[data-ds-fx="on"] .stApp::after {{
        display: none !important;
    }}

    [data-testid="stHeader"] {{
        background: rgba(3, 9, 7, 0.55) !important;
        -webkit-backdrop-filter: blur(14px) saturate(140%);
        backdrop-filter: blur(14px) saturate(140%);
        border-bottom: 1px solid rgba(39, 213, 139, 0.08);
    }}

    /* Frosted-glass surfaces with a cursor-following edge light. */
    .datascope-hero-stage,
    .datascope-section-banner {{
        background:
            linear-gradient(rgba(10, 28, 22, 0.50), rgba(10, 28, 22, 0.50)) padding-box,
            radial-gradient(460px circle at var(--ds-mx, -999px) var(--ds-my, -999px), rgba(91, 255, 176, 0.42), transparent 45%) fixed border-box,
            linear-gradient(rgba(50, 190, 130, 0.18), rgba(50, 190, 130, 0.18)) border-box !important;
        border: 1px solid transparent !important;
        -webkit-backdrop-filter: blur(14px) saturate(140%);
        backdrop-filter: blur(14px) saturate(140%);
    }}
    .st-key-upload_card,
    .st-key-before_card,
    .st-key-after_card,
    [data-testid="stMetric"] {{
        background:
            linear-gradient(rgba(10, 28, 22, 0.64), rgba(10, 28, 22, 0.64)) padding-box,
            radial-gradient(460px circle at var(--ds-mx, -999px) var(--ds-my, -999px), rgba(91, 255, 176, 0.40), transparent 45%) fixed border-box,
            linear-gradient(rgba(50, 190, 130, 0.17), rgba(50, 190, 130, 0.17)) border-box !important;
        border: 1px solid transparent !important;
        -webkit-backdrop-filter: blur(16px) saturate(135%);
        backdrop-filter: blur(16px) saturate(135%);
    }}
    /* Hover glows instead of lifting: a transform would detach the fixed edge light. */
    .st-key-upload_card:hover,
    .st-key-before_card:hover,
    .st-key-after_card:hover,
    [data-testid="stMetric"]:hover {{
        transform: none !important;
        border-color: transparent !important;
        box-shadow: 0 20px 50px -8px rgba(0, 0, 0, 0.7), 0 0 44px -12px rgba(39, 213, 139, 0.38) !important;
    }}
    [data-testid="stMetric"] {{
        border-top: 2px solid rgba(39, 213, 139, 0.85) !important;
    }}
    .datascope-empty-state-box {{
        background: rgba(10, 28, 22, 0.58) !important;
        -webkit-backdrop-filter: blur(14px) saturate(130%);
        backdrop-filter: blur(14px) saturate(130%);
    }}
    .datascope-telemetry-card {{
        background: rgba(6, 18, 14, 0.62) !important;
    }}

    /* Headings that sit straight on the field get a soft halo for legibility. */
    .datascope-card-header,
    .datascope-meta-pill-container,
    .datascope-navbar-brand {{
        text-shadow: 0 0 16px rgba(3, 9, 7, 0.95), 0 1px 3px rgba(3, 9, 7, 0.9);
    }}

    /* Readiness verdict banner. Status colours are fixed per state and kept
       apart from the brand accent so "ready" never reads as decoration. */
    .datascope-verdict {{
        border-radius: 14px;
        padding: 1.1rem 1.4rem 1.15rem 1.4rem;
        margin: 0.4rem 0 1rem 0;
        border: 1px solid;
        border-left-width: 5px;
    }}
    .datascope-verdict-label {{
        font-size: 1.35rem;
        font-weight: 800;
        letter-spacing: -0.01em;
        line-height: 1.25;
    }}
    .datascope-verdict-counts {{
        font-size: 0.86rem;
        font-weight: 600;
        margin-top: 2px;
        color: #C9DDD3 !important;
    }}
    .datascope-verdict-advice {{
        font-size: 0.92rem;
        margin-top: 6px;
        color: #9DB3A8 !important;
    }}
    .datascope-verdict-ready {{ background: linear-gradient(rgba(56, 189, 248, 0.07), rgba(56, 189, 248, 0.07)), #0E1A16; border-color: rgba(125, 211, 252, 0.45); }}
    .datascope-verdict-ready .datascope-verdict-label {{ color: #7DD3FC !important; }}
    .datascope-verdict-warn {{ background: linear-gradient(rgba(251, 191, 36, 0.08), rgba(251, 191, 36, 0.08)), #0E1A16; border-color: rgba(251, 191, 36, 0.50); }}
    .datascope-verdict-warn .datascope-verdict-label {{ color: #FCD34D !important; }}
    .datascope-verdict-block {{ background: linear-gradient(rgba(248, 113, 113, 0.09), rgba(248, 113, 113, 0.09)), #0E1A16; border-color: rgba(248, 113, 113, 0.55); }}
    .datascope-verdict-block .datascope-verdict-label {{ color: #FCA5A5 !important; }}

    /* Issue panels sit on a solid surface: findings are read, not decorated. */
    [data-testid="stExpander"] details {{
        background: rgba(11, 24, 20, 0.96) !important;
    }}

    /* Header mode toggle: geometry is identical in both themes so switching
       theme only recolours it; nothing in the header moves. */
    .st-key-nav_mode [data-testid="stButtonGroup"] {{
        background: transparent !important;
        border: 0 !important;
        box-shadow: none !important;
        padding: 0 !important;
        margin: 0 !important;
        height: auto !important;
    }}
    .st-key-nav_mode [data-testid="stButtonGroup"] div[role="radiogroup"] {{
        box-sizing: border-box !important;
        height: 44px !important;
        padding: 4px 6px !important;
        border-width: 1px !important;
        margin: 0 !important;
        gap: 3px !important;
        align-items: center !important;
    }}
    .st-key-nav_mode [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"] {{
        box-sizing: border-box !important;
        height: 34px !important;
        min-height: 34px !important;
        padding: 0 16px !important;
        border-width: 1px !important;
        margin: 0 !important;
    }}

    .datascope-navbar-brand {{
        box-sizing: border-box !important;
        height: 48px !important;
        align-items: center !important;
    }}

    [data-testid="stPopover"] > div > button,
    [data-testid="stPopoverButton"] {{
        box-sizing: border-box !important;
        height: 44px !important;
        min-height: 44px !important;
        padding-top: 0 !important;
        padding-bottom: 0 !important;
    }}

    .st-key-nav_mode [data-testid="stButtonGroup"] div[role="radiogroup"] {{
        width: 320px !important;
    }}
    .st-key-nav_mode [data-testid="stButtonGroup"] div[role="radiogroup"] button[role="radio"] {{
        flex: 1 1 0 !important;
    }}
    /* Hero geometry shared by both themes so the page below never shifts. */
    .datascope-hero-stage {{
        padding: 2.6rem 2.8rem !important;
    }}
    .datascope-hero-badge {{
        font-size: 0.72rem !important;
        line-height: 1.6 !important;
        padding: 6px 14px !important;
        border-width: 1px !important;
        box-sizing: border-box !important;
        margin: 0 0 1.1rem 0 !important;
    }}
    .datascope-hero-title {{
        font-size: 2.75rem !important;
        line-height: 1.08 !important;
        margin: 0 0 0.9rem 0 !important;
    }}
    .datascope-hero-subtitle {{
        font-size: 1.02rem !important;
        line-height: 1.6 !important;
        margin: 0 !important;
    }}

    .datascope-card-badge {{
        display: flex !important;
        width: fit-content !important;
        align-items: center !important;
    }}

    /* Data presentation: section sub-heads, chart tooltips, delimiter check. */
    .datascope-subhead {{
        display: flex;
        align-items: center;
        gap: 10px;
        margin: 1.5rem 0 0.75rem 0;
    }}
    .datascope-subhead-title {{
        font-size: 0.98rem;
        font-weight: 700;
        letter-spacing: -0.01em;
        color: #EAF5EF !important;
    }}
    .datascope-subhead-meta {{
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
        font-size: 0.68rem;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #8FC7AE !important;
        background: rgba(39, 213, 139, 0.08);
        border: 1px solid rgba(39, 213, 139, 0.22);
        border-radius: 999px;
        padding: 3px 10px;
    }}
    #vg-tooltip-element {{
        background: rgba(10, 26, 21, 0.97) !important;
        border: 1px solid rgba(39, 213, 139, 0.30) !important;
        border-radius: 10px !important;
        box-shadow: 0 16px 36px -14px rgba(0, 0, 0, 0.8) !important;
        padding: 10px 12px !important;
        max-width: 340px !important;
        color: #EAF5EF !important;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif !important;
        font-size: 12px !important;
    }}
    #vg-tooltip-element table tr td.key {{
        color: #8FC7AE !important;
        font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace !important;
        font-size: 10.5px !important;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        padding: 3px 12px 3px 0 !important;
        vertical-align: top;
        white-space: nowrap;
        max-width: 110px;
        overflow: hidden;
        text-overflow: ellipsis;
    }}
    #vg-tooltip-element table tr td.value {{
        color: #EAF5EF !important;
        font-weight: 600;
        text-align: left !important;
        padding: 3px 0 !important;
        white-space: normal !important;
        word-break: break-word;
        max-width: 220px;
    }}
    [class*="st-key-delimiter_fix_"] {{
        background:
            linear-gradient(rgba(38, 30, 8, 0.72), rgba(38, 30, 8, 0.72)) padding-box,
            linear-gradient(rgba(255, 178, 36, 0.50), rgba(255, 178, 36, 0.16)) border-box !important;
        border: 1px solid transparent !important;
        border-radius: 16px !important;
        padding: 1.4rem 1.6rem 1.2rem 1.6rem !important;
        margin-bottom: 1.5rem !important;
        -webkit-backdrop-filter: blur(14px);
        backdrop-filter: blur(14px);
    }}
    [class*="st-key-delimiter_fix_"] .datascope-card-badge {{
        color: #FFB224 !important;
    }}

    /* Headline: a global span colour rule was greying the heading text. */
    h1 span[data-heading-text], h2 span[data-heading-text], h3 span[data-heading-text],
    h4 span[data-heading-text], h5 span[data-heading-text], h6 span[data-heading-text] {{
        color: inherit !important;
    }}
    .datascope-hero-title {{
        text-shadow: 0 0 42px rgba(39, 213, 139, 0.16);
    }}
    .datascope-gradient-text {{
        background: linear-gradient(100deg, #27D58B 0%, #5BFFB0 28%, #19E8C8 50%, #5BFFB0 72%, #27D58B 100%) !important;
        background-size: 240% 100% !important;
        -webkit-background-clip: text !important;
        background-clip: text !important;
        -webkit-text-fill-color: transparent !important;
        filter: drop-shadow(0 0 18px rgba(39, 213, 139, 0.28));
        animation: dsCurrentShimmer 9s ease-in-out infinite;
    }}
    @keyframes dsCurrentShimmer {{
        0%, 100% {{ background-position: 0% 50%; }}
        50% {{ background-position: 100% 50%; }}
    }}

    @media (prefers-reduced-motion: reduce) {{
        /* Filaments hold a static composition rather than disappearing. */
        .stApp::before, .stApp::after {{
            animation: none !important;
            opacity: 0.12 !important;
        }}
        *, *::before, *::after {{
            animation-duration: 0.01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: 0.01ms !important;
            scroll-behavior: auto !important;
        }}
    }}
    """



