"""面试管理 — 仅 HR (双轮: 在线答题 + 线下面试)"""

import streamlit as st
from utils.permissions import require_page_access

require_page_access("interview")

st.title("💬 面试管理")

tab1, tab2 = st.tabs(["📝 第一轮：在线答题", "🎤 第二轮：线下面试"])

with tab1:
    st.info("Phase 3 开发中 — AI 生成面试题 + 候选人临时链接在线作答")
with tab2:
    st.info("Phase 3 开发中 — AI Gap分析出题 + HR 录入答案评估")
