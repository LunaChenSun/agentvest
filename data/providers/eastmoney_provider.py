"""
东方财富数据源

提供实时行情、北向资金等补充数据。
通过 HTTP 接口获取，无需额外 SDK。
"""

from datetime import datetime

import httpx
import pandas as pd

from data.providers.base import DataProvider


class EastMoneyProvider(DataProvider):
    """东方财富 HTTP API 数据源"""

    BASE_URL = "https://push2.eastmoney.com/api"
    DATA_URL = "https://datacenter-web.eastmoney.com/api/data/v1"

    @property
    def name(self) -> str:
        return "eastmoney"

    def is_available(self) -> bool:
        try:
            resp = httpx.get(
                f"{self.BASE_URL}/ulist.np/get",
                params={"fltt": 2, "secids": "1.600519", "fields": "f2,f3"},
                timeout=5,
            )
            return resp.status_code == 200
        except Exception:
            return False

    def _get(self, url: str, params: dict) -> dict:
        """带重试的 GET 请求"""
        for _ in range(2):
            try:
                resp = httpx.get(url, params=params, timeout=10)
                resp.raise_for_status()
                return resp.json()
            except Exception:
                continue
        return {}

    # ── 实时行情 ──

    def get_realtime_quote(self, stock_codes: list[str]) -> pd.DataFrame:
        """
        获取实时行情 (批量)

        返回列: stock_code, stock_name, price, change_pct, volume, amount
        """
        if not stock_codes:
            return pd.DataFrame()

        # 构造 secids: 1.600519,0.000858
        secids = ",".join(
            f"{'1' if c.startswith('6') else '0'}.{c}"
            for c in stock_codes[:50]  # 最多 50 只
        )

        data = self._get(
            f"{self.BASE_URL}/ulist.np/get",
            params={
                "fltt": 2,
                "secids": secids,
                "fields": "f2,f3,f4,f5,f6,f7,f8,f12,f14",
            },
        )

        items = data.get("data", {}).get("diff", [])
        if not items:
            return pd.DataFrame()

        rows = []
        for item in items:
            rows.append({
                "stock_code": str(item.get("f12", "")),
                "stock_name": item.get("f14", ""),
                "price": item.get("f2"),
                "change_pct": item.get("f3"),
                "change_amount": item.get("f4"),
                "volume": item.get("f5"),       # 手
                "amount": item.get("f6"),       # 元
                "amplitude": item.get("f7"),    # 振幅
                "turnover_rate": item.get("f8"), # 换手率
            })

        return pd.DataFrame(rows)

    # ── 北向资金 (个股) ──

    def get_north_flow(self, date: str) -> pd.DataFrame:
        """
        获取北向资金十大成交股

        返回列: stock_code, stock_name, net_buy
        """
        data = self._get(
            f"{self.DATA_URL}/get",
            params={
                "sortColumns": "NET_BUY_AMT",
                "sortTypes": -1,
                "pageSize": 20,
                "pageNumber": 1,
                "reportName": "RPT_MUTUAL_TOP10_STA",
                "columns": "ALL",
                "filter": f"(TRADE_DATE='{date}')",
            },
        )

        items = data.get("result", {}).get("data", [])
        if not items:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy"])

        rows = []
        for item in items:
            code = self.normalize_stock_code(item.get("SECURITY_CODE", ""))
            rows.append({
                "stock_code": code,
                "stock_name": item.get("SECURITY_NAME_ABBR", ""),
                "net_buy": item.get("NET_BUY_AMT", 0),  # 元
            })

        return pd.DataFrame(rows)

    # ── 板块资金流 ──

    def get_sector_flow(self, date: str = None) -> pd.DataFrame:
        """
        获取行业板块资金流向

        返回列: sector_name, main_net_inflow, change_pct
        """
        data = self._get(
            f"{self.BASE_URL}/ulist.np/get",
            params={
                "fltt": 2,
                "fid": "f62",
                "po": 1,
                "pz": 50,
                "np": 1,
                "fs": "m:90+t:2",
                "fields": "f12,f14,f3,f62,f184,f66",
            },
        )

        items = data.get("data", {}).get("diff", [])
        if not items:
            return pd.DataFrame()

        rows = []
        for item in items:
            rows.append({
                "sector_code": item.get("f12", ""),
                "sector_name": item.get("f14", ""),
                "change_pct": item.get("f3"),
                "main_net_inflow": item.get("f62"),       # 主力净流入
                "main_net_pct": item.get("f184"),          # 主力净占比
                "super_net_inflow": item.get("f66"),       # 超大单净流入
            })

        return pd.DataFrame(rows)

    # ── 龙虎榜 ──

    def get_dragon_tiger(self, date: str) -> pd.DataFrame:
        """
        获取龙虎榜数据

        返回列: stock_code, stock_name, net_buy, reason
        """
        data = self._get(
            f"{self.DATA_URL}/get",
            params={
                "sortColumns": "NET_BUY_AMT",
                "sortTypes": -1,
                "pageSize": 50,
                "pageNumber": 1,
                "reportName": "RPT_DAILYBILLBOARD_DETAILSNEW",
                "columns": "ALL",
                "filter": f"(TRADE_DATE='{date}')",
            },
        )

        items = data.get("result", {}).get("data", [])
        if not items:
            return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy", "reason"])

        rows = []
        for item in items:
            code = self.normalize_stock_code(item.get("SECURITY_CODE", ""))
            rows.append({
                "stock_code": code,
                "stock_name": item.get("SECURITY_NAME_ABBR", ""),
                "net_buy": item.get("NET_BUY_AMT", 0),
                "reason": item.get("EXPLANATION", ""),
            })

        return pd.DataFrame(rows)

    # ── 日线行情 (东方财富) ──

    def get_daily(self, stock_code, start_date, end_date):
        """获取日线行情"""
        code = self.normalize_stock_code(stock_code)
        secid = f"{'1' if code.startswith('6') else '0'}.{code}"

        data = self._get(
            f"{self.BASE_URL}/qt/stock/kline/get",
            params={
                "secid": secid,
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
                "klt": "101",  # 日线
                "fqt": "1",    # 前复权
                "beg": start_date.replace("-", ""),
                "end": end_date.replace("-", ""),
            },
        )

        klines = data.get("data", {}).get("klines", [])
        if not klines:
            return pd.DataFrame()

        rows = []
        for line in klines:
            parts = line.split(",")
            if len(parts) >= 11:
                rows.append({
                    "date": parts[0],
                    "open": float(parts[1]),
                    "close": float(parts[2]),
                    "high": float(parts[3]),
                    "low": float(parts[4]),
                    "volume": float(parts[5]),
                    "amount": float(parts[6]),
                    "amplitude": float(parts[7]) if parts[7] != '-' else 0,
                    "change_pct": float(parts[8]) if parts[8] != '-' else 0,
                    "change_amount": float(parts[9]) if parts[9] != '-' else 0,
                    "turnover_rate": float(parts[10]) if parts[10] != '-' else 0,
                })

        df = pd.DataFrame(rows)
        if not df.empty:
            # 计算 pre_close
            df["pre_close"] = df["close"].shift(1)
            df.loc[df.index[0], "pre_close"] = df.loc[df.index[0], "close"] - df.loc[df.index[0], "change_amount"]

        return df

    def get_daily_basic(self, stock_code, date):
        return {}

    def get_stock_list(self):
        return pd.DataFrame()

    def get_money_flow(self, stock_code, start_date, end_date):
        return pd.DataFrame()

    def get_news(self, stock_code=None, date=None, limit=50):
        return pd.DataFrame(columns=["news_id", "title", "content", "publish_time", "stocks"])

    def get_announcements(self, stock_code=None, date=None, limit=20):
        return pd.DataFrame(columns=["stock_code", "stock_name", "title", "content", "ann_date", "ann_type"])

    def get_index_daily(self, index_code, start_date, end_date):
        return pd.DataFrame()

    def get_sector_list(self):
        return pd.DataFrame(columns=["sector_code", "sector_name", "sector_type"])

    def get_sector_stocks(self, sector_code):
        return pd.DataFrame(columns=["stock_code", "stock_name"])
