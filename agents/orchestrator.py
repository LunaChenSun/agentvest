"""
Agent Orchestrator

使用 LangGraph 编排多 Agent 工作流。
"""

import asyncio
from datetime import datetime
from typing import Any, Literal

from loguru import logger
from pydantic import BaseModel

from agents.market_agent import MarketAgent
from agents.news_agent import NewsAgent
from agents.announcement_agent import AnnouncementAgent
from agents.capital_flow_agent import CapitalFlowAgent
from agents.risk_agent import RiskAgent
from agents.committee_agent import CommitteeAgent
from agents.reflection_agent import ReflectionAgent


class WorkflowState(BaseModel):
    """工作流状态"""
    date: str = ""
    market_report: dict = {}
    news_report: dict = {}
    announcement_report: dict = {}
    capital_flow_report: dict = {}
    risk_report: dict = {}
    committee_decisions: dict = {}
    reflection: dict = {}
    errors: list[str] = []


class DailyOrchestrator:
    """
    每日分析工作流编排器

    执行顺序:
    1. Market Agent (获取市场数据)
    2. News + Announcement + CapitalFlow (并行)
    3. Risk Agent (综合风险评估)
    4. Committee Agent (投资委员会决策)
    5. Reflection Agent (复盘)
    """

    def __init__(self, llm_provider: str = None):
        self.market_agent = MarketAgent(llm_provider)
        self.news_agent = NewsAgent(llm_provider)
        self.ann_agent = AnnouncementAgent(llm_provider)
        self.flow_agent = CapitalFlowAgent(llm_provider)
        self.risk_agent = RiskAgent(llm_provider)
        self.committee_agent = CommitteeAgent(llm_provider)
        self.reflection_agent = ReflectionAgent(llm_provider)

    async def run_daily_analysis(self, include_reflection: bool = True) -> WorkflowState:
        """
        执行每日完整分析流程

        Args:
            include_reflection: 是否包含复盘步骤

        Returns:
            完整的工作流状态
        """
        state = WorkflowState(date=datetime.now().strftime("%Y-%m-%d"))
        logger.info(f"=== AgentVest 每日分析开始 [{state.date}] ===")

        # ── 阶段 1: 市场数据 ──
        logger.info("[阶段 1/5] 市场数据采集...")
        market_result = await self.market_agent.execute({})
        if market_result.success:
            state.market_report = market_result.data
        else:
            state.errors.append(f"MarketAgent: {market_result.error}")
            logger.error(f"市场数据采集失败: {market_result.error}")

        # ── 阶段 2: 并行分析 (新闻 + 公告 + 资金流) ──
        logger.info("[阶段 2/5] 新闻/公告/资金流并行分析...")
        context = {"market_report": state.market_report}

        news_task = self.news_agent.execute(context)
        ann_task = self.ann_agent.execute(context)
        flow_task = self.flow_agent.execute(context)

        news_result, ann_result, flow_result = await asyncio.gather(
            news_task, ann_task, flow_task,
            return_exceptions=True,
        )

        if isinstance(news_result, Exception):
            state.errors.append(f"NewsAgent: {news_result}")
        elif news_result.success:
            state.news_report = news_result.data
        else:
            state.errors.append(f"NewsAgent: {news_result.error}")

        if isinstance(ann_result, Exception):
            state.errors.append(f"AnnouncementAgent: {ann_result}")
        elif ann_result.success:
            state.announcement_report = ann_result.data
        else:
            state.errors.append(f"AnnouncementAgent: {ann_result.error}")

        if isinstance(flow_result, Exception):
            state.errors.append(f"CapitalFlowAgent: {flow_result}")
        elif flow_result.success:
            state.capital_flow_report = flow_result.data
        else:
            state.errors.append(f"CapitalFlowAgent: {flow_result.error}")

        # ── 阶段 3: 风险评估 ──
        logger.info("[阶段 3/5] 风险评估...")
        risk_context = {
            "market_report": state.market_report,
            "news_report": state.news_report,
            "announcement_report": state.announcement_report,
            "capital_flow_report": state.capital_flow_report,
        }
        risk_result = await self.risk_agent.execute(risk_context)
        if risk_result.success:
            state.risk_report = risk_result.data
        else:
            state.errors.append(f"RiskAgent: {risk_result.error}")

        # ── 阶段 4: 投资委员会决策 ──
        logger.info("[阶段 4/5] 投资委员会决策...")
        committee_context = {
            "market_report": state.market_report,
            "news_report": state.news_report,
            "announcement_report": state.announcement_report,
            "capital_flow_report": state.capital_flow_report,
            "risk_report": state.risk_report,
        }
        committee_result = await self.committee_agent.execute(committee_context)
        if committee_result.success:
            state.committee_decisions = committee_result.data
        else:
            state.errors.append(f"CommitteeAgent: {committee_result.error}")

        # ── 阶段 5: 复盘 (可选) ──
        if include_reflection:
            logger.info("[阶段 5/5] 复盘分析...")
            reflection_result = await self.reflection_agent.execute({})
            if reflection_result.success:
                state.reflection = reflection_result.data
            else:
                state.errors.append(f"ReflectionAgent: {reflection_result.error}")

        # 保存决策到数据库
        await self._save_decisions(state)

        logger.info(f"=== AgentVest 每日分析完成 [{state.date}] ===")
        if state.errors:
            logger.warning(f"错误数: {len(state.errors)}")

        return state

    async def analyze_single_stock(self, stock_code: str) -> dict:
        """
        分析单只股票

        用于交互式查询。
        """
        logger.info(f"[单股分析] {stock_code}")

        # 构造一个简化的市场报告
        from data.data_manager import get_data_manager
        dm = get_data_manager()

        df = dm.get_daily(stock_code, days=60)
        if df.empty:
            return {"error": f"无法获取 {stock_code} 的行情数据"}

        from data.processors.indicator import TechnicalIndicators
        tech = TechnicalIndicators.compute_all(df)
        latest = df.iloc[-1]

        market_report = {
            "recommended_pool": [stock_code],
            "candidate_details": [{
                "stock_code": stock_code,
                "stock_name": str(latest.get("stock_name", "")),
                "price": float(latest.get("close", 0)),
                "change_pct": float(latest.get("change_pct", 0)),
                "volume": float(latest.get("volume", 0)),
                "amount": float(latest.get("amount", 0)),
                "turnover_rate": float(latest.get("turnover_rate", 0) or 0),
                "technical": tech,
            }],
        }

        context = {"market_report": market_report}

        # 并行执行新闻/公告/资金流
        news_task = self.news_agent.execute(context)
        ann_task = self.ann_agent.execute(context)
        flow_task = self.flow_agent.execute(context)

        news_result, ann_result, flow_result = await asyncio.gather(
            news_task, ann_task, flow_task,
        )

        news_report = news_result.data if news_result.success else {}
        ann_report = ann_result.data if ann_result.success else {}
        flow_report = flow_result.data if flow_result.success else {}

        # 风险评估
        risk_context = {
            "market_report": market_report,
            "news_report": news_report,
            "announcement_report": ann_report,
            "capital_flow_report": flow_report,
        }
        risk_result = await self.risk_agent.execute(risk_context)
        risk_report = risk_result.data if risk_result.success else {}

        # 委员会决策
        committee_context = {
            "market_report": market_report,
            "news_report": news_report,
            "announcement_report": ann_report,
            "capital_flow_report": flow_report,
            "risk_report": risk_report,
        }
        committee_result = await self.committee_agent.execute(committee_context)

        return {
            "stock_code": stock_code,
            "technical": tech,
            "news": news_report,
            "announcement": ann_report,
            "capital_flow": flow_report,
            "risk": risk_report,
            "committee_decision": committee_result.data if committee_result.success else {},
        }

    async def _save_decisions(self, state: WorkflowState):
        """保存决策到数据库"""
        try:
            from database.crud import get_db
            db = get_db()

            decisions = state.committee_decisions.get("decisions", [])
            if not decisions:
                return

            save_data = []
            for d in decisions:
                save_data.append({
                    "stock_code": d.get("stock_code", ""),
                    "stock_name": d.get("stock_name", ""),
                    "action": d.get("final_action", "HOLD"),
                    "score": d.get("weighted_score", 0),
                    "position_pct": d.get("position_pct", 0),
                    "entry_price": d.get("entry_price"),
                    "stop_loss": d.get("stop_loss"),
                    "take_profit": d.get("take_profit"),
                    "holding_days": d.get("holding_days"),
                    "reasons": d.get("reasons", []),
                    "risks": d.get("risks", []),
                    "votes": d.get("votes", []),
                })

            if save_data:
                db.save_decisions(state.date, save_data)
                logger.info(f"已保存 {len(save_data)} 条决策")
        except Exception as e:
            logger.error(f"保存决策失败: {e}")
