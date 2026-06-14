"""
新浪财经数据源

提供实时行情、日线数据等。
通过 HTTP 接口获取，无需额外 SDK。
"""

from datetime import datetime, timedelta

import httpx
import pandas as pd

from data.providers.base import DataProvider


class SinaProvider(DataProvider):
    """新浪财经 HTTP API 数据源"""

    HQ_URL = "https://hq.sinajs.cn"
    KLINE_URL = "https://money.finance.sina.com.cn/quotes_service/api"

    @property
    def name(self) -> str:
        return "sina"

    def is_available(self) -> bool:
        try:
            resp = httpx.get(
                f"{self.HQ_URL}/list=sh600519",
                headers={"Referer": "https://finance.sina.com.cn"},
                timeout=5,
            )
            return resp.status_code == 200 and len(resp.text) > 50
        except Exception:
            return False

    def _get(self, url: str, params: dict = None, headers: dict = None) -> dict:
        """带重试的 GET 请求"""
        default_headers = {"Referer": "https://finance.sina.com.cn"}
        if headers:
            default_headers.update(headers)
        for _ in range(2):
            try:
                resp = httpx.get(url, params=params, headers=default_headers, timeout=10)
                resp.raise_for_status()
                return resp.json()
            except Exception:
                continue
        return {}

    # ── 日线行情 ──

    def get_daily(self, stock_code, start_date, end_date):
        """获取日线行情"""
        code = self.normalize_stock_code(stock_code)
        symbol = f"{'sh' if code.startswith('6') else 'sz'}{code}"

        data = self._get(
            f"{self.KLINE_URL}/json_v2.php/CN_MarketData.getKLineData",
            params={
                "symbol": symbol,
                "scale": "240",  # 日线
                "ma": "no",
                "datalen": "100",
            },
        )

        if not data:
            return pd.DataFrame()

        rows = []
        for item in data:
            date_str = item.get("day", "")
            if date_str < start_date or date_str > end_date:
                continue
            rows.append({
                "date": date_str,
                "open": float(item.get("open", 0)),
                "high": float(item.get("high", 0)),
                "low": float(item.get("low", 0)),
                "close": float(item.get("close", 0)),
                "volume": float(item.get("volume", 0)),
            })

        if not rows:
            return pd.DataFrame()

        df = pd.DataFrame(rows)
        # 计算额外字段
        df["amount"] = df["volume"] * df["close"]  # 近似成交额
        df["change_pct"] = df["close"].pct_change() * 100
        df["pre_close"] = df["close"].shift(1)
        df.loc[df.index[0], "pre_close"] = df.loc[df.index[0], "open"]
        df["turnover_rate"] = 0  # 新浪不提供换手率

        return df

    # ── 实时行情 ──

    def get_realtime_quote(self, stock_codes: list[str]) -> pd.DataFrame:
        """获取实时行情"""
        if not stock_codes:
            return pd.DataFrame()

        symbols = ",".join(
            f"{'sh' if c.startswith('6') else 'sz'}{self.normalize_stock_code(c)}"
            for c in stock_codes[:50]
        )

        try:
            resp = httpx.get(
                f"{self.HQ_URL}/list={symbols}",
                headers={"Referer": "https://finance.sina.com.cn"},
                timeout=10,
            )
        except Exception:
            return pd.DataFrame()

        rows = []
        for line in resp.text.strip().split("\n"):
            if "=" not in line:
                continue
            var_part, data_part = line.split("=", 1)
            symbol = var_part.split("_")[-1]
            code = symbol[2:]  # 去掉 sh/sz 前缀
            fields = data_part.strip('";').split(",")
            if len(fields) < 32:
                continue
            rows.append({
                "stock_code": code,
                "stock_name": fields[0],
                "open": float(fields[1]) if fields[1] else 0,
                "pre_close": float(fields[2]) if fields[2] else 0,
                "price": float(fields[3]) if fields[3] else 0,
                "high": float(fields[4]) if fields[4] else 0,
                "low": float(fields[5]) if fields[5] else 0,
                "volume": float(fields[8]) if fields[8] else 0,  # 股
                "amount": float(fields[9]) if fields[9] else 0,  # 元
                "change_pct": ((float(fields[3]) - float(fields[2])) / float(fields[2]) * 100) if fields[2] and float(fields[2]) > 0 else 0,
            })

        return pd.DataFrame(rows)

    # ── 以下方法为接口兼容 ──

    def get_daily_basic(self, stock_code, date):
        return {}

    def get_stock_list(self):
        return pd.DataFrame(columns=["stock_code", "stock_name", "list_date", "market"])

    def get_money_flow(self, stock_code, start_date, end_date):
        return pd.DataFrame()

    def get_north_flow(self, date):
        return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy"])

    def get_dragon_tiger(self, date):
        return pd.DataFrame(columns=["stock_code", "stock_name", "net_buy", "reason"])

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
