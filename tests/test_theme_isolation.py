"""
Verification test ensuring Light Mode and Dark Mode are strictly isolated.
"""

from styles.tokens.light_tokens import LIGHT_TOKENS, LIGHT_PALETTE
from styles.tokens.dark_tokens import DARK_TOKENS, DARK_PALETTE
from styles.tokens.system import SPACING, RADII, FONT_FAMILY
from styles.theme import get_theme_css


def test_visual_tokens_strictly_disjoint():
    """Verify that Light and Dark modes share NO visual surface or background tokens."""
    # Backgrounds must be completely distinct
    assert LIGHT_TOKENS["bg_main"] != DARK_TOKENS["bg_main"]
    assert LIGHT_TOKENS["surface_card"] != DARK_TOKENS["surface_card"]
    assert LIGHT_TOKENS["accent_primary"] != DARK_TOKENS["accent_primary"]
    assert LIGHT_TOKENS["text_primary"] != DARK_TOKENS["text_primary"]
    assert LIGHT_TOKENS["shadow_hero"] != DARK_TOKENS["shadow_hero"]
    assert LIGHT_TOKENS["btn_primary_bg"] != DARK_TOKENS["btn_primary_bg"]


def test_theme_css_has_zero_leakage():
    """Verify that light and dark generated stylesheets have distinct color signatures."""
    light_css = get_theme_css("light")
    dark_css = get_theme_css("dark")

    # Signature colours are read from the live palettes rather than hard-coded,
    # so retuning a theme cannot leave this test asserting stale values.
    dark_bg = DARK_PALETTE["lo"]
    dark_accent = DARK_PALETTE["accent"]
    light_bg = LIGHT_PALETTE["surface"]
    light_accent = LIGHT_PALETTE["accent"]

    assert dark_bg in dark_css
    assert dark_bg not in light_css

    assert dark_accent in dark_css
    assert dark_accent not in light_css

    assert light_bg in light_css
    assert light_bg not in dark_css

    assert light_accent in light_css
    assert light_accent not in dark_css
