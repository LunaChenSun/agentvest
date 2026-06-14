"""
LLM 降级策略管理器

自动选择可用模型，失败时切换备用模型。
"""

from typing import Optional

from loguru import logger

from llm.adapter import LLMAdapter
from llm.openai_adapter import OpenAIAdapter
from llm.claude_adapter import ClaudeAdapter
from llm.deepseek_adapter import DeepSeekAdapter
from llm.qwen_adapter import QwenAdapter


class LLMManager:
    """LLM 管理器：自动选择和降级"""

    ADAPTER_MAP = {
        "openai": OpenAIAdapter,
        "claude": ClaudeAdapter,
        "deepseek": DeepSeekAdapter,
        "qwen": QwenAdapter,
    }

    def __init__(self, default_provider: str = None):
        from backend.core.config import get_settings
        self.settings = get_settings()
        self.default_provider = default_provider or self.settings.DEFAULT_LLM
        self._adapters: dict[str, LLMAdapter] = {}
        self._failed_providers: set[str] = set()

    def _get_adapter(self, provider: str) -> LLMAdapter:
        """获取适配器实例 (懒加载)"""
        if provider not in self._adapters:
            if provider not in self.ADAPTER_MAP:
                raise ValueError(f"不支持的 LLM 供应商: {provider}")
            self._adapters[provider] = self.ADAPTER_MAP[provider]()
        return self._adapters[provider]

    def get_adapter(self, preferred: str = None) -> LLMAdapter:
        """
        获取可用的 LLM 适配器

        优先使用指定的 provider，不可用时自动降级。
        """
        preferred = preferred or self.default_provider

        # 优先使用指定的
        if preferred not in self._failed_providers:
            return self._get_adapter(preferred)

        # 降级顺序
        fallback_order = ["deepseek", "openai", "qwen", "claude"]
        for provider in fallback_order:
            if provider not in self._failed_providers:
                try:
                    adapter = self._get_adapter(provider)
                    logger.info(f"降级到 {provider}")
                    return adapter
                except Exception:
                    self._failed_providers.add(provider)
                    continue

        # 所有都失败，返回默认的 (让调用方处理错误)
        return self._get_adapter(preferred)

    def mark_failed(self, provider: str):
        """标记 provider 为失败"""
        self._failed_providers.add(provider)
        logger.warning(f"标记 {provider} 为不可用")

    def reset(self):
        """重置失败状态"""
        self._failed_providers.clear()

    async def chat(
        self,
        messages: list[dict],
        provider: str = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """自动降级的对话接口"""
        adapter = self.get_adapter(provider)
        try:
            return await adapter.chat_with_retry(
                messages, temperature=temperature, max_tokens=max_tokens
            )
        except Exception as e:
            self.mark_failed(adapter.provider_name)
            # 尝试备用
            backup = self.get_adapter()
            return await backup.chat_with_retry(
                messages, temperature=temperature, max_tokens=max_tokens
            )

    async def chat_json(
        self,
        messages: list[dict],
        provider: str = None,
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> dict:
        """自动降级的 JSON 输出"""
        adapter = self.get_adapter(provider)
        try:
            return await adapter.chat_json_with_retry(
                messages, temperature=temperature, max_tokens=max_tokens
            )
        except Exception as e:
            self.mark_failed(adapter.provider_name)
            backup = self.get_adapter()
            return await backup.chat_json_with_retry(
                messages, temperature=temperature, max_tokens=max_tokens
            )


# 全局单例
_llm_manager: Optional[LLMManager] = None


def get_llm_manager() -> LLMManager:
    global _llm_manager
    if _llm_manager is None:
        _llm_manager = LLMManager()
    return _llm_manager
