"""
多语言切换
"""

import streamlit as st

LANG = {
    "zh-CN": {
        "login": "登录",
        "logout": "退出登录",
        "username": "用户名",
        "password": "密码",
    },
    "en-US": {
        "login": "Login",
        "logout": "Logout",
        "username": "Username",
        "password": "Password",
    },
}


def t(key: str) -> str:
    """获取当前语言的文本"""
    lang = st.session_state.get("language", "zh-CN")
    return LANG.get(lang, LANG["zh-CN"]).get(key, key)


def language_selector():
    """语言选择器"""
    lang = st.selectbox("🌐 语言", ["zh-CN", "en-US"],
                        index=0 if st.session_state.get("language") == "zh-CN" else 1)
    if lang != st.session_state.get("language"):
        st.session_state["language"] = lang
        st.rerun()
