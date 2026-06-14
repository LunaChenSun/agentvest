"""
P0 基础模块测试

覆盖: 配置管理、数据库 CRUD
"""

import json
import os
import pytest


# ── 配置测试 ──

class TestConfig:
    """配置管理测试"""

    def test_settings_loads_defaults(self, settings):
        assert settings.APP_NAME == "AgentVest"
        assert settings.INITIAL_CAPITAL == 500000.0
        assert settings.DEFAULT_LLM == "deepseek"

    def test_db_url_format(self, settings):
        assert settings.db_url.startswith("sqlite:///")

    def test_data_sources_property(self, settings):
        sources = settings.data_sources
        assert isinstance(sources, list)
        assert "tushare" in sources

    def test_position_limits(self, settings):
        assert 0 < settings.MAX_SINGLE_POSITION <= 1
        assert 0 < settings.MAX_TOTAL_POSITION <= 1
        assert settings.MAX_SINGLE_POSITION <= settings.MAX_TOTAL_POSITION


# ── 数据库测试 ──

class TestDatabase:
    """数据库 CRUD 测试"""

    def test_create_tables(self, db):
        """测试表创建"""
        with db.get_session() as session:
            from database.models import DailyDecision
            count = session.query(DailyDecision).count()
            assert count == 0

    def test_save_and_get_decisions(self, db):
        """测试保存和读取决策"""
        decisions = [
            {
                "stock_code": "600519",
                "stock_name": "贵州茅台",
                "action": "BUY",
                "score": 88,
                "position_pct": 20,
                "entry_price": 1856.0,
                "stop_loss": 1763.0,
                "take_profit": 2042.0,
                "holding_days": "1-3",
                "reasons": ["北向资金流入", "技术突破"],
                "risks": ["短期涨幅偏大"],
                "votes": {"value": "BUY", "tech": "BUY", "news": "BUY", "risk": "HOLD"},
            },
            {
                "stock_code": "000858",
                "stock_name": "五粮液",
                "action": "HOLD",
                "score": 65,
                "position_pct": 0,
                "reasons": ["量能不足"],
                "risks": [],
                "votes": {},
            },
        ]
        db.save_decisions("2026-06-02", decisions)

        result = db.get_decisions_by_date("2026-06-02")
        assert len(result) == 2
        # 按 score 降序
        assert result[0]["stock_code"] == "600519"
        assert result[0]["score"] == 88
        assert result[1]["stock_code"] == "000858"
        # JSON 字段正确反序列化
        assert "北向资金流入" in result[0]["reasons"]

    def test_save_and_get_market_data(self, db):
        """测试市场数据"""
        records = [
            {
                "date": "2026-06-02",
                "stock_code": "600519",
                "stock_name": "贵州茅台",
                "open": 1845.0,
                "high": 1870.0,
                "low": 1840.0,
                "close": 1856.0,
                "change_pct": 1.23,
                "volume": 12345,
                "amount": 2300000000,
                "turnover_rate": 0.85,
            }
        ]
        db.save_market_data(records)

        result = db.get_market_data("2026-06-02", "600519")
        assert len(result) == 1
        assert result[0]["close"] == 1856.0

    def test_save_and_get_news(self, db):
        """测试新闻分析"""
        items = [
            {
                "news_id": "n001",
                "title": "茅台Q1营收增长15%",
                "sentiment": "positive",
                "impact_score": 85,
                "affected_stocks": ["600519"],
                "reason": "业绩超预期",
                "key_factors": ["营收增长"],
            }
        ]
        db.save_news_analysis("2026-06-02", items)

        result = db.get_news_by_date("2026-06-02")
        assert len(result) == 1
        assert result[0]["sentiment"] == "positive"
        assert result[0]["impact_score"] == 85

    def test_save_and_get_reflection(self, db):
        """测试复盘记录"""
        reflection = {
            "total_recommended": 5,
            "success_count": 3,
            "fail_count": 2,
            "win_rate": 0.6,
            "avg_return": 1.2,
            "portfolio_return": 0.8,
            "benchmark_return": 0.3,
            "alpha": 0.5,
            "details": [{"stock": "600519", "result": "success"}],
            "lessons": ["北向资金信号有效"],
            "weight_adjustments": {"north_bound": 0.35},
        }
        db.save_reflection("2026-06-02", reflection)

        result = db.get_reflections(days=7)
        assert len(result) >= 1
        assert result[0]["win_rate"] == 0.6
        assert "北向资金信号有效" in result[0]["lessons"]

    def test_portfolio_operations(self, db):
        """测试账户操作"""
        # 初始账户已由 conftest 的 db fixture 间接创建
        # 这里测试更新
        db.save_portfolio("2026-06-02", {
            "total_assets": 502000,
            "cash": 400000,
            "market_value": 102000,
            "daily_pnl": 2000,
            "total_pnl": 2000,
            "total_return": 0.004,
            "positions": [{"code": "600519", "shares": 100}],
        })

        latest = db.get_latest_portfolio()
        assert latest is not None
        assert latest["total_assets"] == 502000
        assert len(latest["positions"]) == 1

    def test_holding_operations(self, db):
        """测试持仓操作"""
        db.add_holding({
            "date": "2026-06-02",
            "stock_code": "600519",
            "stock_name": "贵州茅台",
            "shares": 100,
            "avg_cost": 1856.0,
            "current_price": 1870.0,
            "market_value": 187000,
            "pnl": 1400,
            "pnl_pct": 0.75,
            "buy_date": "2026-06-02",
        })

        holdings = db.get_active_holdings()
        assert len(holdings) == 1
        assert holdings[0]["stock_code"] == "600519"
        assert holdings[0]["shares"] == 100

        # 更新持仓
        db.update_holding("600519", {"current_price": 1900.0, "pnl": 4400})
        holdings = db.get_active_holdings()
        assert holdings[0]["current_price"] == 1900.0

    def test_weight_operations(self, db):
        """测试权重操作"""
        weights = {
            "technical": 0.25,
            "fundamental": 0.30,
            "sentiment": 0.25,
            "risk": 0.20,
        }
        db.save_weights("2026-06-02", weights, version=1)

        latest = db.get_latest_weights()
        assert latest is not None
        assert latest["technical"] == 0.25
        assert latest["fundamental"] == 0.30

    def test_empty_date_queries(self, db):
        """测试空日期查询不报错"""
        # 使用不可能有数据的未来日期
        assert db.get_decisions_by_date("2099-01-01") == []
        assert db.get_news_by_date("2099-01-01") == []
        assert db.get_market_data("2099-01-01") == []
        assert db.get_market_data("2099-01-01", "999999") == []
