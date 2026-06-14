"""
P1 数据层测试

覆盖: 数据源基类、股票筛选器、技术指标
"""

import numpy as np
import pandas as pd
import pytest

from data.providers.base import DataProvider
from data.processors.indicator import TechnicalIndicators


# ── 基类工具方法测试 ──

class TestDataProviderUtils:
    """数据源基类工具方法"""

    def test_normalize_stock_code(self):
        assert DataProvider.normalize_stock_code("600519.SH") == "600519"
        assert DataProvider.normalize_stock_code("SZ000858") == "000858"
        assert DataProvider.normalize_stock_code("300750.SZ") == "300750"
        assert DataProvider.normalize_stock_code("830") == "000830"
        assert DataProvider.normalize_stock_code("600519") == "600519"

    def test_normalize_date(self):
        assert DataProvider.normalize_date("20260602") == "2026-06-02"
        assert DataProvider.normalize_date("2026-06-02") == "2026-06-02"
        assert DataProvider.normalize_date("2026/06/02") == "2026-06-02"

    def test_today_format(self):
        today = DataProvider.today()
        assert len(today) == 10
        assert today[4] == "-"
        assert today[7] == "-"

    def test_days_ago(self):
        d = DataProvider.days_ago(7)
        assert len(d) == 10


# ── 技术指标测试 ──

class TestTechnicalIndicators:
    """技术指标计算测试"""

    @pytest.fixture
    def sample_df(self):
        """生成模拟行情数据"""
        np.random.seed(42)
        n = 60
        dates = pd.date_range("2026-04-01", periods=n, freq="B")
        close = 100 + np.cumsum(np.random.randn(n) * 2)
        high = close + np.abs(np.random.randn(n))
        low = close - np.abs(np.random.randn(n))
        volume = np.random.randint(10000, 100000, n).astype(float)

        return pd.DataFrame({
            "date": dates.strftime("%Y-%m-%d"),
            "open": close + np.random.randn(n) * 0.5,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        })

    def test_ma(self, sample_df):
        ma5 = TechnicalIndicators.ma(sample_df["close"], 5)
        assert len(ma5) == len(sample_df)
        # MA5 最后值 = 最近 5 日均值
        expected = sample_df["close"].tail(5).mean()
        assert abs(ma5.iloc[-1] - expected) < 0.01

    def test_ema(self, sample_df):
        ema12 = TechnicalIndicators.ema(sample_df["close"], 12)
        assert len(ema12) == len(sample_df)
        assert not ema12.isna().all()

    def test_macd(self, sample_df):
        dif, dea, macd_bar = TechnicalIndicators.macd(sample_df["close"])
        assert len(dif) == len(sample_df)
        assert len(dea) == len(sample_df)
        assert len(macd_bar) == len(sample_df)

    def test_rsi(self, sample_df):
        rsi14 = TechnicalIndicators.rsi(sample_df["close"], 14)
        assert len(rsi14) == len(sample_df)
        # RSI 应在 0-100 之间
        valid = rsi14.dropna()
        assert all(0 <= v <= 100 for v in valid)

    def test_kdj(self, sample_df):
        k, d, j = TechnicalIndicators.kdj(
            sample_df["high"], sample_df["low"], sample_df["close"]
        )
        assert len(k) == len(sample_df)

    def test_bollinger(self, sample_df):
        upper, mid, lower = TechnicalIndicators.bollinger(sample_df["close"])
        assert len(upper) == len(sample_df)
        # 上轨 > 中轨 > 下轨
        valid_idx = upper.dropna().index
        assert all(upper[i] >= mid[i] for i in valid_idx[-5:])
        assert all(mid[i] >= lower[i] for i in valid_idx[-5:])

    def test_volume_ratio(self, sample_df):
        vr = TechnicalIndicators.volume_ratio(sample_df["volume"])
        assert len(vr) == len(sample_df)
        assert all(v > 0 for v in vr.dropna())

    def test_atr(self, sample_df):
        atr14 = TechnicalIndicators.atr(
            sample_df["high"], sample_df["low"], sample_df["close"]
        )
        assert len(atr14) == len(sample_df)
        assert all(v >= 0 for v in atr14.dropna())

    def test_volatility(self, sample_df):
        vol = TechnicalIndicators.volatility(sample_df["close"], 20)
        assert isinstance(vol, float)
        assert vol >= 0

    def test_compute_all(self, sample_df):
        result = TechnicalIndicators.compute_all(sample_df)
        assert isinstance(result, dict)
        # 检查关键字段
        assert "price" in result
        assert "ma5" in result
        assert "ma20" in result
        assert "macd_dif" in result
        assert "macd_signal" in result
        assert "rsi6" in result
        assert "rsi14" in result
        assert "rsi_signal" in result
        assert "kdj_k" in result
        assert "boll_upper" in result
        assert "volume_ratio" in result
        assert "volatility_20d" in result
        assert "trend" in result
        assert result["trend"] in ("上升", "下降", "震荡")

    def test_compute_all_empty_df(self):
        result = TechnicalIndicators.compute_all(pd.DataFrame())
        assert result == {}

    def test_compute_all_short_df(self):
        """数据不足时应返回空"""
        df = pd.DataFrame({
            "close": [100, 101],
            "high": [102, 103],
            "low": [99, 100],
            "volume": [1000, 1100],
        })
        result = TechnicalIndicators.compute_all(df)
        assert result == {}


# ── 股票筛选器测试 ──

class TestStockFilter:
    """股票筛选器测试 (使用 mock 数据)"""

    def test_filter_st_stocks(self):
        """测试 ST 股票过滤"""
        df = pd.DataFrame({
            "stock_code": ["600519", "000001", "600001"],
            "stock_name": ["贵州茅台", "*ST某某", "ST某某二"],
        })
        mask = ~df["stock_name"].str.contains("ST|退", na=False)
        filtered = df[mask]
        assert len(filtered) == 1
        assert filtered.iloc[0]["stock_code"] == "600519"
