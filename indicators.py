"""
indicators.py — Kalkulasi semua indikator teknikal
  - Stochastic RSI (14, 14, 3, 3)
  - MA Cross (7, 25, 99)
  - Parabolic SAR (0.02, 0.02)
"""

import pandas as pd
import numpy as np


# ── Stochastic RSI ─────────────────────────────────────────────────────────────
def calc_stoch_rsi(close: pd.Series, rsi_period=14, stoch_period=14, k=3, d=3):
    """
    Stochastic RSI
    Returns: (K, D) sebagai pd.Series
    """
    # 1. Hitung RSI biasa
    delta = close.diff()
    gain  = delta.clip(lower=0)
    loss  = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1 / rsi_period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / rsi_period, adjust=False).mean()

    rs  = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))

    # 2. Stochastic dari RSI
    rsi_min = rsi.rolling(stoch_period).min()
    rsi_max = rsi.rolling(stoch_period).max()
    stoch   = 100 * (rsi - rsi_min) / (rsi_max - rsi_min).replace(0, np.nan)

    stoch_k = stoch.rolling(k).mean()
    stoch_d = stoch_k.rolling(d).mean()

    return stoch_k, stoch_d


# ── Moving Average ──────────────────────────────────────────────────────────────
def calc_ma(close: pd.Series, fast=7, mid=25, slow=99):
    """
    Exponential Moving Average untuk fast & mid, SMA untuk slow
    Returns: (ma_fast, ma_mid, ma_slow) sebagai pd.Series
    """
    ma_fast = close.ewm(span=fast, adjust=False).mean()
    ma_mid  = close.ewm(span=mid,  adjust=False).mean()
    ma_slow = close.rolling(slow).mean()
    return ma_fast, ma_mid, ma_slow


# ── Parabolic SAR ───────────────────────────────────────────────────────────────
def calc_sar(high: pd.Series, low: pd.Series, initial_af=0.02, max_af=0.02):
    """
    Parabolic SAR manual implementation.
    Returns: (sar, trend) — trend: 1=bullish, -1=bearish
    """
    n      = len(high)
    sar    = np.zeros(n)
    trend  = np.zeros(n, dtype=int)
    ep     = np.zeros(n)   # Extreme Point
    af_arr = np.zeros(n)   # Acceleration Factor

    # Inisialisasi
    sar[0]   = low.iloc[0]
    trend[0] = 1           # Mulai asumsi uptrend
    ep[0]    = high.iloc[0]
    af_arr[0] = initial_af

    for i in range(1, n):
        prev_sar   = sar[i - 1]
        prev_trend = trend[i - 1]
        prev_ep    = ep[i - 1]
        prev_af    = af_arr[i - 1]

        # Hitung SAR baru
        new_sar = prev_sar + prev_af * (prev_ep - prev_sar)

        if prev_trend == 1:  # Uptrend
            new_sar = min(new_sar, low.iloc[i - 1], low.iloc[max(i - 2, 0)])
            if low.iloc[i] < new_sar:  # Trend balik ke downtrend
                trend[i]  = -1
                sar[i]    = prev_ep
                ep[i]     = low.iloc[i]
                af_arr[i] = initial_af
            else:
                trend[i] = 1
                sar[i]   = new_sar
                if high.iloc[i] > prev_ep:
                    ep[i]    = high.iloc[i]
                    af_arr[i] = min(prev_af + initial_af, max_af)
                else:
                    ep[i]    = prev_ep
                    af_arr[i] = prev_af
        else:  # Downtrend
            new_sar = max(new_sar, high.iloc[i - 1], high.iloc[max(i - 2, 0)])
            if high.iloc[i] > new_sar:  # Trend balik ke uptrend
                trend[i]  = 1
                sar[i]    = prev_ep
                ep[i]     = high.iloc[i]
                af_arr[i] = initial_af
            else:
                trend[i] = -1
                sar[i]   = new_sar
                if low.iloc[i] < prev_ep:
                    ep[i]    = low.iloc[i]
                    af_arr[i] = min(prev_af + initial_af, max_af)
                else:
                    ep[i]    = prev_ep
                    af_arr[i] = prev_af

    return pd.Series(sar, index=high.index), pd.Series(trend, index=high.index)


# ── Gabung semua indikator ke satu DataFrame ────────────────────────────────────
def add_indicators(df: pd.DataFrame, cfg) -> pd.DataFrame:
    """
    Terima OHLCV DataFrame, return DataFrame + kolom indikator.
    Kolom input yang dibutuhkan: open, high, low, close, volume
    """
    df = df.copy()

    # Stoch RSI
    df["stoch_k"], df["stoch_d"] = calc_stoch_rsi(
        df["close"],
        rsi_period=cfg.RSI_PERIOD,
        stoch_period=cfg.STOCH_PERIOD,
        k=cfg.STOCH_K,
        d=cfg.STOCH_D,
    )

    # MA
    df["ma_fast"], df["ma_mid"], df["ma_slow"] = calc_ma(
        df["close"],
        fast=cfg.MA_FAST,
        mid=cfg.MA_MID,
        slow=cfg.MA_SLOW,
    )

    # SAR
    df["sar"], df["sar_trend"] = calc_sar(
        df["high"], df["low"],
        initial_af=cfg.SAR_INITIAL_AF,
        max_af=cfg.SAR_MAX_AF,
    )

    return df


# ── Generate sinyal ─────────────────────────────────────────────────────────────
def get_signal(df: pd.DataFrame, cfg) -> str:
    """
    Analisis baris terakhir (candle yang sudah close) dan return sinyal.
    Returns: "LONG" | "SHORT" | "NONE"
    """
    if len(df) < cfg.MA_SLOW + 10:
        return "NONE"

    row  = df.iloc[-1]   # Candle terakhir yang sudah tutup
    prev = df.iloc[-2]   # Candle sebelumnya

    # ── Kondisi LONG ──────────────────────────────────────────────────────────
    long_conditions = [
        # 1. Stoch RSI K cross di atas D dari zona oversold
        prev["stoch_k"] < prev["stoch_d"] and row["stoch_k"] > row["stoch_d"],
        row["stoch_k"] < cfg.STOCHRSI_OVERSOLD,

        # 2. MA alignment bullish: fast > mid > slow
        row["ma_fast"] > row["ma_mid"] > row["ma_slow"],

        # 3. SAR di bawah harga (bullish)
        row["sar"] < row["close"],
    ]

    # ── Kondisi SHORT ─────────────────────────────────────────────────────────
    short_conditions = [
        # 1. Stoch RSI K cross di bawah D dari zona overbought
        prev["stoch_k"] > prev["stoch_d"] and row["stoch_k"] < row["stoch_d"],
        row["stoch_k"] > cfg.STOCHRSI_OVERBOUGHT,

        # 2. MA alignment bearish: fast < mid < slow
        row["ma_fast"] < row["ma_mid"] < row["ma_slow"],

        # 3. SAR di atas harga (bearish)
        row["sar"] > row["close"],
    ]

    if all(long_conditions):
        return "LONG"
    if all(short_conditions):
        return "SHORT"
    return "NONE"
