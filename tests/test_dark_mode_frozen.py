"""
Dark mode is frozen too.

tests/golden/dark_theme.css is a byte-exact snapshot of the dark stylesheet.
Together with tests/test_light_mode_frozen.py this makes the isolation
symmetric: an edit meant for one theme that changes the other fails here.

If this fails while you are working on LIGHT mode, you have leaked into dark
mode: revert that change. Do NOT regenerate the golden file to clear it.
Regenerate only when dark mode is being changed on purpose, in the same commit:

    python -c "import sys; sys.path.insert(0,'.'); \
from styles.theme import get_theme_css; \
open('tests/golden/dark_theme.css','w',encoding='utf-8').write(get_theme_css('dark'))"
"""

import difflib
from pathlib import Path

from styles.theme import get_theme_css

GOLDEN = Path(__file__).parent / "golden" / "dark_theme.css"


def test_dark_css_matches_golden_byte_for_byte():
    assert GOLDEN.exists(), f"golden snapshot missing: {GOLDEN}"
    expected = GOLDEN.read_text(encoding="utf-8")
    actual = get_theme_css("dark")
    if expected != actual:
        diff = "\n".join(list(difflib.unified_diff(
            expected.splitlines(), actual.splitlines(),
            fromfile="golden/dark_theme.css", tofile="get_theme_css('dark')",
            lineterm="", n=1))[:40])
        raise AssertionError(
            "DARK MODE CHANGED.\n"
            "If you are working on light mode, this is a leak: revert it.\n"
            "Do not regenerate the golden file to clear this failure.\n\n" + diff
        )
