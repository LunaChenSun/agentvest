"""
Agent 基类

所有 Agent 继承此类，统一接口和行为。
"""

import json
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Optional

from loguru import logger
from pydantic import BaseModel

from llm.fallback import get_llm_manager


class AgentResult(BaseModel):
    """Agent 输出基类"""
    agent_name: str
    timestamp: str
    success: bool
    data: dict
    error: Optional[str] = None


class BaseAgent(ABC):
    """Agent 基类"""

    def __init__(self, llm_provider: str = None):
        self.llm = get_llm_manager()
        self.llm_provider = llm_provider
        self._name = self.__class__.__name__

    @property
    def name(self) -> str:
        return self._name

    @abstractmethod
    async def run(self, context: dict) -> dict:
        """
        执行 Agent 逻辑

        Args:
            context: 上下文数据，包含上游 Agent 的输出

        Returns:
            Agent 输出 (字典)
        """

    async def execute(self, context: dict) -> AgentResult:
        """
        执行入口 (带错误处理)

        业务逻辑在 run() 中实现，此方法处理异常和日志。
        """
        logger.info(f"[{self._name}] 开始执行")
        start = datetime.now()

        try:
            data = await self.run(context)
            elapsed = (datetime.now() - start).total_seconds()
            logger.info(f"[{self._name}] 执行完成 ({elapsed:.1f}s)")

            return AgentResult(
                agent_name=self._name,
                timestamp=datetime.now().isoformat(),
                success=True,
                data=data,
            )
        except Exception as e:
            elapsed = (datetime.now() - start).total_seconds()
            logger.error(f"[{self._name}] 执行失败 ({elapsed:.1f}s): {e}")

            return AgentResult(
                agent_name=self._name,
                timestamp=datetime.now().isoformat(),
                success=False,
                data={},
                error=str(e),
            )

    async def call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = True,
        temperature: float = 0.3,
    ) -> dict | str:
        """
        调用 LLM

        Args:
            system_prompt: 系统提示词
            user_prompt: 用户消息
            json_mode: 是否要求 JSON 输出
            temperature: 温度

        Returns:
            JSON 模式返回 dict，否则返回 str
        """
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        if json_mode:
            return await self.llm.chat_json(
                messages,
                provider=self.llm_provider,
                temperature=temperature,
            )
        else:
            return await self.llm.chat(
                messages,
                provider=self.llm_provider,
                temperature=temperature,
            )

    def format_stock_info(self, code: str, name: str, data: dict) -> str:
        """格式化股票信息为文本"""
        parts = [f"{code} {name}"]
        if "close" in data:
            parts.append(f"收盘: {data['close']}")
        if "change_pct" in data:
            parts.append(f"涨跌: {data['change_pct']:.2f}%")
        if "volume" in data:
            parts.append(f"成交量: {data['volume']}")
        if "amount" in data:
            parts.append(f"成交额: {data['amount']}")
        return " | ".join(parts)
