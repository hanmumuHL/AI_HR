"""
前端页面入口守卫
配合后端 RBAC 做体验层权限控制
"""

import streamlit as st

# 角色-页面映射: 对应 RBAC 权限矩阵
ROLE_PAGE_ACCESS = {
    "HR": ["dashboard", "resume", "matching", "interview", "report", "communication"],
    "LEADER": ["dashboard", "report"],
    "ADMIN": ["dashboard", "resume", "matching", "interview", "report", "communication", "admin"],
}


def check_page_access(page: str) -> bool:
    """检查当前用户是否有权限访问指定页面

    在后端强制校验之上，前端做 UI 层过滤
    """
    role = st.session_state.get("role", "")
    allowed = ROLE_PAGE_ACCESS.get(role, [])
    return page in allowed


def require_page_access(page: str):
    """页面入口守卫：无权限时显示错误并停止渲染"""
    if not check_page_access(page):
        st.error(f"⛔ 权限不足：当前角色 [{st.session_state.get('role')}] 无法访问此页面")
        st.stop()
