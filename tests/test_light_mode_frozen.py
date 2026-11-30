"""
Light mode is frozen.

tests/golden/light_theme.css is a byte-exact snapshot of the light stylesheet.
Any change to the light theme — deliberate or leaked in from dark-mode work —
fails the first test here with a diff.

If this test fails while you are working on DARK mode, you have leaked into
light mode. Revert that change. Do NOT regenerate the golden file to make the
test pass: that silently removes the protection this file exists to provide.

Regenerating is correct only when light mode is being changed on purpose, in
which case regenerate it in the same commit and say why:

    python -c "import sys; sys.path.insert(0,'.'); \
from styles.theme import get_theme_css; \
open('tests/golden/light_theme.css','w',encoding='utf-8').write(get_theme_css('light'))"
"""

import difflib
import re
from pathlib import Path

from styles.theme import get_theme_css
from styles.tokens.dark_tokens import DARK_PALETTE, DARK_TOKENS

GOLDEN = Path(__file__).parent / "golden" / "light_theme.css"

CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
COLOR = re.compile(r"#[0-9A-Fa-f]{3,8}\b|rgba?\([^)]*\)|hsla?\([^)]*\)")


def is_neutral(color: str) -> bool:
    """Pure black/white at any opacity carries no theme identity."""
    c = color.strip().lower().replace(" ", "")
    if c in {"transparent", "#fff", "#ffffff", "#000", "#000000"}:
        return True
    m = re.fullmatch(r"rgba?\((\d+),(\d+),(\d+)(?:,([\d.]+))?\)", c)
    if m:
        return tuple(int(m.group(i)) for i in (1, 2, 3)) in {(0, 0, 0), (255, 255, 255)}
    return False


def test_light_css_matches_golden_byte_for_byte():
    assert GOLDEN.exists(), f"golden snapshot missing: {GOLDEN}"
    expected = GOLDEN.read_text(encoding="utf-8")
    actual = get_theme_css("light")

    if expected != actual:
        diff = list(
            difflib.unified_diff(
                expected.splitlines(),
                actual.splitlines(),
                fromfile="golden/light_theme.css",
                tofile="get_theme_css('light')",
                lineterm="",
                n=1,
            )
        )
        shown = "\n".join(diff[:40])
        raise AssertionError(
            "LIGHT MODE CHANGED.\n"
            "If you are working on dark mode, this is a leak: revert it.\n"
            "Do not regenerate the golden file to clear this failure.\n\n"
            f"{len(expected)} chars expected, {len(actual)} actual. "
            f"First differences:\n{shown}"
        )


def test_light_css_contains_no_dark_palette_value():
    light = CSS_COMMENT.sub(" ", get_theme_css("light"))
    present = {m.strip().lower().replace(" ", "") for m in COLOR.findall(light)}

    dark_values: set[str] = set()
    for palette in (DARK_PALETTE, DARK_TOKENS):
        for value in palette.values():
            dark_values.update(
                m.strip().lower().replace(" ", "") for m in COLOR.findall(str(value))
            )
    dark_values = {c for c in dark_values if not is_neutral(c)}

    leaked = dark_values & present
    assert not leaked, f"dark-theme colour(s) found in the light stylesheet: {sorted(leaked)}"
