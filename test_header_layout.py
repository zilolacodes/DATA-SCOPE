import sys
sys.stdout.reconfigure(encoding='utf-8')
from streamlit.testing.v1 import AppTest

code = """
import streamlit as st

col1, col2 = st.columns([1.1, 1.4], vertical_alignment='center')
with col1:
    st.markdown('<div class="brand">DATA-SCOPE</div>', unsafe_allow_html=True)
with col2:
    app_mode = st.radio('Application Mode:', ['🔍 Single Dataset Explorer', '⚖️ Compare Datasets (BEFORE vs AFTER)'], horizontal=True, label_visibility='collapsed')

st.write('Mode selected:', app_mode)
"""

at = AppTest.from_string(code)
at.run()
print('Radio 0 label:', at.radio[0].label)
print('Radio 0 value:', at.radio[0].value)
at.radio[0].set_value('⚖️ Compare Datasets (BEFORE vs AFTER)')
at.run()
print('Radio 0 value after set:', at.radio[0].value)
