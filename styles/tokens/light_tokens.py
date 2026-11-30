"""
Light Theme Design Tokens (Isolated).
Contains all visual tokens for the Light Theme: colors, surfaces, shadows,
gradients, borders, and button palettes.
"""

from typing import Dict, Any

LIGHT_TOKENS: Dict[str, Any] = {
    # Palettes
    "bg_main": "#FAF8F5",
    "surface_card": "#FFFFFF",
    "surface_sec": "#F5F2EB",
    "surface_subtle": "#EFECE6",
    "surface_recessed": "#F4F1EA",
    "surface_elevated": "#FFFFFF",
    
    # Typography colors
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "text_contrast": "#0F172A",
    
    # Brand & accents
    "accent_primary": "#4F46E5",
    "accent_hover": "#4338CA",
    "accent_glow": "rgba(79, 70, 229, 0.18)",
    "accent_subtle": "rgba(79, 70, 229, 0.08)",
    "accent_border": "rgba(79, 70, 229, 0.14)",
    
    # Status
    "success": "#15803D",
    "success_bg": "#F0FDF4",
    "success_border": "rgba(22, 163, 74, 0.25)",
    "warning": "#B45309",
    "error": "#B91C1C",
    
    # Borders
    "border_subtle": "rgba(15, 23, 42, 0.06)",
    "border_medium": "rgba(79, 70, 229, 0.14)",
    "border_card": "rgba(79, 70, 229, 0.14)",
    "border_top_highlight": "rgba(255, 255, 255, 0.95)",
    
    # Elevation & Shadows
    "shadow_sm": "0 1px 3px rgba(15, 23, 42, 0.04)",
    "shadow_md": "0 8px 24px -6px rgba(40, 35, 70, 0.06)",
    "shadow_lg": "0 16px 45px -12px rgba(40, 35, 70, 0.08)",
    "shadow_hero": "0 24px 60px -15px rgba(50, 45, 75, 0.08)",
    "shadow_inset": "inset 0 1px 1px #FFFFFF",
    "shadow_recessed": "inset 0 2px 5px rgba(0, 0, 0, 0.07)",
    
    # Primary Button
    "btn_primary_bg": "linear-gradient(180deg, #4338CA 0%, #312E81 100%)",
    "btn_primary_text": "#FFFFFF",
    "btn_primary_shadow": "inset 0 1.5px 1.5px rgba(255, 255, 255, 0.35), 0 8px 22px -3px rgba(49, 46, 129, 0.35)",
    
    # Secondary Button
    "btn_sec_bg": "linear-gradient(180deg, #FFFFFF 0%, #F5F3EF 100%)",
    "btn_sec_text": "#1E1B4B",
    "btn_sec_border": "rgba(79, 70, 229, 0.18)",
    "btn_sec_shadow": "inset 0 1.5px 1.5px #FFFFFF, 0 6px 18px -2px rgba(40, 35, 70, 0.08)",
    
    # Ingestion Dropzone & Segmented
    "track_bg": "#EFECE6",
    "segment_active_bg": "linear-gradient(180deg, #FFFFFF 0%, #FAF8F5 100%)",
    "dropzone_bg": "#F4F1EA",
    "dropzone_border": "1.5px dashed rgba(79, 70, 229, 0.30)",
}


# ---------------------------------------------------------------------------
# LIGHT_PALETTE: the light theme's own colour source.
# Previously THEMES["light"] inside styles/themes/generator.py.
# FROZEN: locked by tests/golden/light_theme.css. Do not edit as part of
# dark-mode work. styles/themes/dark.py must never import this module.
# ---------------------------------------------------------------------------
LIGHT_PALETTE: Dict[str, str] = {
    "hi": "#FFFFFF", "lo": "#E2DDD2", "surface": "#FAF8F5", "text": "#0F172A",
    "text_muted": "#334155", "accent": "#4F46E5", "btn_primary_text": "#FFFFFF",
    "banner_bg": "linear-gradient(135deg, rgba(255, 255, 255, 0.95) 0%, rgba(248, 246, 241, 0.98) 100%)",
    "banner_text": "#0F172A",
    "banner_pill_bg": "rgba(79, 70, 229, 0.10)", "banner_pill_text": "#312E81",
    "bg_canvas": "#FAF8F5", "surface_card": "#FFFFFF", "surface_elevated": "#F5F2EB",
    "surface_subtle": "#EFECE6", "text_primary": "#0F172A", "text_secondary": "#312E81",
    "brand_teal": "#312E81", "delta_positive": "#14532D", "delta_negative": "#991B1B",
    "delta_neutral": "#334155", "primary_btn_bg": "#312E81", "primary_btn_text": "#FFFFFF",
}
