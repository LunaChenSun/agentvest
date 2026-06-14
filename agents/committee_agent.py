"""
Investment Committee Agent

模拟投资委员会投票，做出最终决策。
4 位专家独立投票，风控专家有否决权。
"""

from datetime import datetime

from loguru import logger

from agents.base import BaseAgent


class CommitteeAgent(BaseAgent):
    """投资委员会 Agent"""

    SYSTEM_PROMPT = """你是一名投资委员会主席，负责综合 4 位专家的意见做出最终投资决策。

委员会成员:
1. 价值投资专家 - 关注基本面、估值、业绩
2. 技术分析专家 - 关注 K 线、均线、MACD、RSI
3. 新闻分析专家 - 关注新闻情感、公告影响
4. 风险控制专家 - 关注风险评分、仓位合理性

投票规则:
- 每位专家独立投票: BUY / SELL / HOLD
- 多数票决策
- 风险控制专家对 BUY 有否决权 (当风险等级为 high/extreme)
- 输出必须包含完整推理链"""

    VOTING_PROMPT = """请为以下股票进行投资委员会投票决策：

股票: {stock_code} {stock_name}
当前价格: {price}

市场数据:
{market_data}

技术指标:
{tech_data}

新闻分析:
{news_data}

公告分析:
{ann_data}

资金流向:
{flow_data}

风险评估:
{risk_data}

历史相似场景 (向量检索):
{similar_cases}

请以 JSON 格式输出每位专家的投票和最终决策：
{{
  "votes": [
    {{
      "expert": "价值投资专家",
      "vote": "BUY|SELL|HOLD",
      "confidence": 0.0-1.0,
      "reasoning": "详细推理过程",
      "key_factors": ["因素1", "因素2"]
    }},
    {{
      "expert": "技术分析专家",
      "vote": "BUY|SELL|HOLD",
      "confidence": 0.0-1.0,
      "reasoning": "详细推理过程",
      "key_factors": ["因素1"]
    }},
    {{
      "expert": "新闻分析专家",
      "vote": "BUY|SELL|HOLD",
      "confidence": 0.0-1.0,
      "reasoning": "详细推理过程",
      "key_factors": ["因素1"]
    }},
    {{
      "expert": "风险控制专家",
      "vote": "BUY|SELL|HOLD",
      "confidence": 0.0-1.0,
      "reasoning": "详细推理过程",
      "key_factors": ["因素1"]
    }}
  ],
  "vote_summary": {{"BUY": 数量, "SELL": 数量, "HOLD": 数量}},
  "final_action": "BUY|SELL|HOLD",
  "weighted_score": 0-100,
  "position_pct": 0-100,
  "holding_days": "建议持有天数",
  "entry_price": 建议入场价,
  "stop_loss": 止损价,
  "take_profit": 止盈价,
  "reasons": ["理由1", "理由2", "理由3"],
  "risks": ["风险1", "风险2"]
}}"""

    # 专家权重
    EXPERT_WEIGHTS = {
        "价值投资专家": 0.30,
        "技术分析专家": 0.25,
        "新闻分析专家": 0.25,
        "风险控制专家": 0.20,
    }

    async def run(self, context: dict) -> dict:
        """执行投资委员会决策"""
        today = datetime.now().strftime("%Y-%m-%d")

        market_report = context.get("market_report", {})
        news_report = context.get("news_report", {})
        ann_report = context.get("announcement_report", {})
        flow_report = context.get("capital_flow_report", {})
        risk_report = context.get("risk_report", {})

        candidate_details = market_report.get("candidate_details", [])
        risk_assessments = risk_report.get("risk_assessments", [])
        risk_map = {r["stock_code"]: r for r in risk_assessments}

        decisions = []

        # 对候选池中排名靠前的股票做决策
        for candidate in candidate_details[:15]:
            code = candidate.get("stock_code", "")
            if not code:
                continue

            risk = risk_map.get(code, {})

            # 极端风险直接跳过
            if risk.get("risk_level") == "extreme":
                decisions.append(self._make_decision(
                    code, candidate.get("stock_name", ""),
                    candidate.get("price", 0),
                    "HOLD", [], risk,
                    ["极端风险，建议回避"],
                    ["波动率过高", "基本面恶化"],
                ))
                continue

            # 准备各维度数据
            tech_data = self._format_tech(candidate.get("technical", {}))
            news_data = self._format_news_for_stock(code, news_report)
            ann_data = self._format_ann_for_stock(code, ann_report)
            flow_data = self._format_flow_for_stock(code, flow_report)
            risk_data = self._format_risk(risk)

            # 调用 LLM 投票
            prompt = self.VOTING_PROMPT.format(
                stock_code=code,
                stock_name=candidate.get("stock_name", ""),
                price=candidate.get("price", 0),
                market_data=self._format_market(candidate),
                tech_data=tech_data,
                news_data=news_data or "暂无相关新闻",
                ann_data=ann_data or "暂无相关公告",
                flow_data=flow_data or "暂无资金流数据",
                risk_data=risk_data or "暂无风险数据",
                similar_cases="暂无历史相似案例",
            )

            try:
                result = await self.call_llm(
                    self.SYSTEM_PROMPT,
                    prompt,
                    json_mode=True,
                )
                result["stock_code"] = code
                result["stock_name"] = candidate.get("stock_name", "")
                decisions.append(result)
            except Exception as e:
                logger.error(f"[CommitteeAgent] {code} LLM 失败: {e}")
                # 规则兜底
                decision = self._rule_based_decision(candidate, risk)
                decisions.append(decision)

        return {
            "date": today,
            "decisions": decisions,
            "committee_summary": self._summarize_decisions(decisions),
        }

    def _rule_based_decision(self, candidate: dict, risk: dict) -> dict:
        """规则兜底决策"""
        tech = candidate.get("technical", {})
        risk_level = risk.get("risk_level", "medium")

        # 技术面信号
        trend = tech.get("trend", "震荡")
        macd_signal = tech.get("macd_signal", "")

        # 投票逻辑
        votes = []
        buy_count = 0
        sell_count = 0
        hold_count = 0

        # 价值投资专家 (基于 PE)
        pe = candidate.get("pe", 0)
        if pe > 0 and pe < 30:
            vote = "BUY"
            buy_count += 1
        elif pe > 60:
            vote = "SELL"
            sell_count += 1
        else:
            vote = "HOLD"
            hold_count += 1
        votes.append({"expert": "价值投资专家", "vote": vote, "confidence": 0.5, "reasoning": f"PE={pe}", "key_factors": []})

        # 技术分析专家
        if trend == "上升" and macd_signal in ("金叉", "多头"):
            vote = "BUY"
            buy_count += 1
        elif trend == "下降" and macd_signal in ("死叉", "空头"):
            vote = "SELL"
            sell_count += 1
        else:
            vote = "HOLD"
            hold_count += 1
        votes.append({"expert": "技术分析专家", "vote": vote, "confidence": 0.5, "reasoning": f"趋势={trend},MACD={macd_signal}", "key_factors": []})

        # 新闻分析专家 (默认 HOLD)
        vote = "HOLD"
        hold_count += 1
        votes.append({"expert": "新闻分析专家", "vote": vote, "confidence": 0.3, "reasoning": "无 LLM 分析", "key_factors": []})

        # 风险控制专家
        if risk_level in ("high", "extreme"):
            vote = "HOLD"
            hold_count += 1
        elif risk_level == "low":
            vote = "BUY"
            buy_count += 1
        else:
            vote = "HOLD"
            hold_count += 1
        votes.append({"expert": "风险控制专家", "vote": vote, "confidence": 0.5, "reasoning": f"风险={risk_level}", "key_factors": []})

        # 多数票
        if buy_count > sell_count and buy_count > hold_count:
            final = "BUY"
        elif sell_count > buy_count and sell_count > hold_count:
            final = "SELL"
        else:
            final = "HOLD"

        # 风控否决
        if final == "BUY" and risk_level in ("high", "extreme"):
            final = "HOLD"
            votes.append({"expert": "系统", "vote": "否决", "confidence": 1.0, "reasoning": "风控否决", "key_factors": []})

        return {
            "stock_code": candidate.get("stock_code", ""),
            "stock_name": candidate.get("stock_name", ""),
            "votes": votes,
            "vote_summary": {"BUY": buy_count, "SELL": sell_count, "HOLD": hold_count},
            "final_action": final,
            "weighted_score": 50,
            "position_pct": risk.get("suggested_position", 0),
            "holding_days": "1-3",
            "entry_price": candidate.get("price", 0),
            "stop_loss": candidate.get("price", 0) * 0.95,
            "take_profit": candidate.get("price", 0) * 1.10,
            "reasons": ["规则引擎决策"],
            "risks": [f"风险等级: {risk_level}"],
        }

    def _make_decision(self, code, name, price, action, votes, risk, reasons, risks):
        return {
            "stock_code": code,
            "stock_name": name,
            "votes": votes,
            "vote_summary": {"BUY": 0, "SELL": 0, "HOLD": 4},
            "final_action": action,
            "weighted_score": 0,
            "position_pct": 0,
            "holding_days": "0",
            "entry_price": price,
            "stop_loss": 0,
            "take_profit": 0,
            "reasons": reasons,
            "risks": risks,
        }

    def _summarize_decisions(self, decisions: list) -> dict:
        """汇总决策"""
        buy_list = [d for d in decisions if d.get("final_action") == "BUY"]
        sell_list = [d for d in decisions if d.get("final_action") == "SELL"]
        hold_list = [d for d in decisions if d.get("final_action") == "HOLD"]

        return {
            "total_analyzed": len(decisions),
            "buy_count": len(buy_list),
            "sell_count": len(sell_list),
            "hold_count": len(hold_list),
            "buy_stocks": [
                {
                    "code": d["stock_code"],
                    "name": d.get("stock_name", ""),
                    "score": d.get("weighted_score", 0),
                    "position": d.get("position_pct", 0),
                }
                for d in sorted(buy_list, key=lambda x: x.get("weighted_score", 0), reverse=True)
            ],
        }

    def _format_tech(self, tech: dict) -> str:
        if not tech:
            return "暂无技术指标"
        return (
            f"趋势: {tech.get('trend', '未知')}\n"
            f"MA5: {tech.get('ma5', 0):.2f} | MA20: {tech.get('ma20', 0):.2f}\n"
            f"MACD: {tech.get('macd_signal', '未知')} (DIF={tech.get('macd_dif', 0):.2f})\n"
            f"RSI14: {tech.get('rsi14', 0):.0f} ({tech.get('rsi_signal', '')})\n"
            f"KDJ-J: {tech.get('kdj_j', 0):.0f} ({tech.get('kdj_signal', '')})\n"
            f"布林: {tech.get('boll_signal', '')}\n"
            f"量比: {tech.get('volume_ratio', 0):.2f}\n"
            f"波动率: {tech.get('volatility_20d', 0):.2%}"
        )

    def _format_market(self, candidate: dict) -> str:
        return (
            f"价格: {candidate.get('price', 0)}\n"
            f"涨跌: {candidate.get('change_pct', 0):.2f}%\n"
            f"成交量: {candidate.get('volume', 0):.0f}\n"
            f"成交额: {candidate.get('amount', 0):.0f}\n"
            f"换手率: {candidate.get('turnover_rate', 0):.2f}%\n"
            f"PE: {candidate.get('pe', 0):.1f} | PB: {candidate.get('pb', 0):.2f}"
        )

    def _format_news_for_stock(self, code: str, news_report: dict) -> str:
        items = news_report.get("news_items", [])
        related = [
            i for i in items
            if code in i.get("affected_stocks", [])
        ]
        if not related:
            return ""
        return "\n".join(
            f"- [{i['sentiment']}] {i['title']} (影响: {i['impact_score']})"
            for i in related[:5]
        )

    def _format_ann_for_stock(self, code: str, ann_report: dict) -> str:
        items = ann_report.get("announcements", [])
        related = [a for a in items if a.get("stock_code") == code]
        if not related:
            return ""
        return "\n".join(
            f"- {a.get('title', '')} → {a.get('overall_assessment', '')}"
            for a in related[:3]
        )

    def _format_flow_for_stock(self, code: str, flow_report: dict) -> str:
        scores = flow_report.get("stock_scores", [])
        match = [s for s in scores if s.get("stock_code") == code]
        if not match:
            return ""
        s = match[0]
        return (
            f"主力净流入: {s.get('main_net_inflow', 0):.0f} 万\n"
            f"综合评分: {s.get('composite_score', 0):.0f}\n"
            f"信号: {s.get('signal', '')}"
        )

    def _format_risk(self, risk: dict) -> str:
        if not risk:
            return ""
        return (
            f"风险等级: {risk.get('risk_level', '未知')}\n"
            f"风险评分: {risk.get('risk_score', 0):.0f}\n"
            f"建议仓位: {risk.get('suggested_position', 0)}%\n"
            f"止损线: {risk.get('max_loss_pct', 5)}%"
        )
