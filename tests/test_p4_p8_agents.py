"""
P4-P8 Agent 测试

覆盖: News/Announcement/CapitalFlow/Risk/Committee/Reflection Agent 的核心逻辑
"""

import pytest

from agents.news_agent import NewsAgent
from agents.announcement_agent import AnnouncementAgent
from agents.capital_flow_agent import CapitalFlowAgent
from agents.risk_agent import RiskAgent
from agents.committee_agent import CommitteeAgent
from agents.reflection_agent import ReflectionAgent
from agents.orchestrator import WorkflowState


# ── NewsAgent 测试 ──

class TestNewsAgent:
    def test_fallback_analysis(self):
        agent = NewsAgent()
        import pandas as pd
        df = pd.DataFrame([
            {"title": "茅台Q1营收增长15%超预期", "content": "...", "stocks": "600519"},
            {"title": "某公司亏损暴跌减持", "content": "...", "stocks": "000001"},
        ])
        result = agent._fallback_analysis(df)
        assert "overall_sentiment" in result
        assert len(result["news_items"]) == 2
        # 第一条应该是正面
        assert result["news_items"][0]["sentiment"] == "positive"
        # 第二条应该是负面
        assert result["news_items"][1]["sentiment"] == "negative"

    def test_fallback_empty(self):
        agent = NewsAgent()
        import pandas as pd
        result = agent._fallback_analysis(pd.DataFrame())
        assert result["overall_sentiment"] == 0
        assert result["news_items"] == []


# ── AnnouncementAgent 测试 ──

class TestAnnouncementAgent:
    def test_fallback_analysis(self):
        agent = AnnouncementAgent()
        import pandas as pd
        df = pd.DataFrame([
            {"stock_code": "600519", "stock_name": "茅台", "title": "2025年度分红公告"},
            {"stock_code": "000001", "stock_name": "平安", "title": "高管减持公告"},
        ])
        result = agent._fallback_analysis(df)
        assert len(result["announcements"]) == 2
        assert "600519" in result["positive_stocks"]
        assert "000001" in result["negative_stocks"]


# ── CapitalFlowAgent 测试 ──

class TestCapitalFlowAgent:
    def test_fallback_analysis(self):
        agent = CapitalFlowAgent()
        candidates = ["600519", "000858"]
        main_flow = [
            {"stock_code": "600519", "main_net_inflow": 5000},
            {"stock_code": "000858", "main_net_inflow": -3000},
        ]
        import pandas as pd
        north_flow = pd.DataFrame(columns=["stock_code", "stock_name", "net_buy"])
        dragon_tiger = pd.DataFrame(columns=["stock_code", "stock_name", "net_buy", "reason"])

        result = agent._fallback_analysis(candidates, main_flow, north_flow, dragon_tiger)
        assert len(result["stock_scores"]) == 2
        # 600519 有正向资金流，评分应高于 000858
        score_600519 = next(s for s in result["stock_scores"] if s["stock_code"] == "600519")
        score_000858 = next(s for s in result["stock_scores"] if s["stock_code"] == "000858")
        assert score_600519["composite_score"] > score_000858["composite_score"]


# ── RiskAgent 测试 ──

class TestRiskAgent:
    def test_rule_based_risk(self):
        agent = RiskAgent()
        candidates = [
            {
                "stock_code": "600519",
                "stock_name": "贵州茅台",
                "price": 1856,
                "change_pct": 1.0,
                "turnover_rate": 5.0,
                "technical": {"volatility_20d": 0.15},
            },
            {
                "stock_code": "000001",
                "stock_name": "平安",
                "price": 15,
                "change_pct": 8.0,  # 大涨，追涨风险高
                "turnover_rate": 1.0,  # 低换手，流动性风险
                "technical": {"volatility_20d": 0.45},  # 高波动
            },
        ]
        news_report = {"news_items": [
            {"affected_stocks": ["000001"], "sentiment": "negative"}
        ]}
        ann_report = {"announcements": []}
        flow_report = {"stock_scores": [
            {"stock_code": "600519", "composite_score": 75},
            {"stock_code": "000001", "composite_score": 30},
        ]}

        result = agent._rule_based_risk(candidates, news_report, ann_report, flow_report)
        assert len(result) == 2

        # 000001 风险应该更高
        r600519 = next(r for r in result if r["stock_code"] == "600519")
        r000001 = next(r for r in result if r["stock_code"] == "000001")
        assert r000001["risk_score"] > r600519["risk_score"]

    def test_risk_levels(self):
        agent = RiskAgent()
        # 验证风险等级映射
        assert agent.FACTOR_WEIGHTS["volatility"] == 0.20
        assert agent.FACTOR_WEIGHTS["capital_flow"] == 0.10


