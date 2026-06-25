"""
统一 API 调用客户端，自动注入 JWT Token
"""

import os
import httpx
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")


def get_headers() -> dict:
    """获取带 JWT 的请求头"""
    token = st.session_state.get("access_token", "")
    return {"Authorization": f"Bearer {token}"} if token else {}


def api_get(path: str, **kwargs) -> httpx.Response:
    """GET 请求"""
    return httpx.get(
        f"{BACKEND_URL}{path}",
        headers=get_headers(),
        timeout=kwargs.pop("timeout", 30),
        **kwargs,
    )


def api_post(path: str, **kwargs) -> httpx.Response:
    """POST 请求"""
    return httpx.post(
        f"{BACKEND_URL}{path}",
        headers=get_headers(),
        timeout=kwargs.pop("timeout", 60),
        **kwargs,
    )


def api_upload(path: str, files: dict, **kwargs) -> httpx.Response:
    """文件上传"""
    return httpx.post(
        f"{BACKEND_URL}{path}",
        headers=get_headers(),
        files=files,
        timeout=kwargs.pop("timeout", 120),
        **kwargs,
    )
