"""
Tests for styles/theme.py and theme persistence.
Covers light/dark CSS token generation, session state theme switching,
and verification that floating stickers and decorative animations remain removed.
"""

from pathlib import Path
from styles.theme import THEMES, get_theme_css
from streamlit.testing.v1 import AppTest


def test_theme_css_generation():
    """Verify CSS generator produces verified token variables for both Light and Dark modes."""
    light_css = get_theme_css("light")
    dark_css = get_theme_css("dark")

    assert "#D3DED7" in light_css
    assert "#1F5A48" in light_css
    assert "#15241F" in dark_css
    assert "#8CCBAE" in dark_css


def test_theme_persistence_roundtrip():
    """Verify native theme detection and privacy popover theme instruction."""
    at = AppTest.from_file("../app.py", default_timeout=30)
    at.run()
    assert len(at.error) == 0

    # Privacy popover should guide user to native settings
    caption_texts = [c.value for c in at.caption]
    assert any("Theme: the Theme button in the header" in c for c in caption_texts)


def test_floating_stickers_and_animations_removed():
    """Verify floating stickers container, drift keyframes, and animations remain removed."""
    app_text = (Path(__file__).parent.parent / "app.py").read_text(encoding="utf-8")
    assert "floating-stickers-container" not in app_text
    assert "driftUp" not in app_text
    assert "floating-sticker" not in app_text


def srgb_to_linear(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(hex_str: str) -> float:
    hex_clean = hex_str.lstrip("#")
    r, g, b = [int(hex_clean[i:i + 2], 16) for i in (0, 2, 4)]
    return 0.2126 * srgb_to_linear(r) + 0.7152 * srgb_to_linear(g) + 0.0722 * srgb_to_linear(b)


def calculate_contrast_ratio(hex1: str, hex2: str) -> float:
    l1 = relative_luminance(hex1)
    l2 = relative_luminance(hex2)
    return (max(l1, l2) + 0.05) / (min(l1, l2) + 0.05)


def test_wcag_contrast_ratios_across_themes():
    """Verify WCAG AA contrast ratio (>= 4.5:1 normal text, >= 3:1 large/icons) for all theme pairs."""
    surfaces_to_test = ["bg_canvas", "surface_card", "surface_elevated", "surface_subtle"]
    texts_to_test = [
        "text_primary",
        "text_secondary",
        "text_muted",
        "brand_teal",
        "delta_positive",
        "delta_negative",
        "delta_neutral",
    ]

    for mode in ["light", "dark"]:
        theme = THEMES[mode]
        for s_key in surfaces_to_test:
            s_color = theme[s_key]
            for t_key in texts_to_test:
                t_color = theme[t_key]
                cr = calculate_contrast_ratio(s_color, t_color)
                # Normal text threshold is 4.5:1
                assert cr >= 4.5, (
                    f"WCAG failure in {mode} mode: {s_key} ({s_color}) vs {t_key} ({t_color}) "
                    f"has contrast {cr:.2f}:1, which is below 4.5:1."
                )

        # Primary button contrast test:
        # Known problem: white (#FFFFFF) on emerald #10B981 is 2.54:1 (fails).
        # Data-Scope switches button text on emerald to #0B1715 (7.21:1, passes).
        btn_bg = theme["primary_btn_bg"]
        btn_txt = theme["primary_btn_text"]
        btn_cr = calculate_contrast_ratio(btn_bg, btn_txt)
        assert btn_cr >= 4.5, f"Button contrast in {mode} mode below 4.5:1 ({btn_cr:.2f}:1)"


def test_svg_icons_accessibility_aria_hidden():
    """Verify all SVG outline icons have aria-hidden='true' to prevent screen reader noise."""
    from styles.theme import ICONS
    assert len(ICONS) >= 10
    for name, svg_html in ICONS.items():
        assert 'aria-hidden="true"' in svg_html, f"Icon '{name}' is missing aria-hidden='true'"


def test_prefers_reduced_motion_css_rule():
    """Verify prefers-reduced-motion media query disables animations and transitions."""
    for mode in ["light", "dark"]:
        css = get_theme_css(mode)
        assert "@media (prefers-reduced-motion: reduce)" in css
        assert "transition-duration: 0.01ms" in css
        assert "animation-duration: 0.01ms" in css



def test_theme_button_is_client_side_and_never_shows_the_menu():
    """The header button is handled in the browser (no rerun) and hides Streamlit's menu while it works."""
    from styles.theme import theme_button_html, THEME_BUTTON_CSS, runtime_loader_html
    html = theme_button_html()
    assert "data-ds-theme-btn" in html and "<script" not in html       # plain markup, survives st.html
    assert "html[data-ds-menu-hidden] [data-floating-ui-portal]" in THEME_BUTTON_CSS
    js = runtime_loader_html()
    assert "data-ds-theme-btn" in js and "data-ds-menu-hidden" in js and "location.reload" not in js


def test_config_keeps_theme_menu_and_sends_no_usage_stats():
    import tomllib
    cfg = tomllib.loads((Path(__file__).parent.parent / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert cfg["client"]["toolbarMode"] != "minimal"      # "minimal" removes the Light / Dark choice
    assert cfg["browser"]["gatherUsageStats"] is False    # the app promises no network traffic


def test_theme_button_renders_in_header():
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not at.exception
    assert any("data-ds-theme-btn" in str(getattr(h, "proto", "")) for h in at.get("html"))
