"""Qwen (通义千问) 适配器"""

from llm.adapter import LLMAdapter


class QwenAdapter(LLMAdapter):
    """阿里云通义千问适配器 (兼容 OpenAI 接口)"""

    def __init__(self, api_key: str = None, base_url: str = None, model: str = None):
        from backend.core.config import get_settings
        settings = get_settings()

        self._api_key = api_key or settings.QWEN_API_KEY
        self._base_url = base_url or settings.QWEN_BASE_URL
        self._model = model or settings.QWEN_MODEL
        self._client = None

    @property
    def provider_name(self) -> str:
        return "qwen"

    @property
    def model_name(self) -> str:
        return self._model

    def _get_client(self):
        if self._client is None:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(
                api_key=self._api_key,
                base_url=self._base_url,
            )
        return self._client

    async def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 4096,
    ) -> str:
        client = self._get_client()
        response = await client.chat.completions.create(
            model=self._model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content
