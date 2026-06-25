"""
LangSmith 全链路监控配置
"""

import os
from loguru import logger


def setup_langsmith():
    """初始化 LangSmith 追踪"""
    api_key = os.getenv("LANGSMITH_API_KEY", "")
    if not api_key:
        logger.info("ℹ️ LangSmith 未配置 API Key，跳过初始化")
        return

    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = os.getenv("LANGSMITH_PROJECT", "recruitment-ai")
    os.environ["LANGCHAIN_ENDPOINT"] = "https://api.smith.langchain.com"
    os.environ["LANGCHAIN_API_KEY"] = api_key
    logger.info("✅ LangSmith 追踪已启用")
