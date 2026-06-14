"""
AkShare 数据源

作为 Tushare 的备用数据源。
"""

from datetime import datetime, timedelta

import pandas as pd

from data.providers.base import DataProvider


class AkShareProvider(DataProvider):
    """AkShare 数据源"""

    @property
    def name(self) -> str:
        return "akshare"

    def is_available(self) -> bool:
        try:
            import akshare as ak
            # 测试连接
            ak.stock_zh_a_spot_em()
            return True
        except Exception:
            return False

    # ── 行情数据 ──

    def get_daily(
        self,
        stock_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        import akshare as ak
        code = self.normalize_stock_code(stock_code)
        try:
            df = ak.stock_zh_a_hist(
                symbol=code,
                period="daily",
                start_date=start_date.replace("-", ""),
                end_date=end_date.replace("-", ""),
                adjust="qfq",
            )
        except Exception:
            return pd.DataFrame()

        if df is None or df.empty:
            return pd.DataFrame()

        rename_map = {
            "日期": "date",
            "开盘": "open",
            "最高": "high",
            "最低": "low",
            "收盘": "close",
            "成交量": "volume",
            "成交额": "amount",
            "涨跌幅": "change_pct",
            "换手率": "turnover_rate",
        }
        df = df.rename(columns=rename_map)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
        for col in ["pre_close"]:
            if col not in df.columns:
                df[col] = None
        return df

    def get_daily_basic(
        self,
        stock_code: str,
        date: str,
    ) -> dict:
        import akshare as ak
        code = self.normalize_stock_code(stock_code)
        try:
            df = ak.stock_zh_a_spot_em()
            row = df[df["代码"] == code]
            if row.empty:
                return {}
            row = row.iloc[0]
            return {
                "pe": row.get("市盈率-动态"),
                "pb": row.get("市净率"),
                "total_mv": row.get("总市值"),
                "circ_mv": row.get("流通市值"),
                "turnover_rate": row.get("换手率"),
            }
        except Exception:
            return {}

    def get_stock_list(self) -> pd.DataFrame:
        import akshare as ak
        try:
            df = ak.stock_info_a_code_name()
        except Exception:
            return pd.DataFrame(columns=["stock_code", "stock_name", "list_date", "market"])

        result = pd.DataFrame()
        result["stock_code"] = df["code"].apply(self.normalize_stock_code)
        result["stock_name"] = df["name"]
        result["list_date"] = ""
        result["market"] = ""
        return result

    # ── 资金流 ──

    def get_money_flow(
        self,
        stock_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        import akshare as ak
        code = self.normalize_stock_code(stock_code)
        try:
            df = ak.stock_individual_fund_flow(stock=code, market="sh" if code.startswith("6") else "sz")
        except Exception:
            return pd.DataFrame()

        if df is None or df.empty:
            return pd.DataFrame()

        rename_map = {
            "日期": "date",
            "主力净流入-净额": "main_net_inflow",
        }
        df = df.rename(columns=rename_map)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")

        # 日期筛选
        if "date" in df.columns:
            df = df[(df["date"] >= start_date) & (df["date"] <= end_date)]

        cols = ["date", "main_net_inflow"]
        return df[[c for c in cols if c in df.columns]]

    def get_north_flow(self, date: str) -> pd.DataFrame:
        import akshare as ak
        try:
            df = ak.stock_hsgt_north_net_flow_in_em(symbol="北向资金")
        except Exception:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy"])

        # AkShare 的北向资金是总量数据，不是个股
        # 返回空，由东方财富 Provider 补充
        return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy"])

    def get_dragon_tiger(self, date: str) -> pd.DataFrame:
        import akshare as ak
        try:
            df = ak.stock_lhb_detail_em(
                start_date=date.replace("-", ""),
                end_date=date.replace("-", ""),
            )
        except Exception:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy", "reason"])

        if df is None or df.empty:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy", "reason"])

        result = pd.DataFrame()
        result["stock_code"] = df.get("代码", "").apply(self.normalize_stock_code)
        result["stock_name"] = df.get("名称", "")
        result["net_buy"] = df.get("龙虎榜净买额", 0)
        result["reason"] = df.get("解读", df.get("上榜原因", ""))
        return result

    # ── 新闻 ──

    def get_news(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 50,
    ) -> pd.DataFrame:
        import akshare as ak
        try:
            df = ak.stock_news_em(symbol=stock_code or "")
        except Exception:
            return pd.DataFrame(columns=["news_id", "title", "content", "publish_time", "stocks"])

        if df is None or df.empty:
            return pd.DataFrame(columns=["news_id", "title", "content", "publish_time", "stocks"])

        result = pd.DataFrame()
        result["news_id"] = range(len(df))
        result["title"] = df.get("新闻标题", "")
        result["content"] = df.get("新闻内容", "")
        result["publish_time"] = df.get("发布时间", "")
        result["stocks"] = stock_code or ""
        return result.head(limit)

    # ── 公告 ──

    def get_announcements(
        self,
        stock_code: str = None,
        date: str = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        import akshare as ak
        code = self.normalize_stock_code(stock_code) if stock_code else None
        try:
            df = ak.stock_notice_report(symbol=code or "")
        except Exception:
            return pd.DataFrame(columns=["stock_code", "stock_name", "title", "content", "ann_date", "ann_type"])

        if df is None or df.empty:
            return pd.DataFrame(columns=["stock_code", "stock_name", "title", "content", "ann_date", "ann_type"])

        result = pd.DataFrame()
        result["stock_code"] = code or ""
        result["stock_name"] = df.get("名称", "")
        result["title"] = df.get("标题", "")
        result["content"] = ""
        result["ann_date"] = df.get("日期", "")
        result["ann_type"] = ""
        return result.head(limit)

    # ── 指数 ──

    def get_index_daily(
        self,
        index_code: str,
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        import akshare as ak
        code = self.normalize_stock_code(index_code)
        try:
            df = ak.stock_zh_index_daily(symbol=f"sh{code}" if code.startswith("0") else f"sz{code}")
        except Exception:
            return pd.DataFrame()

        if df is None or df.empty:
            return pd.DataFrame()

        rename_map = {
            "date": "date",
            "open": "open",
            "high": "high",
            "low": "low",
            "close": "close",
            "volume": "volume",
        }
        df = df.rename(columns=rename_map)
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            df = df[(df["date"] >= start_date) & (df["date"] <= end_date)]
        for col in ["change_pct", "amount"]:
            if col not in df.columns:
                df[col] = None
        return df

    # ── 板块 ──

    def get_sector_list(self) -> pd.DataFrame:
        import akshare as ak
        try:
            df = ak.stock_board_concept_name_em()
        except Exception:
            return pd.DataFrame(columns=["sector_code", "sector_name", "sector_type"])

        result = pd.DataFrame()
        result["sector_code"] = df.get("板块代码", df.get("代码", ""))
        result["sector_name"] = df.get("板块名称", df.get("名称", ""))
        result["sector_type"] = "concept"
        return result

    def get_sector_stocks(self, sector_code: str) -> pd.DataFrame:
        import akshare as ak
        try:
            df = ak.stock_board_concept_cons_em(symbol=sector_code)
        except Exception:
            return pd.DataFrame(columns=["stock_code", "stock_name"])

        result = pd.DataFrame()
        result["stock_code"] = df.get("代码", "").apply(self.normalize_stock_code)
        result["stock_name"] = df.get("名称", "")
        return result
