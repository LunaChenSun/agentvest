"""
Reflection Agent

每日复盘：对比昨日推荐 vs 今日结果，分析偏差，调整权重。
"""

from datetime import datetime, timedelta

from loguru import logger

from agents.base import BaseAgent
from data.data_manager import get_data_manager
from database.crud import get_db


class ReflectionAgent(BaseAgent):
    """复盘 Agent"""

    SYSTEM_PROMPT = """你是一名投资策略复盘分析师。

你的任务是:
1. 对比昨日推荐与今日实际表现
2. 分析成功/失败原因
3. 提出改进建议
4. 调整各维度权重

评估标准:
- 推荐买入后上涨 → 成功
- 推荐买入后下跌 → 失败
- 推荐观望后大涨 → 错过 (部分失败)
- 推荐卖出后下跌 → 成功"""

    REFLECTION_PROMPT = """请对以下投资决策进行复盘分析：

昨日推荐:
{yesterday_decisions}

今日行情结果:
{today_results}

当前权重配置:
{current_weights}

历史复盘经验:
{history_lessons}

请以 JSON 格式输出复盘结果：
{{
  "total_recommended": 推荐总数,
  "success_count": 成功数,
  "fail_count": 失败数,
  "win_rate": 胜率(0-1),
  "avg_return": 平均收益率,
  "portfolio_return": 组合收益率,
  "benchmark_return": 基准收益率(沪深300),
  "alpha": 超额收益,
  "stock_reviews": [
    {{
      "stock_code": "股票代码",
      "stock_name": "名称",
      "yesterday_action": "昨日推荐动作",
      "yesterday_price": 昨日推荐价,
      "today_price": 今日价格,
      "actual_return": 实际收益率,
      "result": "success|partial|fail",
      "accuracy_score": 0-1,
      "deviation_reasons": ["偏差原因1"],
      "improvement": ["改进建议1"]
    }}
  ],
  "lessons_learned": ["经验教训1", "经验教训2"],
  "weight_adjustments": {{
    "technical": 新权重,
    "fundamental": 新权重,
    "sentiment": 新权重,
    "risk": 新权重
  }},
  "next_day_bias": "次日策略倾向描述"
}}"""

    async def run(self, context: dict) -> dict:
        """执行复盘"""
        dm = get_data_manager()
        db = get_db()
        today = datetime.now().strftime("%Y-%m-%d")
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

        # 获取昨日决策
        yesterday_decisions = db.get_decisions_by_date(yesterday)
        if not yesterday_decisions:
            logger.info("[ReflectionAgent] 昨日无决策记录，跳过复盘")
            return self._empty_result(today)

        # 获取今日行情
        stock_codes = [d["stock_code"] for d in yesterday_decisions]
        today_results = self._get_today_results(dm, stock_codes)

        # 获取当前权重
        current_weights = db.get_latest_weights() or {
            "technical": 0.25,
            "fundamental": 0.30,
            "sentiment": 0.25,
            "risk": 0.20,
        }

        # 获取历史经验
        reflections = db.get_reflections(days=14)
        history_lessons = []
        for r in reflections:
            history_lessons.extend(r.get("lessons", []))
        history_lessons = history_lessons[-10:]  # 最近 10 条

        # 格式化
        yesterday_text = self._format_decisions(yesterday_decisions)
        results_text = self._format_results(today_results)
        weights_text = str(current_weights)
        lessons_text = "\n".join(f"- {l}" for l in history_lessons) or "暂无历史经验"

        prompt = self.REFLECTION_PROMPT.format(
            yesterday_decisions=yesterday_text,
            today_results=results_text,
            current_weights=weights_text,
            history_lessons=lessons_text,
        )

        try:
            result = await self.call_llm(
                self.SYSTEM_PROMPT,
                prompt,
                json_mode=True,
            )
        except Exception as e:
            logger.error(f"[ReflectionAgent] LLM 失败: {e}")
            result = self._rule_based_reflection(
                yesterday_decisions, today_results, current_weights
            )

        result["date"] = today

        # 保存复盘结果
        try:
            db.save_reflection(today, result)

            # 更新权重
            new_weights = result.get("weight_adjustments")
            if new_weights:
                version = len(reflections) + 1
                db.save_weights(today, new_weights, version)
                logger.info(f"[ReflectionAgent] 权重已更新 v{version}: {new_weights}")
        except Exception as e:
            logger.error(f"[ReflectionAgent] 保存失败: {e}")

        return result

    def _get_today_results(self, dm, stock_codes: list[str]) -> list[dict]:
        """获取今日行情结果"""
        results = []
        for code in stock_codes:
            try:
                df = dm.get_daily(code, days=3)
                if df.empty:
                    continue
                latest = df.iloc[-1]
                results.append({
                    "stock_code": code,
                    "stock_name": str(latest.get("stock_name", "")),
                    "today_price": float(latest.get("close", 0)),
                    "change_pct": float(latest.get("change_pct", 0)),
                })
            except Exception:
                continue
        return results

    def _rule_based_reflection(
        self, yesterday_decisions, today_results, current_weights
    ) -> dict:
        """规则兜底复盘"""
        result_map = {r["stock_code"]: r for r in today_results}

        success = 0
        fail = 0
        total_return = 0
        stock_reviews = []

        for d in yesterday_decisions:
            code = d["stock_code"]
            action = d["action"]
            entry_price = d.get("entry_price", 0)
            result = result_map.get(code, {})
            today_price = result.get("today_price", 0)
            change_pct = result.get("change_pct", 0)

            if entry_price > 0 and today_price > 0:
                actual_return = (today_price - entry_price) / entry_price * 100
            else:
                actual_return = change_pct

            # 判断成功/失败
            if action == "BUY":
                if actual_return > 0:
                    outcome = "success"
                    success += 1
                elif actual_return < -2:
                    outcome = "fail"
                    fail += 1
                else:
                    outcome = "partial"
            elif action == "SELL":
                if actual_return < 0:
                    outcome = "success"
                    success += 1
                else:
                    outcome = "fail"
                    fail += 1
            else:  # HOLD
                outcome = "partial"

            total_return += actual_return

            stock_reviews.append({
                "stock_code": code,
                "stock_name": d.get("stock_name", ""),
                "yesterday_action": action,
                "yesterday_price": entry_price,
                "today_price": today_price,
                "actual_return": round(actual_return, 2),
                "result": outcome,
                "accuracy_score": 1.0 if outcome == "success" else 0.5 if outcome == "partial" else 0.0,
                "deviation_reasons": [],
                "improvement": [],
            })

        total = len(yesterday_decisions)
        win_rate = success / total if total > 0 else 0
        avg_return = total_return / total if total > 0 else 0

        return {
            "total_recommended": total,
            "success_count": success,
            "fail_count": fail,
            "win_rate": round(win_rate, 3),
            "avg_return": round(avg_return, 2),
            "portfolio_return": round(avg_return, 2),
            "benchmark_return": 0,
            "alpha": round(avg_return, 2),
            "stock_reviews": stock_reviews,
            "lessons_learned": [
                f"胜率 {win_rate:.0%}，平均收益 {avg_return:.2f}%",
                "权重未调整 (规则引擎)",
            ],
            "weight_adjustments": current_weights,
            "next_day_bias": "维持当前策略",
        }

    def _format_decisions(self, decisions: list) -> str:
        lines = []
        for d in decisions:
            lines.append(
                f"- {d['stock_code']} {d.get('stock_name', '')} | "
                f"动作: {d['action']} | 评分: {d.get('score', 0)} | "
                f"入场价: {d.get('entry_price', 'N/A')}"
            )
        return "\n".join(lines) or "暂无"

    def _format_results(self, results: list) -> str:
        lines = []
        for r in results:
            lines.append(
                f"- {r['stock_code']} {r.get('stock_name', '')} | "
                f"今日价格: {r.get('today_price', 0)} | "
                f"涨跌: {r.get('change_pct', 0):.2f}%"
            )
        return "\n".join(lines) or "暂无"

    def _empty_result(self, date: str) -> dict:
        return {
            "date": date,
            "total_recommended": 0,
            "success_count": 0,
            "fail_count": 0,
            "win_rate": 0,
            "avg_return": 0,
            "portfolio_return": 0,
            "benchmark_return": 0,
            "alpha": 0,
            "stock_reviews": [],
            "lessons_learned": ["昨日无决策"],
            "weight_adjustments": {},
            "next_day_bias": "无",
        }
