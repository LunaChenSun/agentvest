"""
Capital Flow Agent

分析资金流向：主力资金、北向资金、龙虎榜。
"""

from datetime import datetime

from loguru import logger

from agents.base import BaseAgent
from data.data_manager import get_data_manager


class CapitalFlowAgent(BaseAgent):
    """资金流 Agent"""

    SYSTEM_PROMPT = """你是一名专业的 A 股资金流向分析师。

你的任务是分析主力资金、北向资金和龙虎榜数据，判断资金动向。

分析维度:
1. 主力资金净流入/流出
2. 北向资金 (沪深港通) 动向
3. 龙虎榜机构席位
4. 综合资金面评分

评分标准:
- 80-100: 强烈资金流入信号
- 60-80: 资金流入信号
- 40-60: 中性
- 20-40: 资金流出信号
- 0-20: 强烈资金流出信号"""

    ANALYSIS_PROMPT = """请分析以下资金流向数据，为候选股票评分：

候选股票池：{stock_codes}

主力资金数据：
{main_flow_data}

北向资金数据：
{north_flow_data}

龙虎榜数据：
{dragon_tiger_data}

板块资金流：
{sector_flow_data}

请以 JSON 格式输出：
{{
  "market_flow_summary": "市场整体资金面描述",
  "north_bound_total": 北向资金合计净买入(亿),
  "stock_scores": [
    {{
      "stock_code": "股票代码",
      "stock_name": "名称",
      "main_net_inflow": 主力净流入(万),
      "north_net_buy": 北向净买入(万),
      "composite_score": 0-100,
      "signal": "strong_inflow|inflow|neutral|outflow|strong_outflow",
      "reason": "评分理由"
    }}
  ],
  "top_inflow": ["资金净流入最大的股票代码"],
  "top_outflow": ["资金净流出最大的股票代码"],
  "sector_flow_ranking": [{{"sector": "板块名", "flow": 净流入金额}}]
}}"""

    async def run(self, context: dict) -> dict:
        """执行资金流分析"""
        dm = get_data_manager()
        today = datetime.now().strftime("%Y-%m-%d")

        market_report = context.get("market_report", {})
        candidate_pool = market_report.get("recommended_pool", [])

        # 获取资金流数据
        north_flow = dm.get_north_flow(today)
        dragon_tiger = dm.get_dragon_tiger(today)
        sector_flow = dm.get_sector_flow()

        # 获取候选股的主力资金
        main_flow_data = []
        for code in candidate_pool[:20]:
            try:
                flow = dm.get_money_flow(code, days=3)
                if not flow.empty:
                    latest = flow.iloc[-1]
                    main_flow_data.append({
                        "stock_code": code,
                        "main_net_inflow": latest.get("main_net_inflow", 0),
                    })
            except Exception:
                continue

        # 格式化数据
        north_text = self._format_df(north_flow, ["stock_code", "stock_name", "net_buy"])
        dragon_text = self._format_df(dragon_tiger, ["stock_code", "stock_name", "net_buy", "reason"])
        sector_text = self._format_df(sector_flow, ["sector_name", "change_pct", "main_net_inflow"])
        main_text = "\n".join(
            f"{d['stock_code']}: 主力净流入 {d['main_net_inflow']:.0f} 万"
            for d in main_flow_data
        ) or "暂无数据"

        prompt = self.ANALYSIS_PROMPT.format(
            stock_codes=", ".join(candidate_pool[:20]) or "暂无",
            main_flow_data=main_text,
            north_flow_data=north_text or "暂无数据",
            dragon_tiger_data=dragon_text or "暂无数据",
            sector_flow_data=sector_text or "暂无数据",
        )

        try:
            result = await self.call_llm(
                self.SYSTEM_PROMPT,
                prompt,
                json_mode=True,
            )
        except Exception as e:
            logger.error(f"[CapitalFlowAgent] LLM 调用失败: {e}")
            result = self._fallback_analysis(
                candidate_pool, main_flow_data, north_flow, dragon_tiger
            )

        result["date"] = today
        return result

    def _format_df(self, df, cols: list[str]) -> str:
        """格式化 DataFrame 为文本"""
        if df.empty:
            return ""
        lines = []
        for _, row in df.head(15).iterrows():
            parts = [f"{col}: {row.get(col, '')}" for col in cols]
            lines.append(" | ".join(parts))
        return "\n".join(lines)

    def _fallback_analysis(
        self, candidates, main_flow, north_flow, dragon_tiger
    ) -> dict:
        """规则兜底"""
        # 北向资金总净买入
        north_total = 0
        if not north_flow.empty and "net_buy" in north_flow.columns:
            north_total = north_flow["net_buy"].sum() / 100000000  # 转亿

        # 主力资金映射
        main_map = {d["stock_code"]: d["main_net_inflow"] for d in main_flow}

        stock_scores = []
        for code in candidates[:20]:
            main_inflow = main_map.get(code, 0)

            # 简单评分
            score = 50  # 基准
            if main_inflow > 0:
                score += min(main_inflow / 1000, 25)
            elif main_inflow < 0:
                score += max(main_inflow / 1000, -25)

            # 北向加分
            if not north_flow.empty:
                north_match = north_flow[north_flow["stock_code"] == code]
                if not north_match.empty:
                    score += 10

            score = max(0, min(100, score))

            if score >= 70:
                signal = "inflow"
            elif score >= 55:
                signal = "neutral"
            else:
                signal = "outflow"

            stock_scores.append({
                "stock_code": code,
                "stock_name": "",
                "main_net_inflow": main_inflow,
                "north_net_buy": 0,
                "composite_score": round(score, 1),
                "signal": signal,
                "reason": "规则评分",
            })

        return {
            "market_flow_summary": f"北向资金净买入 {north_total:.1f} 亿 (规则分析)",
            "north_bound_total": north_total,
            "stock_scores": stock_scores,
            "top_inflow": [s["stock_code"] for s in stock_scores if s["signal"] in ("inflow", "strong_inflow")][:5],
            "top_outflow": [s["stock_code"] for s in stock_scores if s["signal"] in ("outflow", "strong_outflow")][:5],
            "sector_flow_ranking": [],
        }