# ── CommitteeAgent 测试 ──

class TestCommitteeAgent:
    def test_rule_based_decision_buy(self):
        agent = CommitteeAgent()
        candidate = {
            "stock_code": "600519",
            "stock_name": "贵州茅台",
            "price": 1856,
            "pe": 25,
            "technical": {
                "trend": "上升",
                "macd_signal": "金叉",
            },
        }
        risk = {"risk_level": "low", "suggested_position": 20}

        result = agent._rule_based_decision(candidate, risk)
        assert result["final_action"] == "BUY"
        assert result["stock_code"] == "600519"

    def test_rule_based_decision_veto(self):
        agent = CommitteeAgent()
        candidate = {
            "stock_code": "000001",
            "stock_name": "高风险股",
            "price": 10,
            "pe": 20,
            "technical": {
                "trend": "上升",
                "macd_signal": "金叉",
            },
        }
        risk = {"risk_level": "high", "suggested_position": 0}

        result = agent._rule_based_decision(candidate, risk)
        # 风控应否决 BUY
        assert result["final_action"] == "HOLD"

    def test_expert_weights(self):
        assert CommitteeAgent.EXPERT_WEIGHTS["价值投资专家"] == 0.30
        assert CommitteeAgent.EXPERT_WEIGHTS["风险控制专家"] == 0.20

    def test_summarize_decisions(self):
        agent = CommitteeAgent()
        decisions = [
            {"stock_code": "001", "final_action": "BUY", "weighted_score": 80, "position_pct": 20},
            {"stock_code": "002", "final_action": "SELL", "weighted_score": 30, "position_pct": 0},
            {"stock_code": "003", "final_action": "HOLD", "weighted_score": 50, "position_pct": 0},
        ]
        summary = agent._summarize_decisions(decisions)
        assert summary["buy_count"] == 1
        assert summary["sell_count"] == 1
        assert summary["hold_count"] == 1
        assert len(summary["buy_stocks"]) == 1


# ── ReflectionAgent 测试 ──

class TestReflectionAgent:
    def test_rule_based_reflection(self):
        agent = ReflectionAgent()
        yesterday = [
            {"stock_code": "600519", "stock_name": "茅台", "action": "BUY", "entry_price": 1856},
            {"stock_code": "000001", "stock_name": "平安", "action": "BUY", "entry_price": 15},
        ]
        today_results = [
            {"stock_code": "600519", "stock_name": "茅台", "today_price": 1900, "change_pct": 2.37},
            {"stock_code": "000001", "stock_name": "平安", "today_price": 14.5, "change_pct": -3.33},
        ]
        weights = {"technical": 0.25, "fundamental": 0.30, "sentiment": 0.25, "risk": 0.20}

        result = agent._rule_based_reflection(yesterday, today_results, weights)
        assert result["total_recommended"] == 2
        assert result["success_count"] == 1  # 茅台成功
        assert result["fail_count"] == 1     # 平安失败
        assert result["win_rate"] == 0.5

    def test_empty_result(self):
        agent = ReflectionAgent()
        result = agent._empty_result("2026-06-02")
        assert result["total_recommended"] == 0
        assert result["date"] == "2026-06-02"


# ── WorkflowState 测试 ──

class TestWorkflowState:
    def test_default_state(self):
        state = WorkflowState()
        assert state.date == ""
        assert state.market_report == {}
        assert state.errors == []

    def test_state_with_data(self):
        state = WorkflowState(
            date="2026-06-02",
            market_report={"key": "value"},
            errors=["error1"],
        )
        assert state.date == "2026-06-02"
        assert len(state.errors) == 1
