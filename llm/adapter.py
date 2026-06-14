"""
LLM 统一适配接口

所有 Agent 通过此模块调用 LLM，不直接依赖特定 SDK。
"""

import json
import re
from abc import ABC, abstractmethod
from typing import Optional

from loguru import logger


class LLMAdapter(ABC):
    """LLM 适配器基类"""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """供应商名称"""

    @property
    @abstractmethod
    def model_name(self) -> str:
        """模型名称"""

    @abstractmethod
    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        """
        基础对话

        Args:
            messages: [{"role": "system/user/assistant", "content": "..."}]
            temperature: 温度
            max_tokens: 最大输出 token

        Returns:
            模型回复文本
        """

    async def chat_json(
        self,
        messages: list[dict],
        temperature: float = 0.3,
        max_tokens: int = 4096,
    ) -> dict:
        """
        结构化 JSON 输出

        自动在 system prompt 中添加 JSON 格式要求，
        并解析返回的 JSON。
        """
        # 注入 JSON 格式要求
        json_instruction = (
            "\n\n请严格以 JSON 格式输出，不要包含任何其他文本、"
            "markdown 标记或代码块标记。直接输出 JSON 对象。"
        )

        enhanced_messages = []
        for msg in messages:
            if msg["role"] == "system":
                enhanced_messages.append({
                    "role": "system",
                    "content": msg["content"] + json_instruction,
                })
            else:
                enhanced_messages.append(msg)

        raw = await self.chat(enhanced_messages, temperature=temperature, max_tokens=max_tokens)
        return self._parse_json(raw)

    async def chat_with_retry(
        self,
        messages: list[dict],
        max_retries: int = 2,
        **kwargs,
    ) -> str:
        """带重试的对话"""
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                return await self.chat(messages, **kwargs)
            except Exception as e:
                last_error = e
                logger.warning(f"[{self.provider_name}] 第 {attempt+1} 次调用失败: {e}")
                if attempt < max_retries:
                    import asyncio
                    await asyncio.sleep(2 ** attempt)

        raise RuntimeError(
            f"[{self.provider_name}] 调用失败 (重试 {max_retries} 次): {last_error}"
        )

    async def chat_json_with_retry(
        self,
        messages: list[dict],
        max_retries: int = 2,
        **kwargs,
    ) -> dict:
        """带重试的 JSON 输出"""
        last_error = None
        for attempt in range(max_retries + 1):
            try:
                return await self.chat_json(messages, **kwargs)
            except Exception as e:
                last_error = e
                logger.warning(f"[{self.provider_name}] JSON 输出第 {attempt+1} 次失败: {e}")
                if attempt < max_retries:
                    import asyncio
                    await asyncio.sleep(2 ** attempt)

        raise RuntimeError(
            f"[{self.provider_name}] JSON 输出失败 (重试 {max_retries} 次): {last_error}"
        )

    @staticmethod
    def _parse_json(text: str) -> dict:
        """
        从文本中提取 JSON

        处理各种常见格式:
        - 纯 JSON
        - ```json ... ``` 代码块
        - 带有前后文字的 JSON
        """
        text = text.strip()

        # 尝试 1: 直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试 2: 提取 ```json ... ```
        match = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(1).strip())
            except json.JSONDecodeError:
                pass

        # 尝试 3: 提取第一个 { ... } 或 [ ... ]
        for pattern in [r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", r"\[.*?\]"]:
            match = re.search(pattern, text, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    continue

        # 尝试 4: 修复常见问题后重试
        cleaned = text
        # 移除尾部逗号
        cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
        # 单引号 → 双引号
        cleaned = cleaned.replace("'", '"')
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        raise ValueError(f"无法解析 JSON: {text[:200]}...")
