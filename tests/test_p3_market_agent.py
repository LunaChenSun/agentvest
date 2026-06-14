"""
P3 Market Agent 测试

覆盖: Agent 基类、MarketAgent 逻辑、数据模型
"""

import pytest
import asyncio

from agents.base import BaseAgent, AgentResult
from agents.market_agent import (
    MarketAgent, MarketOverview, StockQuote,
    SectorInfo, MarketReport,
)


# ── Agent 基类测试 ──

class TestBaseAgent:
    """Agent 基类测试"""

    def test_agent_result_model(self):
        result = AgentResult(
            agent_name="TestAgent",
            timestamp="2026-06-02T10:00:00",
            success=True,
            data={"key": "value"},
        )
        assert result.agent_name == "TestAgent"
        assert result.success is True
        assert result.data["key"] == "value"

    def test_agent_result_with_error(self):
        result = AgentResult(
            agent_name="TestAgent",
            timestamp="2026-06-02T10:00:00",
            success=False,
            data={},
            error="something went wrong",
        )
        assert result.success is False
        assert result.error == "something went wrong"


# ── 数据模型测试 ──

class TestMarketModels:
    """市场数据模型测试"""

    def test_market_overview(self):
        overview = MarketOverview(
            sh_index=3200.5,
            sh_change_pct=1.2,
            total_volume=12000.5,
            up_count=3200,
            down_count=1800,
        )
        assert overview.sh_index == 3200.5
        assert overview.limit_up_count == 0  # 默认值

    def test_stock_quote(self):
        quote = StockQuote(
            stock_code="600519",
            stock_name="贵州茅台",
            price=1856.0,
            change_pct=1.23,
        )
        assert quote.stock_code == "600519"
        assert quote.technical == {}  # 默认空字典

    def test_sector_info(self):
        sector = SectorInfo(
            sector_name="白酒",
            change_pct=2.5,
            main_net_inflow=15000.0,
        )
        assert sector.sector_name == "白酒"

    def test_market_report(self):
        report = MarketReport(
            date="2026-06-02",
            overview=MarketOverview(),
            recommended_pool=["600519", "000858"],
        )
        assert report.date == "2026-06-02"
        assert len(report.recommended_pool) == 2

    def test_market_report_serialization(self):
        report = MarketReport(
            date="2026-06-02",
            overview=MarketOverview(sh_index=3200.0),
            hot_sectors=[{"sector_name": "AI", "change_pct": 3.0}],
            recommended_pool=["600519"],
        )
        data = report.model_dump()
        assert isinstance(data, dict)
        assert data["overview"]["sh_index"] == 3200.0
        assert len(data["hot_sectors"]) == 1


# ── MarketAgent 推荐逻辑测试 ──

class TestMarketAgentLogic:
    """MarketAgent 内部逻辑测试"""

    def test_select_recommended_scoring(self):
        agent = MarketAgent()

        candidates = [
            {
                "stock_code": "001",
                "technical": {
                    "trend": "上升",
                    "macd_signal": "金叉",
                    "rsi14": 50,
                    "volume_ratio": 2.0,
                },
                "turnover_rate": 5,
            },
            {
                "stock_code": "002",
                "technical": {
                    "trend": "下降",
                    "macd_signal": "空头",
                    "rsi14": 80,
                    "volume_ratio": 0.5,
                },
                "turnover_rate": 2,
            },
            {
                "stock_code": "003",
                "technical": {
                    "trend": "震荡",
                    "macd_signal": "多头",
                    "rsi14": 25,
                    "volume_ratio": 1.8,
                },
                "turnover_rate": 8,
            },
        ]

        result = agent._select_recommended(candidates, top_n=3)
        assert len(result) == 3
        # 001 应该得分最高 (上升+金叉+中性RSI+温和放量)
        assert result[0]["stock_code"] == "001"
        # 002 应该得分最低
        assert result[-1]["stock_code"] == "002"

    def test_parse_sectors_empty(self):
        agent = MarketAgent()
        import pandas as pd
        result = agent._parse_sectors(pd.DataFrame())
        assert result == []

    def test_parse_sectors_with_data(self):
        agent = MarketAgent()
        import pandas as pd
        df = pd.DataFrame([
            {"sector_name": "AI", "change_pct": 3.0, "main_net_inflow": 50000},
            {"sector_name": "白酒", "change_pct": -1.0, "main_net_inflow": -20000},
        ])
        result = agent._parse_sectors(df)
        assert len(result) == 2
        # 按资金流入排序
        assert result[0]["sector_name"] == "AI"
