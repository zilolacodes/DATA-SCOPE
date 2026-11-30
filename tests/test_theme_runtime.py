"""
Guards for the browser runtime and for how the stylesheets reach the page.

st.html passes its content through DOMPurify, which deletes any <style> or
<script> whose text contains "<" followed by a letter or "/". A single such
sequence - even inside a CSS comment - silently removes the whole stylesheet
and leaves the app unstyled. These tests make that impossible to ship again.
"""

import ast
import shutil
import subprocess
from pathlib import Path

import pytest

from styles.theme import (
    DOMPURIFY_TRIGGER,
    THEME_ATTR,
    _runtime_bundle,
    get_theme_css,
    runtime_loader_html,
    sanitize_for_st_html,
    scope_css,
)

STYLES = Path(__file__).parent.parent / "styles"


def _injected_css() -> str:
    """The stylesheet exactly as inject_theme_css sends it to st.html."""
    css = "\n".join(
        (
            scope_css(get_theme_css("dark"), f'html[{THEME_ATTR}="dark"]'),
            scope_css(get_theme_css("light"), f'html[{THEME_ATTR}="light"]'),
            scope_css(get_theme_css("dark"), f"html:not([{THEME_ATTR}])"),
        )
    )
    return sanitize_for_st_html(css)


def test_injected_stylesheet_survives_dompurify():
    hits = DOMPURIFY_TRIGGER.findall(_injected_css())
    assert not hits, (
        f"injected CSS contains {hits[:3]}; DOMPurify would delete the whole "
        "stylesheet and the app would render unstyled"
    )


def test_runtime_script_survives_dompurify():
    html = runtime_loader_html()
    assert html.startswith("<script>") and html.endswith("</script>")
    body = html[len("<script>"):-len("</script>")]
    hits = DOMPURIFY_TRIGGER.findall(body)
    assert not hits, f"runtime script contains {hits[:3]}; DOMPurify would strip it"


def test_sanitizer_removes_comments_and_escapes_angle_brackets():
    assert sanitize_for_st_html("/* see <html> */a{b:c}") == "a{b:c}"
    assert "<" not in sanitize_for_st_html('a{content:"<b>"}')


def test_runtime_has_no_unfilled_placeholders():
    code, version = _runtime_bundle()
    assert "__ATTR__" not in code and "__VERSION__" not in code
    assert version in code and len(version) == 12


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_runtime_javascript_parses(tmp_path):
    code, _ = _runtime_bundle()
    loader = runtime_loader_html()[len("<script>"):-len("</script>")]
    for name, src in (("runtime.js", code), ("loader.js", loader)):
        f = tmp_path / name
        f.write_text(src, encoding="utf-8")
        result = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        assert result.returncode == 0, f"{name} has a syntax error:\n{result.stderr}"


def test_thunder_field_is_dark_only():
    """light.py must never reach the dark-only effects module."""
    tree = ast.parse((STYLES / "themes" / "light.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
        elif isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
    assert "styles.themes.dark_fx" not in imported


def test_thunder_field_gates_itself_on_dark_theme():
    from styles.themes.dark_fx import THUNDER_FIELD_JS

    # It only switches on for the dark theme, and hides + stops otherwise.
    assert 'theme === "dark"' in THUNDER_FIELD_JS
    assert 'canvas.style.display = "none"' in THUNDER_FIELD_JS
    assert "pointer-events:none" in THUNDER_FIELD_JS
    assert "prefers-reduced-motion" in THUNDER_FIELD_JS


def test_lab_lattice_is_light_only():
    """dark.py must never reach the light-only effects module."""
    tree = ast.parse((STYLES / "themes" / "dark.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
        elif isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
    assert "styles.themes.light_fx" not in imported


def test_lab_lattice_gates_itself_on_light_theme():
    from styles.themes.light_fx import LIGHT_FIELD_JS

    assert 'theme === "light"' in LIGHT_FIELD_JS
    assert 'canvas.style.display = "none"' in LIGHT_FIELD_JS
    assert "pointer-events:none" in LIGHT_FIELD_JS
    assert "prefers-reduced-motion" in LIGHT_FIELD_JS


def test_each_engine_has_its_own_canvas():
    from styles.themes.dark_fx import THUNDER_FIELD_JS
    from styles.themes.light_fx import LIGHT_FIELD_JS

    assert 'canvas.id = "ds-dark-field"' in THUNDER_FIELD_JS
    assert 'canvas.id = "ds-light-field"' in LIGHT_FIELD_JS
    assert "ds-light-field" not in THUNDER_FIELD_JS
    assert "ds-dark-field" not in LIGHT_FIELD_JS


def test_engine_grids_match_their_css_dot_grids():
    """The engines light dots at the same pitch the CSS draws them."""
    from styles.themes.dark_fx import DARK_GRID_PX
    from styles.themes.light_fx import LIGHT_GRID_PX

    dark_css, light_css = get_theme_css("dark"), get_theme_css("light")
    assert f"{DARK_GRID_PX}px {DARK_GRID_PX}px" in dark_css
    assert f"-{DARK_GRID_PX // 2}px -{DARK_GRID_PX // 2}px" in dark_css
    assert f"{LIGHT_GRID_PX}px {LIGHT_GRID_PX}px" in light_css
    assert f"-{LIGHT_GRID_PX // 2}px -{LIGHT_GRID_PX // 2}px" in light_css


def test_app_container_keeps_streamlit_positioning_in_light():
    """position:relative on .stApp collapsed the light app to zero height."""
    import re

    light = get_theme_css("light")
    for block in re.findall(r"\.stApp\s*\{([^}]*)\}", light):
        assert "position: relative" not in block, block
