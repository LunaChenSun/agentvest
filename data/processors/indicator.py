"""
技术指标计算

封装常用技术分析指标。
"""

import numpy as np
import pandas as pd


class TechnicalIndicators:
    """技术指标计算器"""

    @staticmethod
    def ma(series: pd.Series, period: int) -> pd.Series:
        """简单移动平均"""
        return series.rolling(window=period, min_periods=1).mean()

    @staticmethod
    def ema(series: pd.Series, period: int) -> pd.Series:
        """指数移动平均"""
        return series.ewm(span=period, adjust=False).mean()

    @staticmethod
    def macd(
        close: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        """
        MACD

        Returns:
            (DIF, DEA, MACD柱)
        """
        ema_fast = close.ewm(span=fast, adjust=False).mean()
        ema_slow = close.ewm(span=slow, adjust=False).mean()
        dif = ema_fast - ema_slow
        dea = dif.ewm(span=signal, adjust=False).mean()
        macd_bar = 2 * (dif - dea)
        return dif, dea, macd_bar

    @staticmethod
    def rsi(close: pd.Series, period: int = 14) -> pd.Series:
        """RSI 相对强弱指标"""
        delta = close.diff()
        gain = delta.where(delta > 0, 0)
        loss = (-delta).where(delta < 0, 0)
        avg_gain = gain.rolling(window=period, min_periods=1).mean()
        avg_loss = loss.rolling(window=period, min_periods=1).mean()
        rs = avg_gain / avg_loss.replace(0, np.nan)
        return 100 - (100 / (1 + rs))

    @staticmethod
    def kdj(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        n: int = 9,
        m1: int = 3,
        m2: int = 3,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        """KDJ 随机指标"""
        low_n = low.rolling(window=n, min_periods=1).min()
        high_n = high.rolling(window=n, min_periods=1).max()
        rsv = (close - low_n) / (high_n - low_n).replace(0, np.nan) * 100
        k = rsv.ewm(com=m1 - 1, adjust=False).mean()
        d = k.ewm(com=m2 - 1, adjust=False).mean()
        j = 3 * k - 2 * d
        return k, d, j

    @staticmethod
    def bollinger(
        close: pd.Series,
        period: int = 20,
        std_dev: float = 2.0,
    ) -> tuple[pd.Series, pd.Series, pd.Series]:
        """布林带"""
        middle = close.rolling(window=period, min_periods=1).mean()
        std = close.rolling(window=period, min_periods=1).std()
        upper = middle + std_dev * std
        lower = middle - std_dev * std
        return upper, middle, lower

    @staticmethod
    def volume_ratio(volume: pd.Series, period: int = 5) -> pd.Series:
        """量比"""
        avg_vol = volume.rolling(window=period, min_periods=1).mean()
        return volume / avg_vol.replace(0, np.nan)

    @staticmethod
    def atr(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        period: int = 14,
    ) -> pd.Series:
        """ATR 平均真实波幅"""
        prev_close = close.shift(1)
        tr = pd.concat([
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ], axis=1).max(axis=1)
        return tr.rolling(window=period, min_periods=1).mean()

    @staticmethod
    def volatility(close: pd.Series, period: int = 20) -> float:
        """波动率 (年化)"""
        returns = close.pct_change().dropna()
        if len(returns) < period:
            return 0.0
        return float(returns.tail(period).std() * np.sqrt(252))

    @classmethod
    def compute_all(cls, df: pd.DataFrame) -> dict:
        """
        计算全部技术指标

        Args:
            df: 包含 open, high, low, close, volume 列的 DataFrame

        Returns:
            指标字典
        """
        if df.empty or len(df) < 5:
            return {}

        close = df["close"]
        high = df["high"]
        low = df["low"]
        volume = df["volume"]

        # 均线
        ma5 = cls.ma(close, 5)
        ma10 = cls.ma(close, 10)
        ma20 = cls.ma(close, 20)
        ma60 = cls.ma(close, 60)

        # MACD
        dif, dea, macd_bar = cls.macd(close)

        # RSI
        rsi6 = cls.rsi(close, 6)
        rsi14 = cls.rsi(close, 14)

        # KDJ
        k, d, j = cls.kdj(high, low, close)

        # 布林带
        boll_upper, boll_mid, boll_lower = cls.bollinger(close)

        # 量比
        vol_ratio = cls.volume_ratio(volume)

        # ATR
        atr14 = cls.atr(high, low, close)

        # 波动率
        vol_20 = cls.volatility(close, 20)

        latest = df.iloc[-1]
        return {
            "price": float(latest["close"]),
            "ma5": float(ma5.iloc[-1]),
            "ma10": float(ma10.iloc[-1]),
            "ma20": float(ma20.iloc[-1]),
            "ma60": float(ma60.iloc[-1]),
            "macd_dif": float(dif.iloc[-1]),
            "macd_dea": float(dea.iloc[-1]),
            "macd_bar": float(macd_bar.iloc[-1]),
            "macd_signal": "金叉" if dif.iloc[-1] > dea.iloc[-1] and dif.iloc[-2] <= dea.iloc[-2] else
                          "死叉" if dif.iloc[-1] < dea.iloc[-1] and dif.iloc[-2] >= dea.iloc[-2] else
                          "多头" if dif.iloc[-1] > dea.iloc[-1] else "空头",
            "rsi6": float(rsi6.iloc[-1]),
            "rsi14": float(rsi14.iloc[-1]),
            "rsi_signal": "超买" if rsi14.iloc[-1] > 70 else
                         "超卖" if rsi14.iloc[-1] < 30 else "中性",
            "kdj_k": float(k.iloc[-1]),
            "kdj_d": float(d.iloc[-1]),
            "kdj_j": float(j.iloc[-1]),
            "kdj_signal": "超买" if j.iloc[-1] > 80 else
                         "超卖" if j.iloc[-1] < 20 else "中性",
            "boll_upper": float(boll_upper.iloc[-1]),
            "boll_mid": float(boll_mid.iloc[-1]),
            "boll_lower": float(boll_lower.iloc[-1]),
            "boll_signal": "上轨压力" if latest["close"] > boll_upper.iloc[-1] else
                          "下轨支撑" if latest["close"] < boll_lower.iloc[-1] else "中轨运行",
            "volume_ratio": float(vol_ratio.iloc[-1]),
            "atr14": float(atr14.iloc[-1]),
            "volatility_20d": vol_20,
            "trend": "上升" if ma5.iloc[-1] > ma20.iloc[-1] > ma60.iloc[-1] else
                    "下降" if ma5.iloc[-1] < ma20.iloc[-1] < ma60.iloc[-1] else "震荡",
        }
