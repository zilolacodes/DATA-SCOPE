"""
Data-Scope Session State Management
Centralized constants for Streamlit session_state keys and initialization helpers.
"""

import streamlit as st

# Session State Keys
KEY_APP_THEME = "app_theme"

# Widget Keys
KEY_GLOBAL_THEME_SELECTOR = "global_theme_selector"
KEY_SIDEBAR_DELIM_RADIO = "sidebar_delim_radio"
KEY_SIDEBAR_DECIMAL_SEP = "sidebar_decimal_sep"
KEY_SINGLE_SIDEBAR_UPLOADER = "single_sidebar_uploader"
KEY_SINGLE_DELIM_RADIO = "single_delim_radio"
KEY_SINGLE_DECIMAL_SEP = "single_decimal_sep"
KEY_SINGLE_MAIN_UPLOADER = "single_main_uploader"
KEY_SINGLE_FILTER_SPACE_ONLY = "single_filter_space_only"
KEY_SINGLE_FILTER_DUPLICATES = "single_filter_duplicates"
KEY_SINGLE_NUM_INSPECT_COL = "single_num_inspect_col"
KEY_SINGLE_CAT_SEL = "single_cat_sel"
KEY_SINGLE_CAT_NUM_SEL = "single_cat_num_sel"
KEY_COMPARE_BEFORE_FILE = "compare_before_file"
KEY_COMPARE_AFTER_FILE = "compare_after_file"
KEY_COMPARE_DELIM_RADIO = "compare_delim_radio"
KEY_COMPARE_ID_COL = "compare_id_col"
KEY_COMPARE_STATUS_FILTER = "compare_status_filter"
KEY_COMPARE_GATE_MODE = "compare_gate_mode"


def init_state() -> None:
    """Initialize essential session state keys on application launch."""
    if KEY_APP_THEME not in st.session_state:
        st.session_state[KEY_APP_THEME] = "light"
