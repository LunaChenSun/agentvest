"""
Market Data Agent

负责采集市场数据，生成市场报告和候选股票池。
"""

from datetime import datetime

from loguru import logger
from pydantic import BaseModel

from agents.base import BaseAgent
from data.data_manager import get_data_manager
from data.processors.stock_filter import StockFilter
from data.processors.indicator import TechnicalIndicators


class MarketOverview(BaseModel):
    """大盘概况"""
    sh_index: float = 0
    sh_change_pct: float = 0
    sz_index: float = 0
    sz_change_pct: float = 0
    cyb_index: float = 0
    cyb_change_pct: float = 0
    total_volume: float = 0    # 两市总成交额(亿)
    up_count: int = 0
    down_count: int = 0
    limit_up_count: int = 0
    limit_down_count: int = 0


class StockQuote(BaseModel):
    """个股行情"""
    stock_code: str
    stock_name: str
    price: float = 0
    change_pct: float = 0
    volume: float = 0
    amount: float = 0
    turnover_rate: float = 0
    pe: float = 0
    pb: float = 0
    technical: dict = {}


class SectorInfo(BaseModel):
    """板块信息"""
    sector_name: str
    change_pct: float = 0
    main_net_inflow: float = 0
    leading_stock: str = ""


class MarketReport(BaseModel):
    """市场报告输出"""
    date: str
    overview: MarketOverview
    hot_sectors: list[dict] = []
    top_gainers: list[dict] = []
    top_losers: list[dict] = []
    volume_leaders: list[dict] = []
    recommended_pool: list[str] = []
    candidate_details: list[dict] = []


