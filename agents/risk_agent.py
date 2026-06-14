"""
Risk Control Agent

综合评估投资风险，输出仓位建议。
"""

from datetime import datetime

from loguru import logger

from agents.base import BaseAgent
from data.data_manager import get_data_manager
from data.processors.indicator import TechnicalIndicators


class RiskAgent(BaseAgent):
    """风险控制 Agent"""

    SYSTEM_PROMPT = """你是一名专业的 A 股风险控制分析师。

你的任务是综合评估每只候选股票的风险水平，给出仓位建议。

评估维度:
1. 波动率风险: 近期波动是否过大
2. 流动性风险: 成交量是否充足
3. 追涨风险: 近期涨幅是否过大
4. 情绪风险: 新闻情感是否极端
5. 资金流风险: 是否有资金大幅流出
6. 基本面风险: 公告是否有负面因素

风险等级:
- low: 低风险，可正常配置
- medium: 中等风险，控制仓位
- high: 高风险，谨慎操作
- extreme: 极高风险，建议回避"""

    ANALYSIS_PROMPT = """请评估以下候选股票的风险：

候选股票池及市场数据：
{market_data}

新闻情感分析：
{news_data}

公告分析：
{announcement_data}

资金流向分析：
{capital_flow_data}

请以 JSON 格式输出：
{{
  "risk_assessments": [
    {{
      "stock_code": "股票代码",
      "stock_name": "名称",
      "risk_level": "low|medium|high|extreme",
      "risk_score": 0-100,
      "factors": [
        {{
          "name": "风险因子名称",
          "score": 0-100,
          "weight": 0.0-1.0,
          "description": "说明"
        }}
      ],
      "suggested_position": 0-100,
      "max_loss_pct": 止损百分比,
      "reason": "风险评估理由"
    }}
  ],
  "overall_market_risk": "low|medium|high",
  "risk_summary": "整体风险评估总结"
}}"""

    # 风险因子权重
    FACTOR_WEIGHTS = {
        "volatility": 0.20,      # 波动率
        "liquidity": 0.15,       # 流动性
        "chase_risk": 0.15,      # 追涨风险
        "sentiment": 0.15,       # 情绪风险
        "capital_flow": 0.10,    # 资金流风险
        "fundamental": 0.10,     # 基本面风险
        "concentration": 0.15,   # 集中度风险
    }

    async def run(self, context: dict) -> dict:
        """执行风险评估"""
        dm = get_data_manager()
        today = datetime.now().strftime("%Y-%m-%d")

        market_report = context.get("market_report", {})
        news_report = context.get("news_report", {})
        ann_report = context.get("announcement_report", {})
        flow_report = context.get("capital_flow_report", {})

        candidate_details = market_report.get("candidate_details", [])
        candidate_pool = market_report.get("recommended_pool", [])

        # 先用规则引擎做基础风险评估
        rule_assessments = self._rule_based_risk(
            candidate_details, news_report, ann_report, flow_report
        )

        # 如果 LLM 可用，做深度分析
        market_text = self._format_market_data(candidate_details[:20])
        news_text = self._format_news_data(news_report)
        ann_text = self._format_ann_data(ann_report)
        flow_text = self._format_flow_data(flow_report)

        prompt = self.ANALYSIS_PROMPT.format(
            market_data=market_text or "暂无",
            news_data=news_text or "暂无",
            announcement_data=ann_text or "暂无",
            capital_flow_data=flow_text or "暂无",
        )

        try:
            llm_result = await self.call_llm(
                self.SYSTEM_PROMPT,
                prompt,
                json_mode=True,
            )
            # 合并 LLM 结果和规则结果
            assessments = self._merge_assessments(
                rule_assessments,
                llm_result.get("risk_assessments", [])
            )
            result = {
                "risk_assessments": assessments,
                "overall_market_risk": llm_result.get("overall_market_risk", "medium"),
                "risk_summary": llm_result.get("risk_summary", ""),
            }
        except Exception as e:
            logger.error(f"[RiskAgent] LLM 调用失败，使用规则引擎: {e}")
            result = {
                "risk_assessments": rule_assessments,
                "overall_market_risk": "medium",
                "risk_summary": "规则引擎评估 (LLM 不可用)",
            }

        result["date"] = today
        return result

    def _rule_based_risk(
        self, candidates, news_report, ann_report, flow_report
    ) -> list[dict]:
        """规则引擎风险评估"""
        assessments = []

        # 新闻情感映射
        news_sentiments = {}
        for item in news_report.get("news_items", []):
            for stock in item.get("affected_stocks", []):
                news_sentiments[stock] = item.get("sentiment", "neutral")

        # 公告评估映射
        ann_assessments = {}
        for ann in ann_report.get("announcements", []):
            code = ann.get("stock_code", "")
            if code:
                ann_assessments[code] = ann.get("overall_assessment", "neutral")

        # 资金流映射
        flow_scores = {}
        for score in flow_report.get("stock_scores", []):
            flow_scores[score.get("stock_code", "")] = score.get("composite_score", 50)

        for c in candidates:
            code = c.get("stock_code", "")
            tech = c.get("technical", {})

            factors = []
            total_score = 0

            # 1. 波动率风险
            vol = tech.get("volatility_20d", 0)
            vol_score = min(vol * 100, 100)
            factors.append({
                "name": "波动率风险",
                "score": round(vol_score, 1),
                "weight": self.FACTOR_WEIGHTS["volatility"],
                "description": f"20日波动率: {vol:.2%}",
            })

            # 2. 流动性风险
            turnover = c.get("turnover_rate", 0)
            liq_score = max(0, 100 - turnover * 10)  # 换手率越低风险越高
            factors.append({
                "name": "流动性风险",
                "score": round(liq_score, 1),
                "weight": self.FACTOR_WEIGHTS["liquidity"],
                "description": f"换手率: {turnover:.2f}%",
            })

            # 3. 追涨风险
            change_pct = c.get("change_pct", 0)
            chase_score = max(0, change_pct * 10) if change_pct > 0 else 0
            factors.append({
                "name": "追涨风险",
                "score": round(chase_score, 1),
                "weight": self.FACTOR_WEIGHTS["chase_risk"],
                "description": f"当日涨幅: {change_pct:.2f}%",
            })

            # 4. 情绪风险
            sentiment = news_sentiments.get(code, "neutral")
            sent_score = 80 if sentiment == "negative" else 20 if sentiment == "positive" else 40
            factors.append({
                "name": "情绪风险",
                "score": sent_score,
                "weight": self.FACTOR_WEIGHTS["sentiment"],
                "description": f"新闻情感: {sentiment}",
            })

            # 5. 资金流风险
            flow = flow_scores.get(code, 50)
            flow_risk = max(0, 100 - flow)
            factors.append({
                "name": "资金流风险",
                "score": round(flow_risk, 1),
                "weight": self.FACTOR_WEIGHTS["capital_flow"],
                "description": f"资金评分: {flow:.0f}",
            })

            # 6. 基本面风险
            ann = ann_assessments.get(code, "neutral")
            ann_score = 80 if ann == "negative" else 20 if ann == "positive" else 40
            factors.append({
                "name": "基本面风险",
                "score": ann_score,
                "weight": self.FACTOR_WEIGHTS["fundamental"],
                "description": f"公告评估: {ann}",
            })

            # 综合风险分
            total_score = sum(f["score"] * f["weight"] for f in factors)

            # 风险等级
            if total_score >= 70:
                risk_level = "extreme"
            elif total_score >= 50:
                risk_level = "high"
            elif total_score >= 30:
                risk_level = "medium"
            else:
                risk_level = "low"

            # 建议仓位
            position_map = {"low": 20, "medium": 10, "high": 5, "extreme": 0}
            suggested_position = position_map.get(risk_level, 0)

            # 止损线
            max_loss_pct = 5 if risk_level == "low" else 3 if risk_level == "medium" else 2

            assessments.append({
                "stock_code": code,
                "stock_name": c.get("stock_name", ""),
                "risk_level": risk_level,
                "risk_score": round(total_score, 1),
                "factors": factors,
                "suggested_position": suggested_position,
                "max_loss_pct": max_loss_pct,
                "reason": f"风险评分 {total_score:.0f}，等级 {risk_level}",
            })

        return assessments

    def _merge_assessments(self, rule_data: list, llm_data: list) -> list[dict]:
        """合并规则和 LLM 评估结果"""
        llm_map = {a.get("stock_code"): a for a in llm_data if a.get("stock_code")}

        merged = []
        for rule in rule_data:
            code = rule["stock_code"]
            llm = llm_map.get(code)

            if llm:
                # LLM 结果优先，规则结果补充
                merged_item = {
                    **rule,
                    "risk_level": llm.get("risk_level", rule["risk_level"]),
                    "risk_score": llm.get("risk_score", rule["risk_score"]),
                    "suggested_position": llm.get("suggested_position", rule["suggested_position"]),
                    "reason": llm.get("reason", rule["reason"]),
                }
                merged.append(merged_item)
            else:
                merged.append(rule)

        return merged

    def _format_market_data(self, candidates) -> str:
        if not candidates:
            return ""
        lines = []
        for c in candidates[:15]:
            tech = c.get("technical", {})
            lines.append(
                f"{c['stock_code']} {c.get('stock_name', '')} | "
                f"价格: {c.get('price', 0)} | 涨跌: {c.get('change_pct', 0):.2f}% | "
                f"换手: {c.get('turnover_rate', 0):.2f}% | "
                f"趋势: {tech.get('trend', '未知')} | RSI: {tech.get('rsi14', 0):.0f}"
            )
        return "\n".join(lines)

    def _format_news_data(self, news_report) -> str:
        items = news_report.get("news_items", [])
        if not items:
            return ""
        return "\n".join(
            f"- [{i['sentiment']}] {i['title']} (影响: {i['impact_score']})"
            for i in items[:10]
        )

    def _format_ann_data(self, ann_report) -> str:
        items = ann_report.get("announcements", [])
        if not items:
            return ""
        return "\n".join(
            f"- {a.get('stock_code', '')} {a.get('title', '')} → {a.get('overall_assessment', '')}"
            for a in items[:10]
        )

    def _format_flow_data(self, flow_report) -> str:
        scores = flow_report.get("stock_scores", [])
        if not scores:
            return ""
        return "\n".join(
            f"- {s['stock_code']}: 评分 {s.get('composite_score', 0):.0f} ({s.get('signal', '')})"
            for s in scores[:15]
        )
