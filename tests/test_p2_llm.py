"""
P2 LLM 适配层测试

覆盖: JSON 解析、适配器初始化、管理器逻辑
"""

import pytest

from llm.adapter import LLMAdapter
from llm.fallback import LLMManager


# ── JSON 解析测试 ──

class TestJSONParsing:
    """LLM 输出 JSON 解析测试"""

    def test_parse_pure_json(self):
        text = '{"sentiment": "positive", "score": 85}'
        result = LLMAdapter._parse_json(text)
        assert result["sentiment"] == "positive"
        assert result["score"] == 85

    def test_parse_json_with_markdown(self):
        text = '```json\n{"action": "BUY", "position": "20%"}\n```'
        result = LLMAdapter._parse_json(text)
        assert result["action"] == "BUY"

    def test_parse_json_with_text(self):
        text = '分析结果如下：\n{"risk_level": "medium"}\n以上是分析结果。'
        result = LLMAdapter._parse_json(text)
        assert result["risk_level"] == "medium"

    def test_parse_json_array(self):
        text = '[{"stock": "600519"}, {"stock": "000858"}]'
        result = LLMAdapter._parse_json(text)
        assert len(result) == 2

    def test_parse_json_with_trailing_comma(self):
        text = '{"a": 1, "b": 2,}'
        result = LLMAdapter._parse_json(text)
        assert result["a"] == 1

    def test_parse_json_nested(self):
        text = '{"votes": {"buy": 3, "sell": 1}, "reasons": ["r1", "r2"]}'
        result = LLMAdapter._parse_json(text)
        assert result["votes"]["buy"] == 3
        assert len(result["reasons"]) == 2

    def test_parse_json_failure(self):
        with pytest.raises(ValueError, match="无法解析 JSON"):
            LLMAdapter._parse_json("这不是 JSON 也没有任何结构")

    def test_parse_json_chinese(self):
        text = '{"reason": "北向资金持续流入", "factors": ["资金面", "技术面"]}'
        result = LLMAdapter._parse_json(text)
        assert "北向资金" in result["reason"]
        assert len(result["factors"]) == 2


# ── LLM Manager 测试 ──

class TestLLMManager:
    """LLM 管理器测试"""

    def test_default_provider(self):
        manager = LLMManager(default_provider="deepseek")
        adapter = manager.get_adapter()
        assert adapter.provider_name == "deepseek"

    def test_specific_provider(self):
        manager = LLMManager(default_provider="deepseek")
        adapter = manager.get_adapter("openai")
        assert adapter.provider_name == "openai"

    def test_fallback_on_failure(self):
        manager = LLMManager(default_provider="deepseek")
        manager.mark_failed("deepseek")
        # 应该降级到其他 provider
        adapter = manager.get_adapter()
        assert adapter.provider_name != "deepseek"

    def test_reset_failures(self):
        manager = LLMManager(default_provider="deepseek")
        manager.mark_failed("deepseek")
        manager.reset()
        adapter = manager.get_adapter()
        assert adapter.provider_name == "deepseek"

    def test_unsupported_provider(self):
        manager = LLMManager()
        with pytest.raises(ValueError, match="不支持"):
            manager.get_adapter("unsupported")

    def test_adapter_map_coverage(self):
        assert "openai" in LLMManager.ADAPTER_MAP
        assert "claude" in LLMManager.ADAPTER_MAP
        assert "deepseek" in LLMManager.ADAPTER_MAP
        assert "qwen" in LLMManager.ADAPTER_MAP
