"""
Data-Scope Theme & Dark Mode Integration Test Suite
Verifies theme persistence, CSS variable generation, and non-destructive switching.
"""

import sys
sys.stdout.reconfigure(encoding="utf-8")
from streamlit.testing.v1 import AppTest
from styles.theme import THEMES, get_theme_css


def test_theme_system():
    print("=" * 80)
    print("TESTING THEME SYSTEM & DARK MODE PERSISTENCE")
    print("=" * 80)

    # 1. Verify CSS Generator
    light_css = get_theme_css("light")
    dark_css = get_theme_css("dark")

    assert "#DCE9E5" in light_css
    assert "#064E49" in light_css
    assert "#0B1715" in dark_css
    assert "#10B981" in dark_css
    print("[PASS] CSS generator produces verified token variables for both Light and Dark modes.")

    # 2. Test Streamlit AppTest Theme Switching
    at = AppTest.from_file("app.py", default_timeout=20)
    at.run()

    # Initial state should be light
    assert at.session_state["app_theme"] == "light"
    print("[PASS] Initial theme initialized to Light mode.")

    # Find global theme selector radio
    theme_radio = [r for r in at.radio if r.key == "global_theme_selector"][0]
    assert theme_radio.value == "Light"

    # Switch to Dark mode
    theme_radio.set_value("Dark")
    at.run()

    assert at.session_state["app_theme"] == "dark"
    print("[PASS] Theme selector successfully toggles session state to Dark mode.")

    # Upload dataset while in Dark mode and verify analysis proceeds uninterrupted
    with open("M3C4_BEFORE.csv", "rb") as f:
        data = f.read()

    main_fu = [fu for fu in at.file_uploader if fu.key == "single_main_uploader"][0]
    main_fu.upload("M3C4_BEFORE.csv", data)
    at.run()

    metrics = {m.label: m.value for m in at.metric}
    assert metrics.get("Total Rows") == "6"
    assert at.session_state["app_theme"] == "dark"
    print("[PASS] Uploaded dataset persists and metrics render accurately in Dark mode.")

    # Switch back to Light mode and verify data is still preserved
    theme_radio_2 = [r for r in at.radio if r.key == "global_theme_selector"][0]
    theme_radio_2.set_value("Light")
    at.run()

    assert at.session_state["app_theme"] == "light"
    metrics_light = {m.label: m.value for m in at.metric}
    assert metrics_light.get("Total Rows") == "6"
    print("[PASS] Seamless round-trip theme switching without resetting data.")

    print("\nALL THEME & DARK MODE TESTS PASSED!")
    return True


if __name__ == "__main__":
    success = test_theme_system()
    sys.exit(0 if success else 1)
