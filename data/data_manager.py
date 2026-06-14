"""
数据管理器

统一封装数据源访问，业务代码通过此模块获取数据。
自动处理数据源优先级、缓存和降级。
"""

from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
from loguru import logger

from backend.core.config import get_settings
from data.providers.base import DataProvider
from data.providers.tushare_provider import TushareProvider
from data.providers.akshare_provider import AkShareProvider
from data.providers.eastmoney_provider import EastMoneyProvider
from data.providers.sina_provider import SinaProvider
from database.crud import get_db


class DataManager:
    """统一数据访问层"""

    def __init__(self):
        self._providers: dict[str, DataProvider] = {}
        self._cache: dict[str, tuple[float, any]] = {}
        self._cache_ttl = 300  # 5 分钟缓存

    def _init_providers(self):
        """按优先级初始化数据源"""
        settings = get_settings()

        provider_map = {
            "tushare": TushareProvider,
            "akshare": AkShareProvider,
            "eastmoney": EastMoneyProvider,
            "sina": SinaProvider,
        }

        for name in settings.data_sources:
            if name in provider_map and name not in self._providers:
                try:
                    provider = provider_map[name]()
                    self._providers[name] = provider
                    logger.info(f"数据源已注册: {name}")
                except Exception as e:
                    logger.warning(f"数据源 {name} 初始化失败: {e}")

        # 东方财富始终注册 (用于实时数据)
        if "eastmoney" not in self._providers:
            self._providers["eastmoney"] = EastMoneyProvider()

        # 新浪财经作为最终备用
        if "sina" not in self._providers:
            self._providers["sina"] = SinaProvider()

    def _get_provider(self, preferred: str = None) -> DataProvider:
        """获取可用的数据源"""
        if not self._providers:
            self._init_providers()

        if preferred and preferred in self._providers:
            p = self._providers[preferred]
            if p.is_available():
                return p

        for name, p in self._providers.items():
            try:
                if p.is_available():
                    return p
            except Exception:
                continue

        raise RuntimeError("没有可用的数据源")

    def _get_cache_key(self, method: str, *args) -> str:
        return f"{method}:{':'.join(str(a) for a in args)}"

    def _get_from_cache(self, key: str):
        if key in self._cache:
            ts, data = self._cache[key]
            if datetime.now().timestamp() - ts < self._cache_ttl:
                return data
            del self._cache[key]
        return None

    def _set_cache(self, key: str, data):
        self._cache[key] = (datetime.now().timestamp(), data)

    # ── 公共接口 ──

    def get_stock_list(self) -> pd.DataFrame:
        """获取全部 A 股列表"""
        key = self._get_cache_key("stock_list")
        cached = self._get_from_cache(key)
        if cached is not None:
            return cached

        provider = self._get_provider()
        df = provider.get_stock_list()
        self._set_cache(key, df)
        return df

    def get_daily(
        self,
        stock_code: str,
        start_date: str = None,
        end_date: str = None,
        days: int = 60,
    ) -> pd.DataFrame:
        """获取日线行情"""
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")
        if start_date is None:
            start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        key = self._get_cache_key("daily", stock_code, start_date, end_date)
        cached = self._get_from_cache(key)
        if cached is not None:
            return cached

        provider = self._get_provider()
        df = provider.get_daily(stock_code, start_date, end_date)
        if not df.empty:
            self._set_cache(key, df)
        return df

    def get_daily_basic(self, stock_code: str, date: str = None) -> dict:
        """获取基本面数据"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        key = self._get_cache_key("daily_basic", stock_code, date)
        cached = self._get_from_cache(key)
        if cached is not None:
            return cached

        provider = self._get_provider()
        result = provider.get_daily_basic(stock_code, date)
        self._set_cache(key, result)
        return result

    def get_money_flow(
        self,
        stock_code: str,
        days: int = 10,
    ) -> pd.DataFrame:
        """获取资金流数据"""
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        provider = self._get_provider()
        return provider.get_money_flow(stock_code, start_date, end_date)

    def get_north_flow(self, date: str = None) -> pd.DataFrame:
        """获取北向资金 (优先东方财富)"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        # 东方财富的北向数据更全
        em = self._providers.get("eastmoney")
        if em and em.is_available():
            df = em.get_north_flow(date)
            if not df.empty:
                return df

        provider = self._get_provider()
        return provider.get_north_flow(date)

    def get_dragon_tiger(self, date: str = None) -> pd.DataFrame:
        """获取龙虎榜 (优先东方财富)"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        em = self._providers.get("eastmoney")
        if em and em.is_available():
            df = em.get_dragon_tiger(date)
            if not df.empty:
                return df

        provider = self._get_provider()
        return provider.get_dragon_tiger(date)

    def get_sector_flow(self) -> pd.DataFrame:
        """获取板块资金流 (东方财富)"""
        em = self._providers.get("eastmoney")
        if em and em.is_available():
            return em.get_sector_flow()
        return pd.DataFrame()

    def get_realtime_quote(self, stock_codes: list[str]) -> pd.DataFrame:
        """获取实时行情 (东方财富)"""
        em = self._providers.get("eastmoney")
        if em and em.is_available():
            return em.get_realtime_quote(stock_codes)
        return pd.DataFrame()

    def get_news(self, stock_code: str = None, date: str = None, limit: int = 50) -> pd.DataFrame:
        """获取新闻"""
        provider = self._get_provider()
        return provider.get_news(stock_code, date, limit)

    def get_announcements(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        """获取公告"""
        provider = self._get_provider()
        return provider.get_announcements(stock_code, date, limit)

    def get_index_daily(
        self,
        index_code: str = "000300",
        days: int = 30,
    ) -> pd.DataFrame:
        """获取指数日线"""
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

        provider = self._get_provider()
        return provider.get_index_daily(index_code, start_date, end_date)

    def get_sector_list(self) -> pd.DataFrame:
        """获取板块列表"""
        provider = self._get_provider()
        return provider.get_sector_list()

    def get_sector_stocks(self, sector_code: str) -> pd.DataFrame:
        """获取板块成分股"""
        provider = self._get_provider()
        return provider.get_sector_stocks(sector_code)

    def save_market_data_to_db(self, date: str = None):
        """将当日行情存入数据库"""
        if date is None:
            date = datetime.now().strftime("%Y-%m-%d")

        stock_list = self.get_stock_list()
        if stock_list.empty:
            logger.warning("无法获取股票列表")
            return

        provider = self._get_provider()
        db = get_db()
        batch = []

        for _, row in stock_list.iterrows():
            code = row["stock_code"]
            try:
                daily = provider.get_daily(code, date, date)
                if daily.empty:
                    continue
                r = daily.iloc[0]
                basic = provider.get_daily_basic(code, date)
                batch.append({
                    "date": date,
                    "stock_code": code,
                    "stock_name": row.get("stock_name"),
                    "open": r.get("open"),
                    "high": r.get("high"),
                    "low": r.get("low"),
                    "close": r.get("close"),
                    "pre_close": r.get("pre_close"),
                    "change_pct": r.get("change_pct"),
                    "volume": r.get("volume"),
                    "amount": r.get("amount"),
                    "turnover_rate": r.get("turnover_rate") or basic.get("turnover_rate"),
                    "pe": basic.get("pe"),
                    "pb": basic.get("pb"),
                    "total_mv": basic.get("total_mv"),
                    "circ_mv": basic.get("circ_mv"),
                })
            except Exception as e:
                logger.debug(f"获取 {code} 数据失败: {e}")
                continue

        if batch:
            db.save_market_data(batch)
            logger.info(f"已保存 {len(batch)} 条市场数据")

    def clear_cache(self):
        """清空缓存"""
        self._cache.clear()


# 全局单例
_data_manager: Optional[DataManager] = None


def get_data_manager() -> DataManager:
    global _data_manager
    if _data_manager is None:
        _data_manager = DataManager()
    return _data_manager
