"""
AgentVest 数据库模型

使用 SQLAlchemy 2.0 定义所有表结构。
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Float, Text, DateTime,
    Index, UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# ── 每日决策 ──
class DailyDecision(Base):
    __tablename__ = "daily_decisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, index=True)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(50))
    action = Column(String(10), nullable=False)          # BUY / SELL / HOLD
    score = Column(Float, default=0)
    position_pct = Column(Float, default=0)
    entry_price = Column(Float)
    stop_loss = Column(Float)
    take_profit = Column(Float)
    holding_days = Column(String(20))
    reasons = Column(Text)        # JSON array
    risks = Column(Text)          # JSON array
    votes = Column(Text)          # JSON: 专家投票详情
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("idx_decisions_date_stock", "date", "stock_code"),
    )


# ── 市场数据缓存 ──
class MarketData(Base):
    __tablename__ = "market_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(50))
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    pre_close = Column(Float)
    change_pct = Column(Float)
    volume = Column(Float)          # 成交量(手)
    amount = Column(Float)          # 成交额(元)
    turnover_rate = Column(Float)   # 换手率
    pe = Column(Float)
    pb = Column(Float)
    total_mv = Column(Float)        # 总市值
    circ_mv = Column(Float)         # 流通市值
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("date", "stock_code", name="uq_market_date_code"),
    )


# ── 新闻分析 ──
class NewsAnalysis(Base):
    __tablename__ = "news_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, index=True)
    news_id = Column(String(100))
    title = Column(Text)
    content = Column(Text)
    sentiment = Column(String(20))       # positive / neutral / negative
    impact_score = Column(Integer)       # 0-100
    affected_stocks = Column(Text)       # JSON array
    reason = Column(Text)
    key_factors = Column(Text)           # JSON array
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ── 公告分析 ──
class AnnouncementAnalysis(Base):
    __tablename__ = "announcement_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, index=True)
    stock_code = Column(String(10))
    stock_name = Column(String(50))
    announcement_type = Column(String(50))
    title = Column(Text)
    overall_assessment = Column(String(20))
    details = Column(Text)               # JSON: 完整分析结果
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ── 资金流 ──
class CapitalFlow(Base):
    __tablename__ = "capital_flow"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(50))
    main_net_inflow = Column(Float)       # 主力净流入(万)
    north_net_buy = Column(Float)         # 北向净买入(万)
    dragon_tiger_net = Column(Float)      # 龙虎榜净买入(万)
    margin_balance_change = Column(Float) # 融资余额变化(万)
    composite_score = Column(Float)       # 综合评分 0-100
    signal = Column(String(30))           # 信号等级
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("idx_flow_date_code", "date", "stock_code"),
    )


# ── 复盘记录 ──
class DailyReflection(Base):
    __tablename__ = "daily_reflection"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, unique=True)
    total_recommended = Column(Integer)
    success_count = Column(Integer)
    fail_count = Column(Integer)
    win_rate = Column(Float)
    avg_return = Column(Float)
    portfolio_return = Column(Float)
    benchmark_return = Column(Float)
    alpha = Column(Float)
    details = Column(Text)               # JSON: 完整复盘
    lessons = Column(Text)               # JSON: 经验教训
    weight_adjustments = Column(Text)    # JSON: 权重调整
    next_day_bias = Column(Text)         # 次日策略倾向
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ── 资金账户 ──
class PortfolioAccount(Base):
    __tablename__ = "portfolio_account"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False, unique=True)
    total_assets = Column(Float)         # 总资产
    cash = Column(Float)                 # 现金
    market_value = Column(Float)         # 持仓市值
    daily_pnl = Column(Float)            # 当日盈亏
    total_pnl = Column(Float)            # 累计盈亏
    total_return = Column(Float)         # 累计收益率
    positions = Column(Text)             # JSON: 持仓明细
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# ── 持仓记录 ──
class Holding(Base):
    __tablename__ = "holdings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False)
    stock_code = Column(String(10), nullable=False)
    stock_name = Column(String(50))
    shares = Column(Integer)
    avg_cost = Column(Float)
    current_price = Column(Float)
    market_value = Column(Float)
    pnl = Column(Float)
    pnl_pct = Column(Float)
    buy_date = Column(String(10))
    status = Column(String(10), default="holding")   # holding / sold
    sell_date = Column(String(10))
    sell_price = Column(Float)
    sell_pnl = Column(Float)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        Index("idx_holdings_status", "status"),
        Index("idx_holdings_code", "stock_code"),
    )


# ── Agent 权重配置 ──
class AgentWeight(Base):
    __tablename__ = "agent_weights"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), nullable=False)
    version = Column(Integer, default=1)
    weights = Column(Text, nullable=False)   # JSON: 各维度权重
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
