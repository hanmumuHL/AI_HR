"""系统管理 — 仅 Admin"""

import streamlit as st
from utils.permissions import require_page_access

require_page_access("admin")

st.title("⚙️ 系统管理")
st.info("用户管理 / 部门管理 / 权限配置 — 开发中")
