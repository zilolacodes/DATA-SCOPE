"""
Dark Theme Design Tokens (Isolated).
Contains all visual tokens for the Dark Theme: enterprise obsidian/emerald palettes,
luminescence, deep ambient shadows, and neon highlights.
"""

from typing import Dict, Any

DARK_TOKENS: Dict[str, Any] = {
    # Palettes
    "bg_main": "#050F0B",
    "surface_card": "#0C1A15",
    "surface_sec": "#0B1813",
    "surface_subtle": "#071511",
    "surface_recessed": "#030907",
    "surface_elevated": "#163026",
    
    # Typography colors
    "text_primary": "#EAF5EF",
    "text_secondary": "#9DB3A8",
    "text_muted": "#8DA197",
    "text_contrast": "#FFFFFF",
    
    # Brand & accents
    "accent_primary": "#27D58B",
    "accent_hover": "#5BFFB0",
    "accent_cyan": "#19E8C8",
    "accent_hot": "#5BFFB0",
    "accent_deep": "#0E7A52",
    "accent_glow": "rgba(39, 213, 139, 0.22)",
    "accent_subtle": "rgba(39, 213, 139, 0.06)",
    "accent_border": "rgba(50, 190, 130, 0.15)",
    
    # Status
    "success": "#3BE79A",
    "success_bg": "#0B1813",
    "success_border": "rgba(39, 213, 139, 0.30)",
    "warning": "#FFB224",
    "error": "#FF8A8A",
    
    # Borders
    "border_subtle": "rgba(50, 190, 130, 0.15)",
    "border_medium": "rgba(50, 190, 130, 0.20)",
    "border_card": "rgba(50, 190, 130, 0.15)",
    "border_top_highlight": "rgba(59, 231, 154, 0.28)",
    
    # Elevation & Shadows
    "shadow_sm": "0 2px 6px rgba(0, 0, 0, 0.4)",
    "shadow_md": "0 8px 24px rgba(0, 0, 0, 0.5)",
    "shadow_lg": "0 16px 40px rgba(0, 0, 0, 0.6)",
    "shadow_hero": "0 20px 50px rgba(0, 0, 0, 0.6), 0 0 25px rgba(39, 213, 139, 0.06)",
    "shadow_inset": "inset 0 1px 0 rgba(255, 255, 255, 0.08)",
    "shadow_recessed": "inset 0 2px 5px rgba(0, 0, 0, 0.5)",
    
    # Primary Button
    "btn_primary_bg": "linear-gradient(180deg, #27D58B 0%, #0E7A52 100%)",
    "btn_primary_text": "#04100B",
    "btn_primary_shadow": "0 0 18px rgba(39, 213, 139, 0.35), inset 0 1px 1px rgba(255, 255, 255, 0.4)",
    
    # Secondary Button
    "btn_sec_bg": "linear-gradient(180deg, #163026 0%, #0B1813 100%)",
    "btn_sec_text": "#EAF5EF",
    "btn_sec_border": "rgba(50, 190, 130, 0.20)",
    "btn_sec_shadow": "0 4px 14px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.08)",
    
    # Ingestion Dropzone & Segmented
    "track_bg": "#0B1813",
    "segment_active_bg": "linear-gradient(180deg, #163026 0%, #102520 100%)",
    "dropzone_bg": "#0B1813",
    "dropzone_border": "1.5px dashed rgba(50, 190, 130, 0.30)",
}


# ---------------------------------------------------------------------------
# DARK_PALETTE: the dark theme's own colour source.
# Previously THEMES["dark"] inside styles/themes/generator.py, which light.py
# also imported. Both themes reading one object is what let a dark-mode edit
# change light mode, so each theme now owns its palette outright.
# styles/themes/light.py must never import this module.
# ---------------------------------------------------------------------------
DARK_PALETTE: Dict[str, str] = {
    "hi": "#163026", "lo": "#030907", "surface": "#0C1A15", "text": "#EAF5EF",
    "text_muted": "#9DB3A8", "accent": "#27D58B", "btn_primary_text": "#04100B",
    "banner_bg": "linear-gradient(135deg, rgba(22, 48, 38, 0.88) 0%, rgba(12, 26, 21, 0.96) 100%)",
    "banner_text": "#EAF5EF",
    "banner_pill_bg": "rgba(39, 213, 139, 0.16)", "banner_pill_text": "#5BFFB0",
    "bg_canvas": "#040A08", "surface_card": "#0C1A15", "surface_elevated": "#112620",
    "surface_subtle": "#050F0B", "text_primary": "#EAF5EF", "text_secondary": "#7FF2C4",
    "brand_teal": "#19E8C8", "delta_positive": "#5BFFB0", "delta_negative": "#FF8A8A",
    "delta_neutral": "#B6C7C5", "primary_btn_bg": "#27D58B", "primary_btn_text": "#04100B",
}


