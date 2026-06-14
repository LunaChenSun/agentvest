"""
股票筛选器

从全市场中筛选出候选股票池。
"""

from datetime import datetime, timedelta

import pandas as pd
from loguru import logger

from backend.core.config import get_settings


class StockFilter:
    """股票筛选器"""

    def __init__(self, data_manager):
        self.dm = data_manager
        self.settings = get_settings()

    def filter_candidates(self, date: str = None) -> list[str]:
        """
        筛选候选股票池

        筛选条件:
        1. 排除 ST 股票
        2. 排除上市不足 60 天
        3. 排除日均成交额 < 5000 万
        4. 按量价齐升 + 板块热度排序
        5. 返回 Top N 股票代码

        Returns:
            候选股票代码列表
        """
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        # 获取股票列表
        stock_list = self.dm.get_stock_list()
        if stock_list.empty:
            logger.warning("股票列表为空")
            return []

        # 条件 1: 排除 ST
        mask = ~stock_list["stock_name"].str.contains("ST|退", na=False)
        stock_list = stock_list[mask]

        # 条件 2: 排除上市不足 N 天
        min_days = self.settings.MIN_LISTING_DAYS
        cutoff = (datetime.now() - timedelta(days=min_days)).strftime("%Y%m%d")
        if "list_date" in stock_list.columns:
            stock_list = stock_list[
                stock_list["list_date"].fillna("20000101") <= cutoff
            ]

        # 获取实时行情进行筛选
        codes = stock_list["stock_code"].tolist()

        # 分批获取 (每批 50)
        all_quotes = []
        for i in range(0, len(codes), 50):
            batch = codes[i:i+50]
            quotes = self.dm.get_realtime_quote(batch)
            if not quotes.empty:
                all_quotes.append(quotes)

        if not all_quotes:
            logger.warning("无法获取实时行情")
            return codes[:self.settings.CANDIDATE_POOL_SIZE]

        df = pd.concat(all_quotes, ignore_index=True)

        # 条件 3: 排除成交额不足
        if "amount" in df.columns:
            min_amount = self.settings.MIN_DAILY_AMOUNT * 10000  # 转为元
            df = df[df["amount"].fillna(0) >= min_amount]

        # 排除停牌 (价格为 0 或 None)
        if "price" in df.columns:
            df = df[df["price"].fillna(0) > 0]

        # 排除涨跌幅异常 (> 20%, 可能是新股)
        if "change_pct" in df.columns:
            df = df[
                (df["change_pct"].fillna(0).abs() <= 20)
                | (df["change_pct"].isna())
            ]

        # 综合排序: 换手率 + 涨跌幅 + 成交额
        df["composite_score"] = 0.0
        if "turnover_rate" in df.columns:
            df["composite_score"] += df["turnover_rate"].fillna(0).rank(pct=True) * 40
        if "change_pct" in df.columns:
            df["composite_score"] += df["change_pct"].fillna(0).rank(pct=True) * 30
        if "amount" in df.columns:
            df["composite_score"] += df["amount"].fillna(0).rank(pct=True) * 30

        df = df.sort_values("composite_score", ascending=False)

        # 取 Top N
        pool_size = self.settings.CANDIDATE_POOL_SIZE
        candidates = df.head(pool_size)["stock_code"].tolist()

        logger.info(f"候选股票池: {len(candidates)} 只")
        return candidates

    def filter_by_volume_price(self, stock_codes: list[str], days: int = 5) -> list[str]:
        """
        量价齐升筛选

        条件:
        - 近 N 日成交量递增
        - 近 N 日收盘价递增
        """
        passed = []

        for code in stock_codes:
            try:
                df = self.dm.get_daily(code, days=days + 5)
                if df.empty or len(df) < days:
                    continue

                recent = df.tail(days)

                # 量价齐升
                vol_increasing = all(
                    recent.iloc[i]["volume"] >= recent.iloc[i-1]["volume"]
                    for i in range(1, len(recent))
                )
                price_increasing = all(
                    recent.iloc[i]["close"] >= recent.iloc[i-1]["close"]
                    for i in range(1, len(recent))
                )

                if vol_increasing and price_increasing:
                    passed.append(code)
            except Exception:
                continue

        return passed

    def filter_by_sector_hot(self, stock_codes: list[str], top_sectors: int = 10) -> list[str]:
        """
        板块热度筛选

        优先保留热门板块中的股票
        """
        try:
            sector_flow = self.dm.get_sector_flow()
            if sector_flow.empty:
                return stock_codes

            # 取资金流入最多的板块
            hot_sectors = sector_flow.head(top_sectors)["sector_name"].tolist()

            # 获取热门板块成分股
            hot_stocks = set()
            for sector in hot_sectors[:5]:  # 只查前 5 个板块
                try:
                    sector_stocks = self.dm.get_sector_stocks(sector)
                    hot_stocks.update(sector_stocks["stock_code"].tolist())
                except Exception:
                    continue

            # 优先返回热门板块中的股票
            in_hot = [c for c in stock_codes if c in hot_stocks]
            not_in_hot = [c for c in stock_codes if c not in hot_stocks]

            return in_hot + not_in_hot
        except Exception:
            return stock_codes