class MarketAgent(BaseAgent):
    """市场数据 Agent"""

    SYSTEM_PROMPT = """你是一名专业的 A 股市场数据分析师。
你的任务是分析市场行情数据，识别热门板块和有潜力的个股。

分析维度:
1. 大盘走势 (上证、深证、创业板)
2. 板块轮动 (哪些板块在领涨)
3. 量价关系 (放量上涨 vs 缩量下跌)
4. 个股筛选 (量价齐升、突破关键位)

请保持客观，只基于数据分析。"""

    # 热门 A 股兜底列表 (当数据源无法提供股票列表时使用)
    FALLBACK_STOCKS = [
        "600519", "000858", "601318", "600036", "000333",
        "600276", "601888", "300750", "600900", "000001",
        "601398", "600030", "000651", "601012", "600887",
        "002714", "300059", "600585", "601166", "000568",
        "002475", "600309", "000725", "300015", "601899",
        "600000", "000002", "601288", "002304", "600104",
        "300124", "002230", "600031", "000661", "601668",
        "002352", "600690", "300033", "601919", "000538",
    ]

    async def run(self, context: dict) -> dict:
        """
        执行市场分析

        Returns:
            MarketReport 序列化后的字典
        """
        dm = get_data_manager()
        today = datetime.now().strftime("%Y-%m-%d")

        # 1. 获取大盘指数
        overview = await self._get_market_overview(dm)

        # 2. 获取板块资金流
        sector_flow = dm.get_sector_flow()
        hot_sectors = self._parse_sectors(sector_flow)

        # 3. 筛选候选股票
        stock_filter = StockFilter(dm)
        candidates = stock_filter.filter_candidates(today)

        # 如果筛选结果为空，使用兜底列表
        if not candidates:
            logger.warning("[MarketAgent] 筛选结果为空，使用兜底股票列表")
            candidates = self.FALLBACK_STOCKS

        logger.info(f"[MarketAgent] 候选池: {len(candidates)} 只")

        # 4. 获取候选股详情 + 技术指标
        candidate_details = await self._analyze_candidates(dm, candidates[:30])

        # 5. 排序输出
        top_gainers = sorted(
            [c for c in candidate_details if c.get("change_pct", 0) > 0],
            key=lambda x: x.get("change_pct", 0),
            reverse=True,
        )[:10]

        top_losers = sorted(
            [c for c in candidate_details if c.get("change_pct", 0) < 0],
            key=lambda x: x.get("change_pct", 0),
        )[:10]

        volume_leaders = sorted(
            candidate_details,
            key=lambda x: x.get("amount", 0),
            reverse=True,
        )[:10]

        # 6. 综合推荐池 (技术面 + 资金面)
        recommended = self._select_recommended(candidate_details)

        report = MarketReport(
            date=today,
            overview=overview,
            hot_sectors=hot_sectors[:10],
            top_gainers=top_gainers,
            top_losers=top_losers,
            volume_leaders=volume_leaders,
            recommended_pool=[s["stock_code"] for s in recommended],
            candidate_details=candidate_details,
        )

        return report.model_dump()

    async def _get_market_overview(self, dm) -> MarketOverview:
        """获取大盘概况"""
        overview = MarketOverview()

        try:
            # 获取三大指数
            indices = {
                "sh": ("000001", "上证指数"),
                "sz": ("399001", "深证成指"),
                "cyb": ("399006", "创业板指"),
            }

            for key, (code, name) in indices.items():
                try:
                    df = dm.get_index_daily(code, days=5)
                    if not df.empty:
                        latest = df.iloc[-1]
                        setattr(overview, f"{key}_index", latest.get("close", 0))
                        setattr(overview, f"{key}_change_pct", latest.get("change_pct", 0))
                except Exception as e:
                    logger.debug(f"获取 {name} 失败: {e}")

            # 获取实时行情统计
            em = dm._providers.get("eastmoney")
            if em and em.is_available():
                # 使用板块资金流数据估算市场情绪
                sector_flow = dm.get_sector_flow()
                if not sector_flow.empty:
                    up_sectors = len(sector_flow[sector_flow.get("change_pct", pd.Series()) > 0]) if "change_pct" in sector_flow.columns else 0
                    overview.up_count = up_sectors * 50  # 粗略估算
                    overview.down_count = len(sector_flow) * 50 - overview.up_count

        except Exception as e:
            logger.warning(f"获取大盘概况失败: {e}")

        return overview

    def _parse_sectors(self, sector_flow) -> list[dict]:
        """解析板块数据"""
        if sector_flow.empty:
            return []

        sectors = []
        for _, row in sector_flow.iterrows():
            sectors.append({
                "sector_name": row.get("sector_name", ""),
                "change_pct": row.get("change_pct", 0),
                "main_net_inflow": row.get("main_net_inflow", 0),
                "leading_stock": "",
            })

        return sorted(sectors, key=lambda x: x.get("main_net_inflow", 0), reverse=True)

    async def _analyze_candidates(self, dm, codes: list[str]) -> list[dict]:
        """分析候选股票"""
        details = []

        for code in codes:
            try:
                # 获取日线
                df = dm.get_daily(code, days=60)
                if df.empty:
                    continue

                latest = df.iloc[-1]

                # 计算技术指标
                tech = TechnicalIndicators.compute_all(df)

                # 获取基本面
                basic = dm.get_daily_basic(code)

                details.append({
                    "stock_code": code,
                    "stock_name": str(latest.get("stock_name", "")),
                    "price": float(latest.get("close", 0)),
                    "change_pct": float(latest.get("change_pct", 0)),
                    "volume": float(latest.get("volume", 0)),
                    "amount": float(latest.get("amount", 0)),
                    "turnover_rate": float(latest.get("turnover_rate", 0) or 0),
                    "pe": float(basic.get("pe", 0) or 0),
                    "pb": float(basic.get("pb", 0) or 0),
                    "technical": tech,
                })
            except Exception as e:
                logger.debug(f"分析 {code} 失败: {e}")
                continue

        return details

    def _select_recommended(self, candidates: list[dict], top_n: int = 20) -> list[dict]:
        """综合推荐"""
        scored = []

        for c in candidates:
            tech = c.get("technical", {})
            if not tech:
                continue

            score = 0

            # 趋势分 (上升趋势加分)
            if tech.get("trend") == "上升":
                score += 30
            elif tech.get("trend") == "震荡":
                score += 10

            # MACD 信号
            if tech.get("macd_signal") == "金叉":
                score += 25
            elif tech.get("macd_signal") == "多头":
                score += 15

            # RSI
            rsi = tech.get("rsi14", 50)
            if 40 <= rsi <= 60:
                score += 15  # 中性区间
            elif rsi < 30:
                score += 20  # 超卖可能反弹

            # 量比
            vol_ratio = tech.get("volume_ratio", 1)
            if 1.5 <= vol_ratio <= 3:
                score += 15  # 温和放量
            elif vol_ratio > 3:
                score += 5   # 过度放量

            # 换手率
            tr = c.get("turnover_rate", 0)
            if 3 <= tr <= 15:
                score += 10

            c["recommend_score"] = score
            scored.append(c)

        scored.sort(key=lambda x: x.get("recommend_score", 0), reverse=True)
        return scored[:top_n]
