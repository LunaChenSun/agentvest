"""
AgentVest 数据库 CRUD 操作

封装所有数据库读写，业务代码不直接操作 Session。
"""

import json
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import create_engine, desc
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import get_settings
from database.models import (
    Base, DailyDecision, MarketData, NewsAnalysis,
    AnnouncementAnalysis, CapitalFlow, DailyReflection,
    PortfolioAccount, Holding, AgentWeight,
)


class Database:
    """数据库操作封装"""

    def __init__(self, db_url: str = None):
        settings = get_settings()
        self.engine = create_engine(
            db_url or settings.db_url,
            echo=settings.DEBUG,
            connect_args={"check_same_thread": False},
        )
        self.SessionLocal = sessionmaker(bind=self.engine)

    def create_all(self):
        """创建所有表"""
        Base.metadata.create_all(self.engine)

    def get_session(self) -> Session:
        return self.SessionLocal()

    # ── DailyDecision ──

    def save_decisions(self, date: str, decisions: list[dict]):
        """保存每日决策"""
        with self.get_session() as session:
            for d in decisions:
                record = DailyDecision(
                    date=date,
                    stock_code=d["stock_code"],
                    stock_name=d.get("stock_name"),
                    action=d["action"],
                    score=d.get("score", 0),
                    position_pct=d.get("position_pct", 0),
                    entry_price=d.get("entry_price"),
                    stop_loss=d.get("stop_loss"),
                    take_profit=d.get("take_profit"),
                    holding_days=d.get("holding_days"),
                    reasons=json.dumps(d.get("reasons", []), ensure_ascii=False),
                    risks=json.dumps(d.get("risks", []), ensure_ascii=False),
                    votes=json.dumps(d.get("votes", {}), ensure_ascii=False),
                )
                session.add(record)
            session.commit()

    def get_decisions_by_date(self, date: str) -> list[dict]:
        """获取指定日期的决策"""
        with self.get_session() as session:
            rows = (
                session.query(DailyDecision)
                .filter(DailyDecision.date == date)
                .order_by(desc(DailyDecision.score))
                .all()
            )
            return [self._decision_to_dict(r) for r in rows]

    def get_today_decisions(self) -> list[dict]:
        """获取今日决策"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self.get_decisions_by_date(today)

    def get_recent_decisions(self, days: int = 7) -> list[dict]:
        """获取最近 N 天的决策"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with self.get_session() as session:
            rows = (
                session.query(DailyDecision)
                .filter(DailyDecision.date >= start)
                .order_by(desc(DailyDecision.date), desc(DailyDecision.score))
                .all()
            )
            return [self._decision_to_dict(r) for r in rows]

    def _decision_to_dict(self, r: DailyDecision) -> dict:
        return {
            "id": r.id,
            "date": r.date,
            "stock_code": r.stock_code,
            "stock_name": r.stock_name,
            "action": r.action,
            "score": r.score,
            "position_pct": r.position_pct,
            "entry_price": r.entry_price,
            "stop_loss": r.stop_loss,
            "take_profit": r.take_profit,
            "holding_days": r.holding_days,
            "reasons": json.loads(r.reasons) if r.reasons else [],
            "risks": json.loads(r.risks) if r.risks else [],
            "votes": json.loads(r.votes) if r.votes else {},
        }

    # ── MarketData ──

    def save_market_data(self, records: list[dict]):
        """批量保存市场数据"""
        with self.get_session() as session:
            for r in records:
                existing = (
                    session.query(MarketData)
                    .filter(
                        MarketData.date == r["date"],
                        MarketData.stock_code == r["stock_code"],
                    )
                    .first()
                )
                if existing:
                    for k, v in r.items():
                        if hasattr(existing, k) and k not in ("date", "stock_code"):
                            setattr(existing, k, v)
                else:
                    session.add(MarketData(**r))
            session.commit()

    def get_market_data(self, date: str, stock_code: str = None) -> list[dict]:
        """获取市场数据"""
        with self.get_session() as session:
            q = session.query(MarketData).filter(MarketData.date == date)
            if stock_code:
                q = q.filter(MarketData.stock_code == stock_code)
            return [
                {
                    "date": r.date,
                    "stock_code": r.stock_code,
                    "stock_name": r.stock_name,
                    "open": r.open,
                    "high": r.high,
                    "low": r.low,
                    "close": r.close,
                    "pre_close": r.pre_close,
                    "change_pct": r.change_pct,
                    "volume": r.volume,
                    "amount": r.amount,
                    "turnover_rate": r.turnover_rate,
                    "pe": r.pe,
                    "pb": r.pb,
                }
                for r in q.all()
            ]

    # ── NewsAnalysis ──

    def save_news_analysis(self, date: str, items: list[dict]):
        """保存新闻分析"""
        with self.get_session() as session:
            for item in items:
                session.add(NewsAnalysis(
                    date=date,
                    news_id=item.get("news_id"),
                    title=item.get("title"),
                    content=item.get("content"),
                    sentiment=item.get("sentiment"),
                    impact_score=item.get("impact_score"),
                    affected_stocks=json.dumps(item.get("affected_stocks", []), ensure_ascii=False),
                    reason=item.get("reason"),
                    key_factors=json.dumps(item.get("key_factors", []), ensure_ascii=False),
                ))
            session.commit()

    def get_news_by_date(self, date: str) -> list[dict]:
        """获取指定日期新闻分析"""
        with self.get_session() as session:
            rows = (
                session.query(NewsAnalysis)
                .filter(NewsAnalysis.date == date)
                .order_by(desc(NewsAnalysis.impact_score))
                .all()
            )
            return [
                {
                    "news_id": r.news_id,
                    "title": r.title,
                    "sentiment": r.sentiment,
                    "impact_score": r.impact_score,
                    "affected_stocks": json.loads(r.affected_stocks) if r.affected_stocks else [],
                    "reason": r.reason,
                    "key_factors": json.loads(r.key_factors) if r.key_factors else [],
                }
                for r in rows
            ]

    # ── AnnouncementAnalysis ──

    def save_announcements(self, date: str, items: list[dict]):
        """保存公告分析"""
        with self.get_session() as session:
            for item in items:
                session.add(AnnouncementAnalysis(
                    date=date,
                    stock_code=item.get("stock_code"),
                    stock_name=item.get("stock_name"),
                    announcement_type=item.get("announcement_type"),
                    title=item.get("title"),
                    overall_assessment=item.get("overall_assessment"),
                    details=json.dumps(item, ensure_ascii=False),
                ))
            session.commit()

    # ── CapitalFlow ──

    def save_capital_flow(self, date: str, items: list[dict]):
        """保存资金流数据"""
        with self.get_session() as session:
            for item in items:
                session.add(CapitalFlow(
                    date=date,
                    stock_code=item["stock_code"],
                    stock_name=item.get("stock_name"),
                    main_net_inflow=item.get("main_net_inflow"),
                    north_net_buy=item.get("north_net_buy"),
                    dragon_tiger_net=item.get("dragon_tiger_net"),
                    margin_balance_change=item.get("margin_balance_change"),
                    composite_score=item.get("composite_score"),
                    signal=item.get("signal"),
                ))
            session.commit()

    # ── DailyReflection ──

    def save_reflection(self, date: str, reflection: dict):
        """保存复盘记录"""
        with self.get_session() as session:
            existing = session.query(DailyReflection).filter(DailyReflection.date == date).first()
            if existing:
                for k, v in reflection.items():
                    if k == "details":
                        existing.details = json.dumps(v, ensure_ascii=False)
                    elif k == "lessons":
                        existing.lessons = json.dumps(v, ensure_ascii=False)
                    elif k == "weight_adjustments":
                        existing.weight_adjustments = json.dumps(v, ensure_ascii=False)
                    elif hasattr(existing, k):
                        setattr(existing, k, v)
            else:
                session.add(DailyReflection(
                    date=date,
                    total_recommended=reflection.get("total_recommended"),
                    success_count=reflection.get("success_count"),
                    fail_count=reflection.get("fail_count"),
                    win_rate=reflection.get("win_rate"),
                    avg_return=reflection.get("avg_return"),
                    portfolio_return=reflection.get("portfolio_return"),
                    benchmark_return=reflection.get("benchmark_return"),
                    alpha=reflection.get("alpha"),
                    details=json.dumps(reflection.get("details", []), ensure_ascii=False),
                    lessons=json.dumps(reflection.get("lessons", []), ensure_ascii=False),
                    weight_adjustments=json.dumps(reflection.get("weight_adjustments", {}), ensure_ascii=False),
                    next_day_bias=reflection.get("next_day_bias", ""),
                ))
            session.commit()

    def get_reflections(self, days: int = 30) -> list[dict]:
        """获取最近 N 天复盘"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with self.get_session() as session:
            rows = (
                session.query(DailyReflection)
                .filter(DailyReflection.date >= start)
                .order_by(desc(DailyReflection.date))
                .all()
            )
            return [
                {
                    "date": r.date,
                    "total_recommended": r.total_recommended,
                    "success_count": r.success_count,
                    "fail_count": r.fail_count,
                    "win_rate": r.win_rate,
                    "avg_return": r.avg_return,
                    "portfolio_return": r.portfolio_return,
                    "benchmark_return": r.benchmark_return,
                    "alpha": r.alpha,
                    "details": json.loads(r.details) if r.details else [],
                    "lessons": json.loads(r.lessons) if r.lessons else [],
                    "weight_adjustments": json.loads(r.weight_adjustments) if r.weight_adjustments else {},
                    "next_day_bias": r.next_day_bias or "",
                }
                for r in rows
            ]

    # ── PortfolioAccount ──

    def save_portfolio(self, date: str, portfolio: dict):
        """保存每日账户快照"""
        with self.get_session() as session:
            existing = session.query(PortfolioAccount).filter(PortfolioAccount.date == date).first()
            if existing:
                for k, v in portfolio.items():
                    if k == "positions":
                        existing.positions = json.dumps(v, ensure_ascii=False)
                    elif hasattr(existing, k):
                        setattr(existing, k, v)
            else:
                session.add(PortfolioAccount(
                    date=date,
                    total_assets=portfolio.get("total_assets"),
                    cash=portfolio.get("cash"),
                    market_value=portfolio.get("market_value"),
                    daily_pnl=portfolio.get("daily_pnl"),
                    total_pnl=portfolio.get("total_pnl"),
                    total_return=portfolio.get("total_return"),
                    positions=json.dumps(portfolio.get("positions", []), ensure_ascii=False),
                ))
            session.commit()

    def get_portfolio_history(self, days: int = 90) -> list[dict]:
        """获取资金曲线"""
        start = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        with self.get_session() as session:
            rows = (
                session.query(PortfolioAccount)
                .filter(PortfolioAccount.date >= start)
                .order_by(PortfolioAccount.date)
                .all()
            )
            return [
                {
                    "date": r.date,
                    "total_assets": r.total_assets,
                    "cash": r.cash,
                    "market_value": r.market_value,
                    "daily_pnl": r.daily_pnl,
                    "total_pnl": r.total_pnl,
                    "total_return": r.total_return,
                    "positions": json.loads(r.positions) if r.positions else [],
                }
                for r in rows
            ]

    def get_latest_portfolio(self) -> Optional[dict]:
        """获取最新账户状态"""
        with self.get_session() as session:
            r = (
                session.query(PortfolioAccount)
                .order_by(desc(PortfolioAccount.date))
                .first()
            )
            if not r:
                return None
            return {
                "date": r.date,
                "total_assets": r.total_assets,
                "cash": r.cash,
                "market_value": r.market_value,
                "daily_pnl": r.daily_pnl,
                "total_pnl": r.total_pnl,
                "total_return": r.total_return,
                "positions": json.loads(r.positions) if r.positions else [],
            }

    # ── Holding ──

    def add_holding(self, holding: dict):
        """新增持仓"""
        with self.get_session() as session:
            session.add(Holding(
                date=holding["date"],
                stock_code=holding["stock_code"],
                stock_name=holding.get("stock_name"),
                shares=holding["shares"],
                avg_cost=holding["avg_cost"],
                current_price=holding.get("current_price"),
                market_value=holding.get("market_value"),
                pnl=holding.get("pnl"),
                pnl_pct=holding.get("pnl_pct"),
                buy_date=holding.get("buy_date"),
                status="holding",
            ))
            session.commit()

    def update_holding(self, stock_code: str, updates: dict):
        """更新持仓"""
        with self.get_session() as session:
            h = (
                session.query(Holding)
                .filter(Holding.stock_code == stock_code, Holding.status == "holding")
                .first()
            )
            if h:
                for k, v in updates.items():
                    if hasattr(h, k):
                        setattr(h, k, v)
                session.commit()

    def get_active_holdings(self) -> list[dict]:
        """获取当前持仓"""
        with self.get_session() as session:
            rows = (
                session.query(Holding)
                .filter(Holding.status == "holding")
                .all()
            )
            return [
                {
                    "id": r.id,
                    "stock_code": r.stock_code,
                    "stock_name": r.stock_name,
                    "shares": r.shares,
                    "avg_cost": r.avg_cost,
                    "current_price": r.current_price,
                    "market_value": r.market_value,
                    "pnl": r.pnl,
                    "pnl_pct": r.pnl_pct,
                    "buy_date": r.buy_date,
                }
                for r in rows
            ]

    # ── AgentWeight ──

    def save_weights(self, date: str, weights: dict, version: int = 1):
        """保存权重配置"""
        with self.get_session() as session:
            session.add(AgentWeight(
                date=date,
                version=version,
                weights=json.dumps(weights, ensure_ascii=False),
            ))
            session.commit()

    def get_latest_weights(self) -> Optional[dict]:
        """获取最新权重配置"""
        with self.get_session() as session:
            r = (
                session.query(AgentWeight)
                .order_by(desc(AgentWeight.date), desc(AgentWeight.version))
                .first()
            )
            if r:
                return json.loads(r.weights)
            return None


# 全局数据库实例
_db: Optional[Database] = None


def get_db() -> Database:
    """获取数据库单例"""
    global _db
    if _db is None:
        _db = Database()
    return _db
