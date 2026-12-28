"""
Live Public Market Data Feed for Binance & Bitkub REST APIs
with automatic short-TTL caching and seamless offline fallback to bundled market data.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
import pandas as pd

from data.market_data import get_tick_snapshot

_PRICE_CACHE: Tuple[float, Dict[str, Any]] = (0.0, {})
CACHE_TTL_SEC = 30.0

BINANCE_TICKER_URL = "https://api.binance.com/api/v3/ticker/24hr"
BINANCE_KLINES_URL = "https://api.binance.com/api/v3/klines"
BITKUB_TICKER_URL = "https://api.bitkub.com/api/market/ticker"


async def fetch_live_prices(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Fetch real public ticker prices from Binance (USD/USDT) and Bitkub (THB).
    Falls back cleanly to bundled realistic dataset if network is unavailable or rate-limited.
    """
    global _PRICE_CACHE
    now = time.time()
    if not force_refresh and _PRICE_CACHE[1] and (now - _PRICE_CACHE[0]) < CACHE_TTL_SEC:
        return _PRICE_CACHE[1]

    binance_prices: Dict[str, Dict[str, float]] = {}
    bitkub_thb: Dict[str, Dict[str, float]] = {}
    sources_online: List[str] = []

    async with httpx.AsyncClient(timeout=3.0) as client:
        async def _get_binance() -> None:
            try:
                resp = await client.get(
                    BINANCE_TICKER_URL,
                    params={"symbols": '["BTCUSDT","ETHUSDT","SOLUSDT"]'},
                )
                if resp.is_success:
                    for item in resp.json():
                        sym = str(item.get("symbol", "")).replace("USDT", "")
                        if sym in ("BTC", "ETH", "SOL"):
                            binance_prices[sym] = {
                                "price_usd": round(float(item["lastPrice"]), 2),
                                "change_24h_pct": round(float(item["priceChangePercent"]), 2),
                                "volume_24h_usd": round(float(item.get("quoteVolume", 0.0)), 2),
                            }
                    if len(binance_prices) == 3:
                        sources_online.append("binance")
            except Exception:
                pass

        async def _get_bitkub() -> None:
            try:
                resp = await client.get(BITKUB_TICKER_URL)
                if resp.is_success:
                    data = resp.json()
                    for sym, bk_key in [("BTC", "THB_BTC"), ("ETH", "THB_ETH"), ("SOL", "THB_SOL"), ("USDT", "THB_USDT")]:
                        if bk_key in data:
                            row = data[bk_key]
                            bitkub_thb[sym] = {
                                "price_thb": round(float(row.get("last", 0.0)), 2),
                                "change_24h_pct": round(float(row.get("percentChange", 0.0)), 2),
                            }
                    if bitkub_thb:
                        sources_online.append("bitkub")
            except Exception:
                pass

        await asyncio.gather(_get_binance(), _get_bitkub())

    # Fallback snapshot if Binance is offline
    fallback = get_tick_snapshot(1800)
    usd_thb_rate = bitkub_thb.get("USDT", {}).get("price_thb") or 34.50

    unified: Dict[str, Dict[str, Any]] = {}
    for sym in ("BTC", "ETH", "SOL", "USDT"):
        if sym == "USDT":
            unified[sym] = {
                "price_usd": 1.0,
                "price_thb": round(usd_thb_rate, 2),
                "change_24h_pct": 0.0,
                "source": "bitkub" if "USDT" in bitkub_thb else "pegged",
            }
            continue

        if sym in binance_prices:
            p_usd = binance_prices[sym]["price_usd"]
            chg = binance_prices[sym]["change_24h_pct"]
            src = "binance"
        else:
            p_usd = float(fallback["prices"][sym])  # type: ignore[index]
            chg = float(fallback["change_24h_pct"][sym])  # type: ignore[index]
            src = "bundled_fallback"

        p_thb = (
            bitkub_thb[sym]["price_thb"]
            if sym in bitkub_thb
            else round(p_usd * usd_thb_rate, 2)
        )
        unified[sym] = {
            "price_usd": p_usd,
            "price_thb": p_thb,
            "change_24h_pct": chg,
            "source": src,
        }

    payload = {
        "ok": True,
        "live_connected": len(sources_online) > 0,
        "sources_online": sources_online or ["bundled_fallback"],
        "usd_thb_rate": round(usd_thb_rate, 2),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "assets": unified,
    }
    _PRICE_CACHE = (now, payload)
    return payload


ALLOWED_KLINE_INTERVALS = frozenset({"1h"})


async def fetch_binance_hourly_dataframe(
    limit: int = 500,
    interval: str = "1h",
) -> Optional[pd.DataFrame]:
    """
    Fetch real recent hourly klines from Binance for BTCUSDT, ETHUSDT, SOLUSDT
    to optionally run Backtest Lab on live exchange history!
    Returns None if offline or rate-limited so caller gracefully falls back.
    """
    if interval not in ALLOWED_KLINE_INTERVALS:
        raise ValueError(f"Unsupported timeframe '{interval}'. Allowed: {sorted(ALLOWED_KLINE_INTERVALS)}")
    try:
        async with httpx.AsyncClient(timeout=4.5) as client:
            series: Dict[str, List[Tuple[int, float]]] = {}
            for sym in ("BTC", "ETH", "SOL"):
                resp = await client.get(
                    BINANCE_KLINES_URL,
                    params={"symbol": f"{sym}USDT", "interval": interval, "limit": min(max(limit, 220), 1000)},
                )
                if not resp.is_success:
                    return None
                rows = resp.json()
                if len(rows) < 220:
                    return None
                series[sym] = [(int(r[0]), float(r[4])) for r in rows]

        n = min(len(series["BTC"]), len(series["ETH"]), len(series["SOL"]))
        btc_rows = series["BTC"][-n:]
        eth_rows = series["ETH"][-n:]
        sol_rows = series["SOL"][-n:]
        timestamps = [
            datetime.fromtimestamp(btc_rows[i][0] / 1000.0, tz=timezone.utc)
            for i in range(n)
        ]
        df = pd.DataFrame(
            {
                "timestamp": [ts.isoformat() for ts in timestamps],
                "day_of_week": [ts.weekday() for ts in timestamps],
                "hour": [ts.hour for ts in timestamps],
                "regime": ["live_binance"] * n,
                "BTC": [btc_rows[i][1] for i in range(n)],
                "ETH": [eth_rows[i][1] for i in range(n)],
                "SOL": [sol_rows[i][1] for i in range(n)],
                "USDT": [1.0] * n,
            }
        )
        df["BTC_EMA200"] = df["BTC"].ewm(span=200, adjust=False).mean().round(2)
        df["ETH_EMA200"] = df["ETH"].ewm(span=200, adjust=False).mean().round(2)
        df["SOL_EMA200"] = df["SOL"].ewm(span=200, adjust=False).mean().round(2)
        return df
    except Exception:
        return None
