"""
Data-Scope Shared UI Components
Reusable presentation widgets: section banners, upload cards, metadata pills, empty states, and cards.
"""

import hashlib
from typing import Any, Dict, Optional
import pandas as pd
import streamlit as st
from styles.theme import ICONS


def render_section_banner(title: str, icon_svg: str, pill_text: str) -> None:
    """Section title with its icon and an optional short tag."""
    st.markdown(f"""
    <div class="datascope-section-banner">
        <span class="datascope-section-title">
            <span class="datascope-banner-icon">
                {icon_svg}
            </span>
            {title}
        </span>
        {f'<span class="datascope-section-pill">{pill_text}</span>' if pill_text else ""}
    </div>
    """, unsafe_allow_html=True)


def render_file_meta_pills(
    filename: str,
    encoding: Optional[str],
    file_bytes: bytes,
    df: pd.DataFrame,
    delimiter: str,
    auto_detected: bool = False
) -> None:
    """One row of file facts: name, encoding, size, delimiter, rows, columns."""
    file_mb = len(file_bytes) / (1024 * 1024)
    enc_label = {"parquet": "PARQUET FILE", "excel": "EXCEL FILE"}.get(encoding, (encoding or "UNKNOWN").upper())
    if encoding in ("parquet", "excel"):
        delim_disp = "not applicable"
    elif delimiter == "\t":
        delim_disp = r"\t (Tab)"
    elif delimiter == ";":
        delim_disp = "; (Semicolon)"
    elif delimiter == ",":
        delim_disp = ", (Comma)"
    else:
        delim_disp = f"'{delimiter}'"

    if auto_detected and encoding not in ("parquet", "excel"):
        delim_disp += " · detected"

    st.markdown(f"""
    <div class="datascope-meta-pill-container">
        <div class="datascope-meta-pill"><span class="datascope-meta-pill-tag">FILE</span><strong>{filename}</strong></div>
        <div class="datascope-meta-pill"><span class="datascope-meta-pill-tag">ENCODING</span><strong>{enc_label}</strong></div>
        <div class="datascope-meta-pill"><span class="datascope-meta-pill-tag">SIZE</span><strong>{file_mb:.2f} MB</strong></div>
        <div class="datascope-meta-pill"><span class="datascope-meta-pill-tag">DELIMITER</span><strong>{delim_disp}</strong></div>
        <div class="datascope-meta-pill"><span class="datascope-meta-pill-tag">ROWS</span><strong>{len(df):,}</strong></div>
        <div class="datascope-meta-pill"><span class="datascope-meta-pill-tag">COLS</span><strong>{len(df.columns):,}</strong></div>
    </div>
    """, unsafe_allow_html=True)


def render_empty_state(message: str) -> None:
    """Render an informational callout for empty dataset states."""
    st.markdown(f"""
    <div class="datascope-empty-state-box">
        <div class="datascope-empty-state-icon">
            {ICONS['explorer']}
        </div>
        <div class="datascope-empty-state-title">
            Nothing loaded yet
        </div>
        <div class="datascope-empty-state-desc">
            {message}
        </div>
    </div>
    """, unsafe_allow_html=True)


def render_privacy_popover() -> None:
    """What happens to the user's file, stated plainly."""
    with st.popover("Privacy", width="stretch"):
        st.markdown(f"""
        #### {ICONS['shield_lock']} Your data stays here
        - **Processed on this computer.** Files are read into memory by the app running on your machine. Nothing is uploaded, and the app makes no network requests with your data.
        - **Your file is never changed.** Every value is read as text exactly as written (leading zeros kept). Suggested fixes are code for you to run; the app never edits the file.
        - **File size.** CSV, Parquet or Excel files up to 200 MB.
        - **Empty means empty.** A cell counts as empty when it holds nothing or only spaces. "0", "NA" and "null" are kept as values; "NA" and "null" are reported as placeholders.
        """)
        st.caption("Theme: the Theme button in the header, or ⋮ menu → Light / Dark / System.")


# Maps a delimiter to the option label shown in the delimiter controls.
# A pipe has no dedicated option; Auto-detect resolves it.
OPTION_FOR_DELIMITER = {",": "Comma", ";": "Semicolon", "\t": "Tab", "|": "Auto"}
PLURAL_NAMES = {",": "commas", ";": "semicolons", "\t": "tabs", "|": "pipes"}


def file_token(file_bytes: bytes) -> str:
    """A short, stable identity for an uploaded file (used to remember choices)."""
    return hashlib.sha1(file_bytes[:65536] + str(len(file_bytes)).encode()).hexdigest()[:12]


def render_delimiter_fix(
    suggestion: Dict[str, Any],
    used_delimiter: str,
    state_key: str,
    token: str,
    file_label: str = "This file",
) -> None:
    """
    Explain a wrong-delimiter read and offer a one-click fix.

    Stops the script after rendering, so no analysis is drawn from a file that
    collapsed into a single column - unless the user explicitly chooses to keep
    it that way, which is remembered for this file.
    """
    keep_key = f"keep_single_column::{state_key}::{token}"
    if st.session_state.get(keep_key):
        return

    target = OPTION_FOR_DELIMITER.get(suggestion["delimiter"], "Auto")
    used_name = PLURAL_NAMES.get(used_delimiter, repr(used_delimiter))
    action = "Read as comma-separated" if target == "Comma" else (
        f"Read as {suggestion['name']}-separated" if target != "Auto" else "Detect automatically")

    def _apply() -> None:
        st.session_state[state_key] = target

    def _keep() -> None:
        st.session_state[keep_key] = True

    with st.container(key=f"delimiter_fix_{state_key}"):
        st.markdown(f"""
        <div class="datascope-card-header">
            <div class="datascope-card-badge">CHECK · DELIMITER</div>
            <div class="datascope-card-title">{file_label} looks {suggestion['name']}-separated</div>
            <div class="datascope-card-subtitle">It was read with {used_name}, so every row landed in a single column
            instead of {suggestion['columns']} columns. Nothing in your file has been changed.</div>
        </div>
        """, unsafe_allow_html=True)
        c1, c2, _ = st.columns([1.4, 1.2, 3], vertical_alignment="center")
        with c1:
            st.button(action, type="primary", on_click=_apply,
                      key=f"apply_delimiter_{state_key}_{token}", width="stretch")
        with c2:
            st.button("Keep one column", on_click=_keep,
                      key=f"keep_delimiter_{state_key}_{token}", width="stretch")
    st.stop()


class DemoFile:
    """Mock file object for pre-loaded sample datasets."""

    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data
        self.size = len(data)

    def getvalue(self) -> bytes:
        return self._data

