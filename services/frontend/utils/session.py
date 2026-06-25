"""
Session 状态管理
"""

import streamlit as st


def init_session():
    """初始化 Session 默认值"""
    defaults = {
        "access_token": None,
        "user_id": None,
        "username": None,
        "role": None,
        "department": None,
        "language": "zh-CN",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def is_logged_in() -> bool:
    """检查是否已登录"""
    return st.session_state.get("access_token") is not None


def get_token() -> str:
    """获取当前 JWT Token"""
    return st.session_state.get("access_token", "")