# ---------------------------------------------------------------------------
# THUNDER_FILAMENTS_SVG: the drifting electric-current background, dark mode only.
# A self-contained inline SVG data URI - no network request, no JavaScript, no
# external asset, so it works in a strictly local/offline app. It is animated in
# styles/themes/dark.py with transform and opacity only (never background-position,
# filter or box-shadow, which force full repaints).
# ---------------------------------------------------------------------------
THUNDER_FILAMENTS_SVG: str = (
    "data:image/svg+xml;charset=utf-8,%3Csvg%20xmlns%3D%27http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%27%20viewBox%3D%270%200%201440%20900%27%20preserveAspectRatio%3D%27xMidYMid%20slice%27%3E%3Cdefs%3E%3ClinearGradient%20id%3D%27a%27%20x1%3D%270%27%20y1%3D%270%27%20x2%3D%271%27%20y2%3D%271%27%3E%3Cstop%20offset%3D%270%25%27%20stop-color%3D%27%2327D58B%27%20stop-opacity%3D%270%27%2F%3E%3Cstop%20offset%3D%2730%25%27%20stop-color%3D%27%2327D58B%27%20stop-opacity%3D%27.85%27%2F%3E%3Cstop%20offset%3D%2752%25%27%20stop-color%3D%27%235BFFB0%27%20stop-opacity%3D%271%27%2F%3E%3Cstop%20offset%3D%2774%25%27%20stop-color%3D%27%2327D58B%27%20stop-opacity%3D%27.7%27%2F%3E%3Cstop%20offset%3D%27100%25%27%20stop-color%3D%27%230E7A52%27%20stop-opacity%3D%270%27%2F%3E%3C%2FlinearGradient%3E%3ClinearGradient%20id%3D%27c%27%20x1%3D%271%27%20y1%3D%270%27%20x2%3D%270%27%20y2%3D%271%27%3E%3Cstop%20offset%3D%270%25%27%20stop-color%3D%27%2319E8C8%27%20stop-opacity%3D%270%27%2F%3E%3Cstop%20offset%3D%2740%25%27%20stop-color%3D%27%2319E8C8%27%20stop-opacity%3D%27.8%27%2F%3E%3Cstop%20offset%3D%2760%25%27%20stop-color%3D%27%237FF2C4%27%20stop-opacity%3D%27.95%27%2F%3E%3Cstop%20offset%3D%27100%25%27%20stop-color%3D%27%230E7A52%27%20stop-opacity%3D%270%27%2F%3E%3C%2FlinearGradient%3E%3Cfilter%20id%3D%27b%27%20x%3D%27-20%25%27%20y%3D%27-20%25%27%20width%3D%27140%25%27%20height%3D%27140%25%27%3E%3CfeGaussianBlur%20stdDeviation%3D%277%27%2F%3E%3C%2Ffilter%3E%3Cfilter%20id%3D%27s%27%20x%3D%27-20%25%27%20y%3D%27-20%25%27%20width%3D%27140%25%27%20height%3D%27140%25%27%3E%3CfeGaussianBlur%20stdDeviation%3D%272%27%2F%3E%3C%2Ffilter%3E%3C%2Fdefs%3E%3Cg%20fill%3D%27none%27%20stroke-linecap%3D%27round%27%3E%3Cg%20filter%3D%27url%28%23b%29%27%20opacity%3D%27.85%27%3E%3Cpath%20d%3D%27M-120%20640C180%20560%20300%20300%20560%20338S940%20520%201140%20392%201420%20150%201600%20220%27%20stroke%3D%27url%28%23a%29%27%20stroke-width%3D%279%27%2F%3E%3Cpath%20d%3D%27M-120%20300C140%20350%20280%20150%20520%20196S880%20300%201060%20212%201380%2060%201600%20120%27%20stroke%3D%27url%28%23c%29%27%20stroke-width%3D%277%27%2F%3E%3Cpath%20d%3D%27M-120%20820C220%20760%20420%20620%20660%20664S980%20800%201200%20700%201460%20540%201600%20580%27%20stroke%3D%27url%28%23a%29%27%20stroke-width%3D%278%27%2F%3E%3C%2Fg%3E%3Cg%20filter%3D%27url%28%23s%29%27%3E%3Cpath%20d%3D%27M-120%20640C180%20560%20300%20300%20560%20338S940%20520%201140%20392%201420%20150%201600%20220%27%20stroke%3D%27url%28%23a%29%27%20stroke-width%3D%271.6%27%2F%3E%3Cpath%20d%3D%27M-120%20300C140%20350%20280%20150%20520%20196S880%20300%201060%20212%201380%2060%201600%20120%27%20stroke%3D%27url%28%23c%29%27%20stroke-width%3D%271.3%27%2F%3E%3Cpath%20d%3D%27M-120%20820C220%20760%20420%20620%20660%20664S980%20800%201200%20700%201460%20540%201600%20580%27%20stroke%3D%27url%28%23a%29%27%20stroke-width%3D%271.4%27%2F%3E%3C%2Fg%3E%3Cg%20filter%3D%27url%28%23b%29%27%20opacity%3D%27.55%27%3E%3Cpath%20d%3D%27M400%20330C470%20420%20520%20470%20640%20520S820%20590%20900%20660%27%20stroke%3D%27url%28%23a%29%27%20stroke-width%3D%275%27%2F%3E%3Cpath%20d%3D%27M1040%20400C980%20470%20940%20560%20860%20600%27%20stroke%3D%27url%28%23c%29%27%20stroke-width%3D%274%27%2F%3E%3C%2Fg%3E%3C%2Fg%3E%3C%2Fsvg%3E"
)
