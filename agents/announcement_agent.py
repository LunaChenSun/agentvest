"""
Announcement Analysis Agent

分析上市公司公告，提取关键财务指标变化。
"""

from datetime import datetime

from loguru import logger

from agents.base import BaseAgent
from data.data_manager import get_data_manager


class AnnouncementAgent(BaseAgent):
    """公告分析 Agent"""

    SYSTEM_PROMPT = """你是一名专业的上市公司公告分析师。

你的任务是分析公告内容，提取关键财务信息和风险点。

分析维度:
1. 公告类型 (业绩预告/快报/分红/增减持/定增/其他)
2. 财务指标变化 (营收/净利润/现金流)
3. 风险事项
4. 利好因素
5. 综合评估

请保持客观，只基于公告内容分析。"""

    ANALYSIS_PROMPT = """请分析以下上市公司公告：

{announcement_text}

候选股票池：{stock_codes}

请以 JSON 格式输出：
{{
  "announcements": [
    {{
      "stock_code": "股票代码",
      "stock_name": "公司名称",
      "announcement_type": "业绩预告|业绩快报|分红|增减持|定增|其他",
      "title": "公告标题",
      "revenue_change": "增长|下降|持平|未知",
      "revenue_change_pct": "具体百分比或null",
      "net_profit_change": "增长|下降|持平|未知",
      "net_profit_change_pct": "具体百分比或null",
      "cash_flow_status": "positive|negative|neutral|unknown",
      "risk_items": ["风险1"],
      "positive_items": ["利好1"],
      "overall_assessment": "positive|neutral|negative",
      "confidence": 0.0-1.0,
      "reason": "一句话总结"
    }}
  ],
  "positive_stocks": ["利好股票代码"],
  "negative_stocks": ["利空股票代码"],
  "summary": "整体公告分析总结"
}}"""

    async def run(self, context: dict) -> dict:
        """执行公告分析"""
        dm = get_data_manager()
        today = datetime.now().strftime("%Y-%m-%d")

        market_report = context.get("market_report", {})
        candidate_pool = market_report.get("recommended_pool", [])

        # 获取公告
        ann_df = dm.get_announcements(date=today, limit=20)

        if ann_df.empty:
            logger.warning("[AnnouncementAgent] 未获取到公告数据")
            return {
                "date": today,
                "announcements": [],
                "positive_stocks": [],
                "negative_stocks": [],
                "summary": "无公告数据",
            }

        # 格式化公告文本
        ann_text = self._format_announcements(ann_df)
        stock_codes = ", ".join(candidate_pool[:20])

        prompt = self.ANALYSIS_PROMPT.format(
            announcement_text=ann_text,
            stock_codes=stock_codes or "暂无候选股票",
        )

        try:
            result = await self.call_llm(
                self.SYSTEM_PROMPT,
                prompt,
                json_mode=True,
            )
        except Exception as e:
            logger.error(f"[AnnouncementAgent] LLM 调用失败: {e}")
            result = self._fallback_analysis(ann_df)

        result["date"] = today
        return result

    def _format_announcements(self, df) -> str:
        """格式化公告"""
        lines = []
        for i, (_, row) in enumerate(df.iterrows(), 1):
            code = row.get("stock_code", "")
            name = row.get("stock_name", "")
            title = row.get("title", "")
            content = row.get("content", "")[:300]
            lines.append(f"{i}. [{code} {name}] {title}\n{content}")
        return "\n\n".join(lines)

    def _fallback_analysis(self, df) -> dict:
        """规则兜底"""
        items = []
        positive_stocks = []
        negative_stocks = []

        for _, row in df.iterrows():
            title = row.get("title", "")
            code = row.get("stock_code", "")

            positive_words = ["增长", "超预期", "分红", "增持", "回购"]
            negative_words = ["下降", "亏损", "减持", "质押", "处罚"]

            pos = sum(1 for w in positive_words if w in title)
            neg = sum(1 for w in negative_words if w in title)

            if pos > neg:
                assessment = "positive"
                if code:
                    positive_stocks.append(code)
            elif neg > pos:
                assessment = "negative"
                if code:
                    negative_stocks.append(code)
            else:
                assessment = "neutral"

            items.append({
                "stock_code": code,
                "stock_name": row.get("stock_name", ""),
                "announcement_type": "其他",
                "title": title,
                "revenue_change": "未知",
                "revenue_change_pct": None,
                "net_profit_change": "未知",
                "net_profit_change_pct": None,
                "cash_flow_status": "unknown",
                "risk_items": [],
                "positive_items": [],
                "overall_assessment": assessment,
                "confidence": 0.3,
                "reason": f"关键词匹配 ({assessment})",
            })

        return {
            "announcements": items,
            "positive_stocks": positive_stocks,
            "negative_stocks": negative_stocks,
            "summary": f"共分析 {len(items)} 条公告 (规则分析)",
        }
