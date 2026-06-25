"""
AI-HR 智能招聘系统 — Streamlit 前端入口
"""

import streamlit as st

st.set_page_config(
    page_title="AI-HR 智能招聘系统",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ══════════════════════════════════════════════════════════
# 登录页
# ══════════════════════════════════════════════════════════

from utils.session import init_session, is_logged_in
from components.auth import render_login_page

init_session()

if not is_logged_in():
    render_login_page()
    st.stop()

# ══════════════════════════════════════════════════════════
# 已登录 → 侧边栏 + 页面路由
# ══════════════════════════════════════════════════════════

from utils.permissions import check_page_access

user_role = st.session_state.get("role", "")
user_name = st.session_state.get("username", "")
user_dept = st.session_state.get("department", "")

with st.sidebar:
    st.title("🔍 AI 招聘系统")
    st.caption(f"👤 {user_name} | {user_role} | {user_dept}")

    st.divider()

    # 根据角色动态显示导航
    if check_page_access("dashboard"):
        st.page_link("pages/01_📋_招聘看板.py", label="📋 招聘看板")
    if check_page_access("resume"):
        st.page_link("pages/02_📄_简历上传解析.py", label="📄 简历上传解析")
    if check_page_access("matching"):
        st.page_link("pages/03_🎯_智能匹配.py", label="🎯 智能匹配")
    if check_page_access("interview"):
        st.page_link("pages/04_💬_面试管理.py", label="💬 面试管理")
    if check_page_access("report"):
        st.page_link("pages/05_📊_报表中心.py", label="📊 报表中心")
    if check_page_access("admin"):
        st.page_link("pages/06_⚙️_系统管理.py", label="⚙️ 系统管理")

    st.divider()

    # 语言切换
    from utils.lang import language_selector
    language_selector()

    # 退出
    if st.button("🚪 退出登录"):
        st.session_state.clear()
        st.rerun()

# 默认显示看板页
st.title("📋 招聘看板")
st.info(f"欢迎回来，{user_name}！当前角色：{user_role}，部门：{user_dept}")
st.caption("Phase 1 开发中 — 请从侧边栏选择功能页面")
