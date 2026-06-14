"""
Tushare 数据源

优先级最高的 A 股数据源。
"""

import time
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd

from backend.core.config import get_settings
from data.providers.base import DataProvider


class TushareProvider(DataProvider):
    """Tushare Pro 数据源"""

    def __init__(self):
        self._pro = None

    @property
    def name(self) -> str:
        return "tushare"

    def _get_pro(self):
        """延迟初始化 Tushare Pro API"""
        if self._pro is None:
            try:
                import tushare as ts
                settings = get_settings()
                ts.set_token(settings.TUSHARE_TOKEN)
                self._pro = ts.pro_api()
            except Exception:
                return None
        return self._pro

    def is_available(self) -> bool:
        settings = get_settings()
        if not settings.TUSHARE_TOKEN:
            return False
        try:
            pro = self._get_pro()
            if pro is None:
                return False
            # 测试连接
            pro.trade_cal.exchange='SSE'
            pro.trade_cal(start_date='20260101', end_date='20260101')
            return True
        except Exception:
            return False

    def _throttle(self):
        """Tushare 限流保护"""
        time.sleep(0.3)

    def _to_str_date(self, date: str) -> str:
        """YYYY-MM-DD → YYYYMMDD"""
        return date.replace("-", "")

    # ── 行情数据 ──

    def get_daily(
        self,
        stock_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        pro = self._get_pro()
        code = self.normalize_stock_code(stock_code)
        ts_code = self._to_ts_code(code)

        self._throttle()
        df = pro.daily(
            ts_code=ts_code,
            start_date=self._to_str_date(start_date),
            end_date=self._to_str_date(end_date),
        )

        if df is None or df.empty:
            return pd.DataFrame()

        return self._rename_daily_columns(df)

    def get_daily_basic(
        self,
        stock_code: str,
        date: str,
    ) -> dict:
        pro = self._get_pro()
        code = self.normalize_stock_code(stock_code)
        ts_code = self._to_ts_code(code)

        self._throttle()
        df = pro.daily_basic(
            ts_code=ts_code,
            trade_date=self._to_str_date(date),
            fields='ts_code,trade_date,pe,pb,ps,total_mv,circ_mv,turnover_rate',
        )

        if df is None or df.empty:
            return {}

        row = df.iloc[0]
        return {
            "pe": row.get("pe"),
            "pb": row.get("pb"),
            "ps": row.get("ps"),
            "total_mv": row.get("total_mv"),  # 万元
            "circ_mv": row.get("circ_mv"),      # 万元
            "turnover_rate": row.get("turnover_rate"),
        }

    def get_stock_list(self) -> pd.DataFrame:
        pro = self._get_pro()

        self._throttle()
        df = pro.stock_basic(
            exchange='',
            list_status='L',
            fields='ts_code,symbol,name,area,industry,market,list_date',
        )

        if df is None or df.empty:
            return pd.DataFrame()

        df = df.rename(columns={
            "ts_code": "ts_code",
            "symbol": "stock_code",
            "name": "stock_name",
            "list_date": "list_date",
        })
        # 添加纯数字代码
        df["stock_code"] = df["stock_code"].apply(self.normalize_stock_code)
        return df

    # ── 资金流 ──

    def get_money_flow(
        self,
        stock_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        pro = self._get_pro()
        code = self.normalize_stock_code(stock_code)
        ts_code = self._to_ts_code(code)

        self._throttle()
        df = pro.moneyflow(
            ts_code=ts_code,
            start_date=self._to_str_date(start_date),
            end_date=self._to_str_date(end_date),
        )

        if df is None or df.empty:
            return pd.DataFrame()

        # 计算主力净流入 (大单+超大单)
        df["main_net_inflow"] = (
            df.get("buy_elg_amount", 0) - df.get("sell_elg_amount", 0)
            + df.get("buy_lg_amount", 0) - df.get("sell_lg_amount", 0)
        )
        df["date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y-%m-%d")
        return df[["date", "main_net_inflow"]]

    def get_north_flow(self, date: str) -> pd.DataFrame:
        pro = self._get_pro()
        trade_date = self._to_str_date(date)

        self._throttle()
        try:
            df = pro.hsgt_top10(
                trade_date=trade_date,
                market_type="1",  # 沪股通
            )
            df2 = pro.hsgt_top10(
                trade_date=trade_date,
                market_type="3",  # 深股通
            )
            if df is not None and df2 is not None:
                df = pd.concat([df, df2], ignore_index=True)
        except Exception:
            df = None

        if df is None or df.empty:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy"])

        result = df.rename(columns={
            "symbol": "stock_code",
            "name": "stock_name",
            "net_amount": "net_buy",
        })
        return result[["stock_code", "stock_name", "net_buy"]]

    def get_dragon_tiger(self, date: str) -> pd.DataFrame:
        pro = self._get_pro()
        trade_date = self._to_str_date(date)

        self._throttle()
        try:
            df = pro.top_list(trade_date=trade_date)
        except Exception:
            df = None

        if df is None or df.empty:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy", "reason"])

        result = df.rename(columns={
            "symbol": "stock_code",
            "name": "stock_name",
        })
        if "net_buy" not in result.columns:
            result["net_buy"] = 0
        if "reason" not in result.columns:
            result["reason"] = ""
        return result[["stock_code", "stock_name", "net_buy", "reason"]]

    # ── 新闻 ──

    def get_news(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 50,
    ) -> pd.DataFrame:
        pro = self._get_pro()

        self._throttle()
        try:
            if stock_code:
                code = self.normalize_stock_code(stock_code)
                ts_code = self._to_ts_code(code)
                df = pro.news(src="sina", start_date="", end_date="", ts_code=ts_code)
            else:
                trade_date = self._to_str_date(date or self.today())
                df = pro.news(src="sina", start_date=trade_date, end_date=trade_date)
        except Exception:
            df = None

        if df is None or df.empty:
            return pd.DataFrame(columns=["news_id", "title", "content", "publish_time", "stocks"])

        result = df.rename(columns={
            "title": "title",
            "content": "content",
            "pub_time": "publish_time",
        })
        if "news_id" not in result.columns:
            result["news_id"] = range(len(result))
        if "stocks" not in result.columns:
            result["stocks"] = ""
        return result.head(limit)

    # ── 公告 ──

    def get_announcements(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        """Tushare 公告接口 (可能需要高权限)"""
        pro = self._get_pro()

        self._throttle()
        try:
            trade_date = self._to_str_date(date or self.today())
            df = pro.anns(
                start_date=trade_date,
                end_date=trade_date,
            )
        except Exception:
            df = None

        if df is None or df.empty:
            return pd.DataFrame(columns=["stock_code", "stock_name", "title", "content", "ann_date", "ann_type"])

        result = df.rename(columns={
            "ts_code": "stock_code",
            "title": "title",
            "ann_date": "ann_date",
        })
        for col in ["stock_name", "content", "ann_type"]:
            if col not in result.columns:
                result[col] = ""
        # 提取纯数字代码
        if "stock_code" in result.columns:
            result["stock_code"] = result["stock_code"].apply(self.normalize_stock_code)
        return result.head(limit)

    # ── 指数 ──

    def get_index_daily(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        pro = self._get_pro()
        ts_code = self._to_ts_code(index_code)

        self._throttle()
        df = pro.index_daily(
            ts_code=ts_code,
            start_date=self._to_str_date(start_date),
            end_date=self._to_str_date(end_date),
        )

        if df is None or df.empty:
            return pd.DataFrame()

        df["date"] = pd.to_datetime(df["trade_date"]).dt.strftime("%Y-%m-%d")
        return df[["date", "open", "high", "low", "close", "pct_chg", "vol", "amount"]].rename(
            columns={"pct_chg": "change_pct", "vol": "volume"}
        )

    # ── 板块 ──

    def get_sector_list(self) -> pd.DataFrame:
        pro = self._get_pro()

        self._throttle()
        try:
            df = pro.concept(src="ts")
        except Exception:
            df = None

        if df is None or df.empty:
            return pd.DataFrame(columns=["sector_code", "sector_name", "sector_type"])

        result = df.rename(columns={
            "code": "sector_code",
            "name": "sector_name",
        })
        result["sector_type"] = "concept"
        return result[["sector_code", "sector_name", "sector_type"]]

    def get_sector_stocks(self, sector_code: str) -> pd.DataFrame:
        pro = self._get_pro()

        self._throttle()
        try:
            df = pro.concept_detail(id=sector_code)
        except Exception:
            df = None

        if df is None or df.empty:
            return pd.DataFrame(columns=["stock_code", "stock_name"])

        result = df.rename(columns={
            "symbol": "stock_code",
            "name": "stock_name",
        })
        result["stock_code"] = result["stock_code"].apply(self.normalize_stock_code)
        return result[["stock_code", "stock_name"]]

    # ── 内部工具 ──

    def _to_ts_code(self, code: str) -> str:
        """6位代码 → Tushare ts_code (600519.SH)"""
        code = self.normalize_stock_code(code)
        if code.startswith("6"):
            return f"{code}.SH"
        elif code.startswith(("0", "3")):
            return f"{code}.SZ"
        elif code.startswith(("4", "8")):
            return f"{code}.BJ"
        return f"{code}.SH"

    def _rename_daily_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """统一列名"""
        rename_map = {
            "trade_date": "date",
            "pct_chg": "change_pct",
            "vol": "volume",
        }
        df = df.rename(columns=rename_map)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
        # 确保必要列存在
        for col in ["turnover_rate", "pre_close"]:
            if col not in df.columns:
                df[col] = None
        return df
