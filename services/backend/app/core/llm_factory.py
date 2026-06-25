"""
LLM 工厂 — 按 Agent 可切换 Provider，含三级熔断
"""

import os
import hashlib
import json
from typing import Optional, List
from loguru import logger
from langchain_openai import ChatOpenAI
from langchain_core.messages import BaseMessage
from langchain_core.language_models import BaseChatModel

from app.core.circuit_breaker import CircuitBreaker
from app.core.config import settings

# Provider 配置: 优先级数字越小越优先
PROVIDER_CONFIGS = {
    "deepseek": {
        "model": "deepseek-chat",
        "base_url": os.getenv("DEEPSEEK_BASE_URL", settings.DEEPSEEK_BASE_URL),
        "api_key": os.getenv("DEEPSEEK_API_KEY", settings.DEEPSEEK_API_KEY),
        "priority": 0,
    },
    "qwen": {
        "model": "qwen-max",
        "base_url": os.getenv("QWEN_BASE_URL", settings.QWEN_BASE_URL),
        "api_key": os.getenv("QWEN_API_KEY", settings.QWEN_API_KEY),
        "priority": 1,
    },
    "fallback": {
        "model": "glm-4",
        "base_url": os.getenv("FALLBACK_BASE_URL", settings.FALLBACK_BASE_URL),
        "api_key": os.getenv("FALLBACK_API_KEY", settings.FALLBACK_API_KEY),
        "priority": 2,
    },
}


class LLMFactory:
    """LLM 工厂，管理多 Provider 的调用与熔断"""

    def __init__(self):
        self.breakers: dict[str, CircuitBreaker] = {}
        self.clients: dict[str, BaseChatModel] = {}
        self._init_clients()

    def _init_clients(self):
        """初始化所有可用的 LLM 客户端"""
        for name, cfg in PROVIDER_CONFIGS.items():
            self.breakers[name] = CircuitBreaker(
                name=name,
                failure_threshold=settings.CB_FAILURE_THRESHOLD,
                recovery_timeout=settings.CB_RECOVERY_TIMEOUT,
            )
            if cfg.get("api_key"):
                self.clients[name] = ChatOpenAI(
                    model=cfg["model"],
                    base_url=cfg["base_url"],
                    api_key=cfg["api_key"],
                    temperature=0.1,  # 招聘场景需要稳定输出
                )
                logger.info(f"✅ LLM Provider [{name}]: {cfg['model']} @ {cfg['base_url']}")
            else:
                logger.warning(f"⚠️ LLM Provider [{name}] 未配置 API Key，跳过")

    async def invoke(
        self,
        messages: List[BaseMessage],
        preferred_provider: Optional[str] = None,
        **kwargs,
    ) -> BaseMessage:
        """按优先级调用 LLM，自动熔断切换

        Args:
            messages: 消息列表
            preferred_provider: 指定优先 Provider（可选），不指定则按默认优先级
        """
        # 构建优先级排序列表
        providers = list(PROVIDER_CONFIGS.items())
        providers.sort(key=lambda x: x[1]["priority"])

        # 如果指定了 preferred，将其提到最前
        if preferred_provider and preferred_provider in PROVIDER_CONFIGS:
            providers = [
                (preferred_provider, PROVIDER_CONFIGS[preferred_provider])
            ] + [p for p in providers if p[0] != preferred_provider]

        last_error = None
        for name, cfg in providers:
            if name not in self.clients:
                continue

            breaker = self.breakers[name]
            if not breaker.is_available():
                logger.debug(f"⏭️ 跳过 [{name}]: 熔断器状态={breaker.state.value}")
                continue

            try:
                result = await self.clients[name].ainvoke(messages, **kwargs)
                breaker.record_success()
                return result
            except Exception as e:
                logger.error(f"❌ LLM [{name}] 调用失败: {e}")
                breaker.record_failure()
                last_error = e
                continue

        raise RuntimeError(f"所有 LLM Provider 不可用，最后错误: {last_error}")

    def get_client(self, name: str) -> Optional[BaseChatModel]:
        """获取指定 Provider 的客户端"""
        return self.clients.get(name)

    def get_breakers_status(self) -> dict:
        """获取所有熔断器状态"""
        return {name: b.status for name, b in self.breakers.items()}


# 全局单例
_llm_factory: Optional[LLMFactory] = None


def get_llm_factory() -> LLMFactory:
    """获取 LLM Factory 单例"""
    global _llm_factory
    if _llm_factory is None:
        _llm_factory = LLMFactory()
    return _llm_factory


def make_cache_key(agent_name: str, prompt: str) -> str:
    """生成 LLM 缓存 Key"""
    content = f"{agent_name}:{prompt}"
    return hashlib.sha256(content.encode()).hexdigest()[:16]
