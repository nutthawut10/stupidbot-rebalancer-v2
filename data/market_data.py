"""
Deterministic, realistic 180-day hourly multi-regime OHLCV market dataset for
StupidBot Studio — Smart Rebalancing Bot V2.

Cycles included across 4,320 hourly candles (180 days):
  - Days   0..59  (Bars    0..1439): Bull Breakout with healthy pullbacks
  - Days  60..119 (Bars 1440..2879): High-Volatility Sideways / Choppy Range
  - Days 120..179 (Bars 2880..4319): Bear Correction (below EMA 200) & Recovery

Includes realistic diurnal (UTC hour-of-day) and day-of-week volatility clusters
so the 7x24 Volatility & Rebalance Profit Heatmap reflects real crypto market rhythms.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Dict, List, Literal

import numpy as np
import pandas as pd

RegimeName = Literal["all", "bull", "sideways", "bear"]

ASSETS = ("BTC", "ETH", "SOL")
ALL_SYMBOLS = ("BTC", "ETH", "SOL", "USDT")

# Realistic starting anchor prices (USD)
BASE_PRICES: Dict[str, float] = {
    "BTC": 62000.0,
    "ETH": 3100.0,
    "SOL": 145.0,
    "USDT": 1.0,
}

# Hourly volatility multiplier by UTC hour (0..23):
# Peaks around Asian open (01-03 UTC) and US/Europe overlap (13-20 UTC).
HOURLY_VOL_PROFILE = np.array(
    [
        0.92, 1.15, 1.22, 1.08, 0.88, 0.78,
        0.74, 0.82, 0.96, 1.02, 1.05, 1.10,
        1.18, 1.38, 1.52, 1.58, 1.48, 1.36,
        1.28, 1.22, 1.14, 1.04, 0.94, 0.90,
    ],
    dtype=np.float64,
)

# Day-of-week volatility multiplier (0=Mon .. 6=Sun):
# Mon, Wed, Thu, Fri macro sessions are more active than calm Sunday mornings.
DOW_VOL_PROFILE = np.array([1.18, 1.04, 1.22, 1.15, 1.26, 0.84, 0.78], dtype=np.float64)


def _generate_multi_regime_dataframe() -> pd.DataFrame:
    """Generate a deterministic 180-day hourly multi-asset dataset (4,320 rows)."""
    rng = np.random.default_rng(20260410)
    total_hours = 180 * 24  # 4,320 hourly bars
    start_dt = datetime(2025, 10, 1, 0, 0, tzinfo=timezone.utc)
    timestamps = [start_dt + timedelta(hours=i) for i in range(total_hours)]

    hours = np.array([ts.hour for ts in timestamps], dtype=np.int64)
    dows = np.array([ts.weekday() for ts in timestamps], dtype=np.int64)
    vol_mult = HOURLY_VOL_PROFILE[hours] * DOW_VOL_PROFILE[dows]

    # Define regime per hour
    regimes: List[str] = []
    for i in range(total_hours):
        if i < 60 * 24:
            regimes.append("bull")
        elif i < 120 * 24:
            regimes.append("sideways")
        else:
            regimes.append("bear")

    # Correlated market factor + idiosyncratic mean-reverting oscillations
    # This gives realistic crypto correlation PLUS cross-asset dispersion that
    # genuine smart rebalancing harvests as Rebalance Alpha!
    btc_log_ret = np.zeros(total_hours, dtype=np.float64)
    eth_log_ret = np.zeros(total_hours, dtype=np.float64)
    sol_log_ret = np.zeros(total_hours, dtype=np.float64)

    # Track log-price states for realistic mean-reverting swings in sideways regime
    btc_p = np.log(BASE_PRICES["BTC"])
    eth_p = np.log(BASE_PRICES["ETH"])
    sol_p = np.log(BASE_PRICES["SOL"])

    btc_prices = np.zeros(total_hours, dtype=np.float64)
    eth_prices = np.zeros(total_hours, dtype=np.float64)
    sol_prices = np.zeros(total_hours, dtype=np.float64)

    btc_anchor = btc_p
    eth_anchor = eth_p
    sol_anchor = sol_p

    for i in range(total_hours):
        vm = vol_mult[i]
        reg = regimes[i]

        # Common crypto factor + asset-specific shocks
        z_mkt = rng.normal(0.0, 1.0)
        z_btc = rng.normal(0.0, 1.0)
        z_eth = rng.normal(0.0, 1.0)
        z_sol = rng.normal(0.0, 1.0)

        if reg == "bull":
            # Realistic 60-day bull cycle (+35% to +55%) with healthy 5-9% oscillations
            wave_btc = 0.00042 * np.sin(i / 52.0)
            wave_eth = 0.00062 * np.sin(i / 40.0 + 1.1)
            wave_sol = 0.00095 * np.sin(i / 32.0 + 2.2)

            r_btc = 0.00023 + wave_btc + vm * (0.0034 * z_mkt + 0.0020 * z_btc)
            r_eth = 0.00027 + wave_eth + vm * (0.0042 * z_mkt + 0.0034 * z_eth)
            r_sol = 0.00034 + wave_sol + vm * (0.0054 * z_mkt + 0.0052 * z_sol)

            if i == 60 * 24 - 1:
                btc_anchor = btc_p + r_btc
                eth_anchor = eth_p + r_eth
                sol_anchor = sol_p + r_sol

        elif reg == "sideways":
            # Choppy mean-reverting range with out-of-phase altcoin dispersion
            # (classic Smart Rebalancing sweet spot!)
            mr_btc = -0.0080 * (btc_p - btc_anchor)
            mr_eth = -0.0105 * (eth_p - eth_anchor)
            mr_sol = -0.0135 * (sol_p - sol_anchor)

            wave_btc = 0.0011 * np.sin(i / 34.0)
            wave_eth = 0.0017 * np.sin(i / 26.0 + 1.9)
            wave_sol = 0.0025 * np.sin(i / 21.0 + 3.7)

            r_btc = mr_btc + wave_btc + vm * (0.0040 * z_mkt + 0.0032 * z_btc)
            r_eth = mr_eth + wave_eth + vm * (0.0048 * z_mkt + 0.0052 * z_eth)
            r_sol = mr_sol + wave_sol + vm * (0.0062 * z_mkt + 0.0078 * z_sol)

        else:
            # Realistic 60-day macro correction (~-32% peak-to-trough) + relief recovery
            bear_idx = i - 120 * 24
            if bear_idx < 40 * 24:
                bounce = 0.0007 * np.sin(bear_idx / 30.0)
                r_btc = -0.00038 + bounce + vm * (0.0044 * z_mkt + 0.0024 * z_btc)
                r_eth = -0.00046 + 1.2 * bounce + vm * (0.0054 * z_mkt + 0.0036 * z_eth)
                r_sol = -0.00058 + 1.5 * bounce + vm * (0.0068 * z_mkt + 0.0054 * z_sol)
            else:
                r_btc = 0.00042 + vm * (0.0038 * z_mkt + 0.0022 * z_btc)
                r_eth = 0.00052 + vm * (0.0046 * z_mkt + 0.0032 * z_eth)
                r_sol = 0.00066 + vm * (0.0058 * z_mkt + 0.0048 * z_sol)

        # Clip extreme single-hour outlier tails to realistic crypto bounds (+/- 7%)
        r_btc = float(np.clip(r_btc, -0.055, 0.055))
        r_eth = float(np.clip(r_eth, -0.068, 0.068))
        r_sol = float(np.clip(r_sol, -0.085, 0.085))

        btc_p += r_btc
        eth_p += r_eth
        sol_p += r_sol

        btc_log_ret[i] = r_btc
        eth_log_ret[i] = r_eth
        sol_log_ret[i] = r_sol

        btc_prices[i] = round(float(np.exp(btc_p)), 2)
        eth_prices[i] = round(float(np.exp(eth_p)), 2)
        sol_prices[i] = round(float(np.exp(sol_p)), 2)

    df = pd.DataFrame(
        {
            "timestamp": [ts.isoformat() for ts in timestamps],
            "day_of_week": dows,
            "hour": hours,
            "regime": regimes,
            "BTC": btc_prices,
            "ETH": eth_prices,
            "SOL": sol_prices,
            "USDT": np.ones(total_hours, dtype=np.float64),
        }
    )

    # Precompute 200-period EMA for BTC, ETH, SOL so trend filter is always exact
    df["BTC_EMA200"] = df["BTC"].ewm(span=200, adjust=False).mean().round(2)
    df["ETH_EMA200"] = df["ETH"].ewm(span=200, adjust=False).mean().round(2)
    df["SOL_EMA200"] = df["SOL"].ewm(span=200, adjust=False).mean().round(2)
    return df


@lru_cache(maxsize=1)
def get_market_dataframe() -> pd.DataFrame:
    """Return cached 180-day hourly multi-regime market DataFrame."""
    return _generate_multi_regime_dataframe()


def get_regime_slice(regime: RegimeName = "all") -> pd.DataFrame:
    """Return full 180-day dataset or a single regime slice with intact EMA200."""
    df = get_market_dataframe()
    if regime == "all":
        return df.reset_index(drop=True)
    sliced = df[df["regime"] == regime].reset_index(drop=True)
    if sliced.empty:
        return df.reset_index(drop=True)
    return sliced


def get_tick_snapshot(tick_index: int) -> Dict[str, object]:
    """Return a single hourly bar snapshot (wraps seamlessly for endless live paper demo)."""
    df = get_market_dataframe()
    idx = tick_index % len(df)
    row = df.iloc[idx]
    prev_row = df.iloc[(idx - 24) % len(df)]
    return {
        "tick_index": int(idx),
        "timestamp": str(row["timestamp"]),
        "regime": str(row["regime"]),
        "prices": {
            "BTC": float(row["BTC"]),
            "ETH": float(row["ETH"]),
            "SOL": float(row["SOL"]),
            "USDT": 1.0,
        },
        "ema200": {
            "BTC": float(row["BTC_EMA200"]),
            "ETH": float(row["ETH_EMA200"]),
            "SOL": float(row["SOL_EMA200"]),
        },
        "change_24h_pct": {
            "BTC": round(((float(row["BTC"]) / float(prev_row["BTC"])) - 1.0) * 100.0, 2),
            "ETH": round(((float(row["ETH"]) / float(prev_row["ETH"])) - 1.0) * 100.0, 2),
            "SOL": round(((float(row["SOL"]) / float(prev_row["SOL"])) - 1.0) * 100.0, 2),
            "USDT": 0.0,
        },
    }
