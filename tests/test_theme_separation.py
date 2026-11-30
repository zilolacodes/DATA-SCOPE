"""
Structural guarantee that the two themes cannot affect each other.

The original defect: styles/themes/generator.py held one THEMES dict with both
palettes in it, and both theme modules imported it, so retuning dark mode meant
editing an object light mode read. generator.py also held a complete unused
duplicate of both theme generators, so a redesign could land in dead code.

These tests fail if either arrangement comes back.
"""

import ast
import re
from pathlib import Path

import pytest

from styles.theme import get_theme_css
from styles.tokens.dark_tokens import DARK_PALETTE, DARK_TOKENS
from styles.tokens.light_tokens import LIGHT_PALETTE, LIGHT_TOKENS

STYLES = Path(__file__).parent.parent / "styles"
DARK_MODULE = STYLES / "themes" / "dark.py"
LIGHT_MODULE = STYLES / "themes" / "light.py"
GENERATOR = STYLES / "themes" / "generator.py"

CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
COLOR = re.compile(r"#[0-9A-Fa-f]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)")

# Legitimately shared by both themes: absolutes with no hue. Pure black and
# pure white at any opacity carry no theme identity (shadows, scrims, inset
# highlights), so they are excluded from leak comparisons.
_NEUTRAL_HEX = {"transparent", "#fff", "#ffffff", "#000", "#000000"}


def is_neutral(color: str) -> bool:
    c = color.strip().lower().replace(" ", "")
    if c in _NEUTRAL_HEX:
        return True
    m = re.fullmatch(r"rgba?\((\d+),(\d+),(\d+)(?:,([\d.]+))?\)", c)
    if m:
        r, g, b = (int(m.group(i)) for i in (1, 2, 3))
        return (r, g, b) in {(0, 0, 0), (255, 255, 255)}
    return False


def imported_modules(path: Path) -> set[str]:
    """Every module name this file imports."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
        elif isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
    return names


def colors_in(css: str) -> set[str]:
    """Colour literals in a stylesheet, ignoring anything inside CSS comments."""
    stripped = CSS_COMMENT.sub(" ", css)
    return {m.strip().lower().replace(" ", "") for m in COLOR.findall(stripped)}


def palette_values(palette: dict) -> set[str]:
    out: set[str] = set()
    for value in palette.values():
        out.update(m.strip().lower().replace(" ", "") for m in COLOR.findall(str(value)))
    return {c for c in out if not is_neutral(c)}


# ---------------------------------------------------------------------------
# Each theme module may only reach its own colour source.
# ---------------------------------------------------------------------------
def test_dark_module_never_imports_light_sources():
    imports = imported_modules(DARK_MODULE)
    for forbidden in ("styles.tokens.light_tokens", "styles.themes.light"):
        assert forbidden not in imports, (
            f"styles/themes/dark.py imports {forbidden}. A dark-mode edit could "
            "then reach light mode."
        )


def test_light_module_never_imports_dark_sources():
    imports = imported_modules(LIGHT_MODULE)
    for forbidden in ("styles.tokens.dark_tokens", "styles.themes.dark"):
        assert forbidden not in imports, (
            f"styles/themes/light.py imports {forbidden}. A light-mode edit could "
            "then reach dark mode."
        )


def test_neither_theme_imports_a_shared_palette():
    """generator.py is shared, so it must stay colour-free."""
    source = GENERATOR.read_text(encoding="utf-8")
    assigned = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Assign):
            assigned.update(t.id for t in node.targets if isinstance(t, ast.Name))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            assigned.add(node.target.id)
    assert "THEMES" not in assigned, (
        "styles/themes/generator.py defines THEMES again. Both theme modules "
        "import this file, so a palette here is shared state."
    )
    stripped = CSS_COMMENT.sub(" ", source)
    leftover = {c for c in colors_in(stripped) if not is_neutral(c)}
    assert not leftover, (
        f"generator.py carries colour values {sorted(leftover)}; it is imported "
        "by both themes and must hold only colour-free assets."
    )


# ---------------------------------------------------------------------------
# The duplicate generators must not come back.
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "dead_name",
    ["_get_dark_theme_css", "_get_light_theme_css", "get_theme_css", "inject_theme_css"],
)
def test_generator_defines_no_duplicate_theme_functions(dead_name):
    source = GENERATOR.read_text(encoding="utf-8")
    assert f"def {dead_name}" not in source, (
        f"styles/themes/generator.py defines {dead_name} again. That is a second "
        "copy of a live function; edits land in it and have no visible effect."
    )


def test_exactly_one_live_generator_per_theme():
    assert "def get_dark_theme_css" in DARK_MODULE.read_text(encoding="utf-8")
    assert "def get_light_theme_css" in LIGHT_MODULE.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# The rendered output is what the user actually sees.
# ---------------------------------------------------------------------------
def test_rendered_themes_share_no_colour():
    """Compare full colour sets, not a handful of signature values."""
    shared = {c for c in colors_in(get_theme_css("light")) & colors_in(get_theme_css("dark"))
              if not is_neutral(c)}
    assert not shared, f"colour(s) present in both rendered themes: {sorted(shared)}"


def test_light_css_carries_no_dark_palette_value():
    leaked = palette_values(DARK_PALETTE) & colors_in(get_theme_css("light"))
    assert not leaked, f"dark palette value(s) leaked into light mode: {sorted(leaked)}"


def test_dark_css_carries_no_light_palette_value():
    leaked = palette_values(LIGHT_PALETTE) & colors_in(get_theme_css("dark"))
    assert not leaked, f"light palette value(s) leaked into dark mode: {sorted(leaked)}"


def test_token_dicts_stay_disjoint():
    for name, light_side, dark_side in (
        ("palette", LIGHT_PALETTE, DARK_PALETTE),
        ("tokens", LIGHT_TOKENS, DARK_TOKENS),
    ):
        overlap = palette_values(light_side) & palette_values(dark_side)
        assert not overlap, f"light and dark {name} share colour(s): {sorted(overlap)}"
