"""
登录组件
"""

import streamlit as st
import httpx
import os

from utils.session import init_session

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def render_login_page():
    """渲染登录页面"""
    st.title("🔍 AI-HR 智能招聘系统")

    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        st.markdown("---")
        username = st.text_input("用户名")
        password = st.text_input("密码", type="password")

        if st.button("登 录", type="primary", use_container_width=True):
            if not username or not password:
                st.error("请输入用户名和密码")
                return

            try:
                resp = httpx.post(
                    f"{BACKEND_URL}/api/auth/login",
                    json={"username": username, "password": password},
                    timeout=10,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    st.session_state["access_token"] = data["access_token"]
                    st.session_state["user_id"] = data["user_id"]
                    st.session_state["username"] = data["username"]
                    st.session_state["role"] = data["role"]
                    st.session_state["department"] = data.get("department", "")
                    st.rerun()
                else:
                    detail = resp.json().get("detail", "登录失败")
                    st.error(f"❌ {detail}")
            except httpx.ConnectError:
                st.error("❌ 无法连接到后端服务，请确认服务已启动")
            except Exception as e:
                st.error(f"❌ 登录异常: {e}")

        st.markdown("---")
        st.caption("默认账号: admin/admin123 | hr/hr123 | leader/leader123")
