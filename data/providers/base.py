"""
数据源基类

所有数据 Provider 继承此类，统一接口。
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Optional

import pandas as pd


class DataProvider(ABC):
    """数据源基类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """数据源名称"""

    @abstractmethod
    def is_available(self) -> bool:
        """检查数据源是否可用"""

    # ── 行情数据 ──

    @abstractmethod
    def get_daily(
        self,
        stock_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """
        获取日线行情

        返回列: date, open, high, low, close, pre_close, change_pct,
                volume, amount, turnover_rate
        """

    @abstractmethod
    def get_daily_basic(
        self,
        stock_code: str,
        date: str,
    ) -> dict:
        """
        获取基本面数据

        返回: pe, pb, total_mv, circ_mv, turnover_rate 等
        """

    @abstractmethod
    def get_stock_list(self) -> pd.DataFrame:
        """
        获取全部 A 股列表

        返回列: stock_code, stock_name, list_date, market
        """

    # ── 资金流数据 ──

    @abstractmethod
    def get_money_flow(
        self,
        stock_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """
        获取个股资金流

        返回列: date, main_net_inflow, small_net_inflow
        """

    @abstractmethod
    def get_north_flow(self, date: str) -> pd.DataFrame:
        """
        获取北向资金数据

        返回列: stock_code, stock_name, net_buy
        """

    @abstractmethod
    def get_dragon_tiger(self, date: str) -> pd.DataFrame:
        """
        获取龙虎榜数据

        返回列: stock_code, stock_name, net_buy, reason
        """

    # ── 新闻数据 ──

    @abstractmethod
    def get_news(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 50,
    ) -> pd.DataFrame:
        """
        获取财经新闻

        返回列: news_id, title, content, publish_time, stocks
        """

    # ── 公告数据 ──

    @abstractmethod
    def get_announcements(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        """
        获取上市公司公告

        返回列: stock_code, stock_name, title, content, ann_date, ann_type
        """

    # ── 指数数据 ──

    @abstractmethod
    def get_index_daily(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        """
        获取指数日线

        返回列: date, open, high, low, close, change_pct, volume, amount
        """

    # ── 板块数据 ──

    @abstractmethod
    def get_sector_list(self) -> pd.DataFrame:
        """
        获取板块列表

        返回列: sector_code, sector_name, sector_type
        """

    @abstractmethod
    def get_sector_stocks(self, sector_code: str) -> pd.DataFrame:
        """
        获取板块成分股

        返回列: stock_code, stock_name
        """

    # ── 工具方法 ──

    @staticmethod
    def normalize_stock_code(code: str) -> str:
        """
        统一股票代码格式为 6 位纯数字

        600519.SH → 600519
        sh600519 → 600519
        """
        code = code.strip().upper()
        for suffix in [".SH", ".SZ", ".BJ"]:
            code = code.replace(suffix, "")
        for prefix in ["SH", "SZ", "BJ"]:
            if code.startswith(prefix):
                code = code[len(prefix):]
        return code.zfill(6)

    @staticmethod
    def normalize_date(date: str) -> str:
        """统一日期格式为 YYYY-MM-DD"""
        date = date.strip().replace("/", "-")
        if len(date) == 8:  # 20260602
            date = f"{date[:4]}-{date[4:6]}-{date[6:]}"
        return date

    @staticmethod
    def today() -> str:
        return datetime.now().strftime("%Y-%m-%d")

    @staticmethod
    def days_ago(n: int) -> str:
        from datetime import timedelta
        return (datetime.now() - timedelta(days=n)).strftime("%Y-%m-%d")
