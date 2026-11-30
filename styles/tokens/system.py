"""
System Design Tokens: Shared Layout, Geometry, Typography & Spacing Invariants.
These constants are identical across all themes. Visual tokens (colors, shadows,
surfaces, gradients) are strictly forbidden in this file.
"""

from typing import Dict

# Typography scale
FONT_FAMILY = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif'
MONO_FONT_FAMILY = 'ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace'

# Spacing invariants
SPACING = {
    "xs": "4px",
    "sm": "8px",
    "md": "16px",
    "lg": "24px",
    "xl": "32px",
    "xxl": "48px",
}

# Border radii invariants
RADII = {
    "pill": "9999px",
    "card_hero": "40px 16px 40px 24px",
    "card_lg": "28px 14px 28px 20px",
    "card_md": "20px",
    "card_sm": "14px",
    "btn": "999px",
}

# Motion invariants
TRANSITIONS = {
    "snappy": "all 0.2s cubic-bezier(0.16, 1, 0.3, 1)",
    "smooth": "all 0.3s ease",
}
