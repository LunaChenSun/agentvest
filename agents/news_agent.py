"""
News Analysis Agent

分析财经新闻，输出情感倾向和影响评分。
"""

from datetime import datetime

from loguru import logger

from agents.base import BaseAgent
from data.data_manager import get_data_manager


class NewsAgent(BaseAgent):
    """新闻分析 Agent"""

    SYSTEM_PROMPT = """你是一名专业的 A 股财经新闻分析师。

你的任务是分析新闻对相关股票的影响，输出结构化分析结果。

评估维度:
1. 情感倾向: positive / neutral / negative
2. 影响程度: 0-100 分
3. 影响范围: 哪些股票受影响
4. 关键因素: 影响的核心原因

请保持客观，不要过度解读。"""

    ANALYSIS_PROMPT = """请分析以下财经新闻对 A 股市场的影响：

{news_text}

涉及候选股票：{stock_codes}

请以 JSON 格式输出：
{{
  "overall_sentiment": -1.0 到 1.0,
  "news_items": [
    {{
      "title": "新闻标题",
      "sentiment": "positive|neutral|negative",
      "impact_score": 0-100,
      "affected_stocks": ["股票代码"],
      "reason": "一句话解释",
      "key_factors": ["因素1", "因素2"]
    }}
  ],
  "top_positive": ["最正面的新闻标题"],
  "top_negative": ["最负面的新闻标题"],
  "market_impact": "对大盘的整体影响判断"
}}"""

    async def run(self, context: dict) -> dict:
        """
        执行新闻分析

        Args:
            context: 包含 market_report 的上下文

        Returns:
            NewsReport 序列化后的字典
        """
        dm = get_data_manager()
        today = datetime.now().strftime("%Y-%m-%d")

        # 获取候选股票池
        market_report = context.get("market_report", {})
        candidate_pool = market_report.get("recommended_pool", [])
        candidate_details = market_report.get("candidate_details", [])

        # 构建股票信息映射
        stock_info = {
            c["stock_code"]: c.get("stock_name", "")
            for c in candidate_details
        }

        # 获取新闻
        news_df = dm.get_news(date=today, limit=30)

        if news_df.empty:
            logger.warning("[NewsAgent] 未获取到新闻数据")
            return {
                "date": today,
                "overall_sentiment": 0,
                "news_items": [],
                "top_positive": [],
                "top_negative": [],
                "market_impact": "无新闻数据",
            }

        # 格式化新闻文本
        news_text = self._format_news(news_df)
        stock_codes = ", ".join(candidate_pool[:20])

        # 调用 LLM 分析
        prompt = self.ANALYSIS_PROMPT.format(
            news_text=news_text,
            stock_codes=stock_codes or "暂无候选股票",
        )

        try:
            result = await self.call_llm(
                self.SYSTEM_PROMPT,
                prompt,
                json_mode=True,
            )
        except Exception as e:
            logger.error(f"[NewsAgent] LLM 调用失败: {e}")
            result = self._fallback_analysis(news_df)

        result["date"] = today
        return result

    def _format_news(self, df) -> str:
        """格式化新闻为文本"""
        lines = []
        for i, (_, row) in enumerate(df.iterrows(), 1):
            title = row.get("title", "")
            content = row.get("content", "")[:200]  # 截断
            stocks = row.get("stocks", "")
            lines.append(f"{i}. [{title}] {content} (相关股票: {stocks})")
        return "\n".join(lines)

    def _fallback_analysis(self, df) -> dict:
        """LLM 不可用时的规则兜底"""
        items = []
        for _, row in df.iterrows():
            title = row.get("title", "")
            # 简单关键词情感判断
            positive_words = ["增长", "突破", "利好", "超预期", "上涨", "新高", "利润增长"]
            negative_words = ["下跌", "亏损", "风险", "减持", "违规", "处罚", "暴跌"]

            pos_count = sum(1 for w in positive_words if w in title)
            neg_count = sum(1 for w in negative_words if w in title)

            if pos_count > neg_count:
                sentiment = "positive"
                score = min(60 + pos_count * 10, 90)
            elif neg_count > pos_count:
                sentiment = "negative"
                score = min(60 + neg_count * 10, 90)
            else:
                sentiment = "neutral"
                score = 30

            items.append({
                "title": title,
                "sentiment": sentiment,
                "impact_score": score,
                "affected_stocks": [],
                "reason": f"关键词匹配 ({sentiment})",
                "key_factors": [],
            })

        overall = 0
        if items:
            sentiments = [1 if i["sentiment"] == "positive" else -1 if i["sentiment"] == "negative" else 0 for i in items]
            overall = sum(sentiments) / len(sentiments)

        return {
            "overall_sentiment": overall,
            "news_items": items,
            "top_positive": [i["title"] for i in items if i["sentiment"] == "positive"][:3],
            "top_negative": [i["title"] for i in items if i["sentiment"] == "negative"][:3],
            "market_impact": "规则分析 (LLM 不可用)",
        }
