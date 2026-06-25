"""报表中心 — HR + Leader"""

import streamlit as st
from utils.permissions import require_page_access

require_page_access("report")

st.title("📊 报表中心")
st.info("Phase 4 开发中 — 招聘漏斗/效率分析/质量报表")
