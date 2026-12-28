"""
Strategy Backtest & Benchmark Engine for StupidBot Studio V2.

Compares 4 strategies on the exact same OHLCV dataset:
  1. Buy & Hold (initial target weights held passively)
  2. Periodic DCA (weekly equal tranches deployed into target weights)
  3. StupidBot Rebalancing V2 (smart threshold rebalancing + optional Trailing Stop & Partial TP)
  4. StupidBot V2 + EMA200 Shield (full strategy with EMA 200 defensive filter)

Produces all analytics required for the 5 Dashboard ECharts visualizations:
  - Equity curves + drawdown overlay + Buy/Sell rebalance markers (Line/Area Chart)
  - Current vs Target Asset Allocation (Pie Chart)
  - Profit & Cost Attribution Breakdown (Donut Chart)
  - 7x24 Day-of-Week x Hour-of-Day Volatility & Rebalance Profit Matrix (Heatmap)
  - Bull / Sideways / Bear Regime Head-to-Head Benchmark (Bar Chart)
"""

from __future__ import annotations

import copy
import math
import threading
from collections import OrderedDict
from dataclasses import asdict
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from data.market_data import RegimeName, get_market_dataframe, get_regime_slice
from engine.rebalancer import (
    ALL_ASSETS,
    RISK_ASSETS,
    ExecutedOrder,
    RebalancerConfig,
    create_initial_portfolio,
    evaluate_and_rebalance,
)


def _compute_max_drawdown_pct(equity_series: np.ndarray) -> Tuple[float, np.ndarray]:
    """Return (max_drawdown_pct_negative, drawdown_pct_series)."""
    if len(equity_series) == 0:
        return 0.0, np.array([], dtype=np.float64)
    running_peak = np.maximum.accumulate(equity_series)
    dd = np.where(running_peak > 0, ((equity_series - running_peak) / running_peak) * 100.0, 0.0)
    return round(float(np.min(dd)), 2), dd


def _compute_sharpe_ratio(equity_series: np.ndarray, periods_per_year: int = 24 * 365) -> float:
    """Compute annualized Sharpe ratio from hourly equity curve."""
    if len(equity_series) < 3:
        return 0.0
    prev = equity_series[:-1]
    curr = equity_series[1:]
    valid = prev > 0
    if not np.any(valid):
        return 0.0
    returns = (curr[valid] - prev[valid]) / prev[valid]
    std = float(np.std(returns))
    if std <= 1e-12:
        return 0.0
    mean = float(np.mean(returns))
    return round((mean / std) * math.sqrt(periods_per_year), 2)


def _compute_annualized_return_pct(total_return_pct: float, total_hours: int) -> float:
    """Annualize total return over the simulation span."""
    if total_hours <= 0:
        return 0.0
    years = total_hours / (24.0 * 365.0)
    if years <= 0:
        return 0.0
    growth = 1.0 + (total_return_pct / 100.0)
    if growth <= 0:
        return -100.0
    ann = (growth ** (1.0 / years) - 1.0) * 100.0
    return round(float(np.clip(ann, -100.0, 999.9)), 2)


def _simulate_buy_and_hold(df: pd.DataFrame, config: RebalancerConfig) -> np.ndarray:
    """Simulate passive Buy & Hold from initial target weights."""
    targets = config.normalized_targets()
    first = df.iloc[0]
    fee_factor = 1.0 - (config.trading_fee_pct / 100.0)

    units = {}
    for asset in ALL_ASSETS:
        usd = config.initial_capital * targets[asset]
        price = float(first[asset])
        if asset == "USDT":
            units[asset] = usd
        else:
            units[asset] = (usd * fee_factor) / price

    equity = (
        units["BTC"] * df["BTC"].to_numpy(dtype=np.float64)
        + units["ETH"] * df["ETH"].to_numpy(dtype=np.float64)
        + units["SOL"] * df["SOL"].to_numpy(dtype=np.float64)
        + units["USDT"]
    )
    return equity


def _simulate_periodic_dca(df: pd.DataFrame, config: RebalancerConfig) -> np.ndarray:
    """Simulate weekly Periodic DCA deploying initial capital evenly over the window."""
    targets = config.normalized_targets()
    n = len(df)
    interval = 7 * 24  # weekly DCA
    tranche_indices = list(range(0, n, interval))
    num_tranches = max(1, len(tranche_indices))
    tranche_usd = config.initial_capital / num_tranches
    fee_factor = 1.0 - (config.trading_fee_pct / 100.0)

    cash_reserve = config.initial_capital
    holdings = {a: 0.0 for a in ALL_ASSETS}
    equity = np.zeros(n, dtype=np.float64)

    btc_arr = df["BTC"].to_numpy(dtype=np.float64)
    eth_arr = df["ETH"].to_numpy(dtype=np.float64)
    sol_arr = df["SOL"].to_numpy(dtype=np.float64)
    tranche_set = set(tranche_indices)

    for i in range(n):
        if i in tranche_set and cash_reserve > 1e-6:
            deploy = min(cash_reserve, tranche_usd)
            cash_reserve -= deploy
            holdings["BTC"] += (deploy * targets["BTC"] * fee_factor) / btc_arr[i]
            holdings["ETH"] += (deploy * targets["ETH"] * fee_factor) / eth_arr[i]
            holdings["SOL"] += (deploy * targets["SOL"] * fee_factor) / sol_arr[i]
            holdings["USDT"] += deploy * targets["USDT"]

        equity[i] = (
            holdings["BTC"] * btc_arr[i]
            + holdings["ETH"] * eth_arr[i]
            + holdings["SOL"] * sol_arr[i]
            + holdings["USDT"]
            + cash_reserve
        )
    return equity


def _simulate_rebalancer(
    df: pd.DataFrame,
    config: RebalancerConfig,
    force_ema200: Optional[bool] = None,
) -> Tuple[np.ndarray, List[ExecutedOrder], Dict[str, Any]]:
    """Run bar-by-bar simulation using the exact Rebalancer engine."""
    sim_cfg = RebalancerConfig(
        initial_capital=config.initial_capital,
        target_allocations=dict(config.target_allocations),
        rebalance_threshold_pct=config.rebalance_threshold_pct,
        check_interval_hours=max(1, config.check_interval_hours),
        trading_fee_pct=config.trading_fee_pct,
        slippage_pct=config.slippage_pct,
        min_trade_usd=config.min_trade_usd,
        ema200_filter_enabled=(
            config.ema200_filter_enabled if force_ema200 is None else force_ema200
        ),
        defensive_usdt_pct=config.defensive_usdt_pct,
        trailing_stop_enabled=config.trailing_stop_enabled,
        trailing_stop_pct=config.trailing_stop_pct,
        trailing_stop_sell_ratio=config.trailing_stop_sell_ratio,
        partial_tp_enabled=config.partial_tp_enabled,
        partial_tp_pct=config.partial_tp_pct,
        partial_tp_sell_ratio=config.partial_tp_sell_ratio,
    )

    first = df.iloc[0]
    first_prices = {
        "BTC": float(first["BTC"]),
        "ETH": float(first["ETH"]),
        "SOL": float(first["SOL"]),
        "USDT": 1.0,
    }
    first_ema = {
        "BTC": float(first["BTC_EMA200"]),
        "ETH": float(first["ETH_EMA200"]),
        "SOL": float(first["SOL_EMA200"]),
    }

    state = create_initial_portfolio(sim_cfg, first_prices, first_ema)
    n = len(df)
    equity = np.zeros(n, dtype=np.float64)
    all_orders: List[ExecutedOrder] = []
    defensive_hours = 0

    timestamps = df["timestamp"].tolist()
    regimes = df["regime"].tolist()
    btc_arr = df["BTC"].to_numpy(dtype=np.float64)
    eth_arr = df["ETH"].to_numpy(dtype=np.float64)
    sol_arr = df["SOL"].to_numpy(dtype=np.float64)
    btc_ema = df["BTC_EMA200"].to_numpy(dtype=np.float64)
    eth_ema = df["ETH_EMA200"].to_numpy(dtype=np.float64)
    sol_ema = df["SOL_EMA200"].to_numpy(dtype=np.float64)

    for i in range(n):
        prices = {
            "BTC": float(btc_arr[i]),
            "ETH": float(eth_arr[i]),
            "SOL": float(sol_arr[i]),
            "USDT": 1.0,
        }
        ema = {
            "BTC": float(btc_ema[i]),
            "ETH": float(eth_ema[i]),
            "SOL": float(sol_ema[i]),
        }
        if i > 0:
            allow_rebal = (i % sim_cfg.check_interval_hours) == 0
            orders = evaluate_and_rebalance(
                state=state,
                config=sim_cfg,
                timestamp=str(timestamps[i]),
                prices=prices,
                ema200=ema,
                regime=str(regimes[i]),
                allow_rebalance=allow_rebal,
            )
            if orders:
                all_orders.extend(orders)

        if state.defensive_mode:
            defensive_hours += 1
        equity[i] = state.equity(prices)

    last_prices = {
        "BTC": float(btc_arr[-1]),
        "ETH": float(eth_arr[-1]),
        "SOL": float(sol_arr[-1]),
        "USDT": 1.0,
    }
    final_weights = {k: round(v * 100.0, 2) for k, v in state.weights(last_prices).items()}
    meta = {
        "total_rebalances": state.total_rebalances,
        "total_trades": len(all_orders),
        "total_fees_paid": round(state.total_fees_paid, 2),
        "trailing_stop_hits": state.trailing_stop_hits,
        "partial_tp_hits": state.partial_tp_hits,
        "defensive_hours_pct": round((defensive_hours / max(1, n)) * 100.0, 1),
        "final_weights_pct": final_weights,
        "final_balances": {k: round(v, 6) for k, v in state.balances.items()},
    }
    return equity, all_orders, meta


def _build_heatmap_7x24(df: pd.DataFrame, orders: List[ExecutedOrder]) -> Dict[str, Any]:
    """
    Build 7x24 (Day-of-Week x Hour-of-Day) Volatility & Rebalance Activity/Profit Density Matrix.
    ECharts heatmap format: [[hour_idx (0..23), day_idx (0..6), score (0..100)], ...]
    """
    btc_ret = df["BTC"].pct_change().abs().fillna(0.0).to_numpy(dtype=np.float64)
    eth_ret = df["ETH"].pct_change().abs().fillna(0.0).to_numpy(dtype=np.float64)
    sol_ret = df["SOL"].pct_change().abs().fillna(0.0).to_numpy(dtype=np.float64)
    composite_vol = (0.45 * btc_ret + 0.30 * eth_ret + 0.25 * sol_ret) * 100.0

    vol_grid = np.zeros((7, 24), dtype=np.float64)
    count_grid = np.zeros((7, 24), dtype=np.float64)
    trade_grid = np.zeros((7, 24), dtype=np.float64)

    dows = df["day_of_week"].to_numpy(dtype=np.int64)
    hours = df["hour"].to_numpy(dtype=np.int64)

    for i in range(len(df)):
        d, h = int(dows[i]), int(hours[i])
        vol_grid[d, h] += composite_vol[i]
        count_grid[d, h] += 1.0

    avg_vol = np.divide(vol_grid, np.maximum(1.0, count_grid))

    # Map order timestamps onto day x hour grid
    ts_to_dh = {
        str(ts): (int(d), int(h))
        for ts, d, h in zip(df["timestamp"].tolist(), dows.tolist(), hours.tolist())
    }
    for o in orders:
        dh = ts_to_dh.get(o.timestamp)
        if dh:
            trade_grid[dh[0], dh[1]] += 1.0

    # Combine normalized volatility (65%) + rebalance trigger density (35%) into 0..100 score
    v_min, v_max = float(np.min(avg_vol)), float(np.max(avg_vol))
    v_norm = (avg_vol - v_min) / max(1e-9, (v_max - v_min))
    t_max = max(1.0, float(np.max(trade_grid)))
    t_norm = trade_grid / t_max

    score_grid = np.clip((0.65 * v_norm + 0.35 * t_norm) * 100.0, 4.0, 100.0)

    day_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    day_labels_th = ["จันทร์", "อังคาร", "พุธ", "พฤหัส", "ศุกร์", "เสาร์", "อาทิตย์"]
    hour_labels = [f"{h:02d}:00" for h in range(24)]

    cells: List[List[Any]] = []
    best_cell = (0, 0, -1.0)
    for d in range(7):
        for h in range(24):
            val = round(float(score_grid[d, h]), 1)
            cells.append([h, d, val])
            if val > best_cell[2]:
                best_cell = (d, h, val)

    return {
        "days": day_labels,
        "days_th": day_labels_th,
        "hours": hour_labels,
        "data": cells,
        "golden_hour": {
            "day": day_labels[best_cell[0]],
            "day_th": day_labels_th[best_cell[0]],
            "hour_utc": f"{best_cell[1]:02d}:00 UTC",
            "hour_th": f"{(best_cell[1] + 7) % 24:02d}:00 น. (ICT)",
            "score": best_cell[2],
        },
    }


def _build_regime_benchmarks(config: RebalancerConfig) -> List[Dict[str, Any]]:
    """Evaluate Buy & Hold vs DCA vs StupidBot V2 vs V2+EMA200 across all 3 regimes."""
    results: List[Dict[str, Any]] = []
    regime_meta = [
        ("bull", "Bull Market", "ตลาดขาขึ้น (60 วัน)"),
        ("sideways", "Sideways Chop", "ตลาดไซด์เวย์ (60 วัน)"),
        ("bear", "Bear & Recovery", "ตลาดขาลง & ฟื้นตัว (60 วัน)"),
    ]
    for key, label_en, label_th in regime_meta:
        rdf = get_regime_slice(key)  # type: ignore[arg-type]
        bh_eq = _simulate_buy_and_hold(rdf, config)
        dca_eq = _simulate_periodic_dca(rdf, config)
        v2_eq, _, _ = _simulate_rebalancer(rdf, config, force_ema200=False)
        ema_eq, _, _ = _simulate_rebalancer(rdf, config, force_ema200=True)

        cap = config.initial_capital
        bh_ret = round(((bh_eq[-1] / cap) - 1.0) * 100.0, 2)
        dca_ret = round(((dca_eq[-1] / cap) - 1.0) * 100.0, 2)
        v2_ret = round(((v2_eq[-1] / cap) - 1.0) * 100.0, 2)
        ema_ret = round(((ema_eq[-1] / cap) - 1.0) * 100.0, 2)

        bh_dd, _ = _compute_max_drawdown_pct(bh_eq)
        ema_dd, _ = _compute_max_drawdown_pct(ema_eq)

        results.append(
            {
                "regime": key,
                "label": label_en,
                "label_th": label_th,
                "buy_and_hold_pct": bh_ret,
                "dca_pct": dca_ret,
                "stupidbot_v2_pct": v2_ret,
                "stupidbot_ema200_pct": ema_ret,
                "buy_and_hold_max_dd_pct": bh_dd,
                "stupidbot_ema200_max_dd_pct": ema_dd,
            }
        )
    return results


def _build_monthly_returns(df: pd.DataFrame, equity: np.ndarray, bh_equity: np.ndarray) -> List[Dict[str, Any]]:
    """Aggregate monthly return breakdown for clean tabular/bar inspection."""
    months = pd.to_datetime(df["timestamp"]).dt.strftime("%Y-%m").tolist()
    monthly: List[Dict[str, Any]] = []
    if not months:
        return monthly

    start_idx = 0
    for i in range(1, len(months) + 1):
        if i == len(months) or months[i] != months[start_idx]:
            end_idx = i - 1
            eq_start = float(equity[start_idx])
            eq_end = float(equity[end_idx])
            bh_start = float(bh_equity[start_idx])
            bh_end = float(bh_equity[end_idx])
            bot_ret = ((eq_end / eq_start) - 1.0) * 100.0 if eq_start > 0 else 0.0
            bh_ret = ((bh_end / bh_start) - 1.0) * 100.0 if bh_start > 0 else 0.0
            monthly.append(
                {
                    "month": months[start_idx],
                    "bot_return_pct": round(bot_ret, 2),
                    "buy_and_hold_pct": round(bh_ret, 2),
                    "alpha_pct": round(bot_ret - bh_ret, 2),
                }
            )
            start_idx = i
    return monthly


_BACKTEST_CACHE: "OrderedDict[Tuple[Any, ...], Dict[str, Any]]" = OrderedDict()
_BACKTEST_CACHE_LOCK = threading.Lock()
_BACKTEST_CACHE_MAX = 32


def _config_cache_key(config: RebalancerConfig, regime: str) -> Tuple[Any, ...]:
    t = config.normalized_targets()
    return (
        regime,
        round(config.initial_capital, 4),
        round(t["BTC"], 6),
        round(t["ETH"], 6),
        round(t["SOL"], 6),
        round(t["USDT"], 6),
        round(config.rebalance_threshold_pct, 4),
        int(config.check_interval_hours),
        round(config.trading_fee_pct, 4),
        round(config.slippage_pct, 4),
        round(config.min_trade_usd, 4),
        bool(config.ema200_filter_enabled),
        round(config.defensive_usdt_pct, 4),
        round(config.ema200_hysteresis_pct, 4),
        bool(config.trailing_stop_enabled),
        round(config.trailing_stop_pct, 4),
        round(config.trailing_stop_sell_ratio, 4),
        bool(config.partial_tp_enabled),
        round(config.partial_tp_pct, 4),
        round(config.partial_tp_sell_ratio, 4),
    )


def run_backtest(
    config: RebalancerConfig,
    regime: RegimeName = "all",
    custom_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """
    Execute full comparative strategy backtest and return structured analytics payload
    ready for REST API and ECharts rendering.
    """
    cache_key: Optional[Tuple[Any, ...]] = None
    if custom_df is None:
        cache_key = _config_cache_key(config, regime)
        with _BACKTEST_CACHE_LOCK:
            cached = _BACKTEST_CACHE.get(cache_key)
            if cached is not None:
                _BACKTEST_CACHE.move_to_end(cache_key)
                return copy.deepcopy(cached)

    df = custom_df.reset_index(drop=True) if custom_df is not None else get_regime_slice(regime)
    if df.empty:
        raise ValueError("Market dataset cannot be empty")
    total_hours = len(df)
    cap = config.initial_capital

    bh_eq = _simulate_buy_and_hold(df, config)
    dca_eq = _simulate_periodic_dca(df, config)
    v2_eq, v2_orders, v2_meta = _simulate_rebalancer(df, config, force_ema200=False)
    ema_eq, ema_orders, ema_meta = _simulate_rebalancer(df, config, force_ema200=True)

    # Choose primary bot curve based on user's EMA 200 toggle
    primary_eq = ema_eq if config.ema200_filter_enabled else v2_eq
    primary_orders = ema_orders if config.ema200_filter_enabled else v2_orders
    primary_meta = ema_meta if config.ema200_filter_enabled else v2_meta

    def summarize(eq: np.ndarray, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        final_val = round(float(eq[-1]), 2)
        tot_ret = round(((final_val / cap) - 1.0) * 100.0, 2)
        ann_ret = _compute_annualized_return_pct(tot_ret, total_hours)
        max_dd, _ = _compute_max_drawdown_pct(eq)
        sharpe = _compute_sharpe_ratio(eq)
        out = {
            "final_equity": final_val,
            "net_profit_usd": round(final_val - cap, 2),
            "total_return_pct": tot_ret,
            "annualized_return_pct": ann_ret,
            "max_drawdown_pct": max_dd,
            "sharpe_ratio": sharpe,
        }
        if extra:
            out.update(extra)
        return out

    bh_summary = summarize(bh_eq)
    dca_summary = summarize(dca_eq)
    v2_summary = summarize(v2_eq, v2_meta)
    ema_summary = summarize(ema_eq, ema_meta)
    primary_summary = ema_summary if config.ema200_filter_enabled else v2_summary

    rebalance_alpha_pct = round(
        primary_summary["total_return_pct"] - bh_summary["total_return_pct"], 2
    )
    drawdown_saved_pct = round(
        abs(bh_summary["max_drawdown_pct"]) - abs(primary_summary["max_drawdown_pct"]), 2
    )
    primary_summary["rebalance_alpha_pct"] = rebalance_alpha_pct
    primary_summary["drawdown_saved_pct"] = drawdown_saved_pct

    # Profit & Cost Attribution Donut Breakdown (absolute magnitudes + signed USD)
    market_trend_usd = round(bh_summary["net_profit_usd"], 2)
    rebalance_alpha_usd = round(v2_summary["final_equity"] - bh_summary["final_equity"], 2)
    ema_shield_usd = round(
        (ema_summary["final_equity"] - v2_summary["final_equity"])
        if config.ema200_filter_enabled
        else 0.0,
        2,
    )
    fees_usd = round(float(primary_meta["total_fees_paid"]), 2)

    donut_attribution = [
        {
            "name": "Market Trend",
            "key": "market_trend",
            "value": round(max(abs(market_trend_usd), 25.0), 2),
            "signed_usd": market_trend_usd,
            "color": "#1E40AF",
        },
        {
            "name": "Rebalance Alpha",
            "key": "rebalance_alpha",
            "value": round(max(abs(rebalance_alpha_usd), 15.0), 2),
            "signed_usd": rebalance_alpha_usd,
            "color": "#0F766E",
        },
        {
            "name": "EMA200 Shield",
            "key": "defensive_shield",
            "value": round(abs(ema_shield_usd), 2) if config.ema200_filter_enabled else 0.0,
            "signed_usd": round(ema_shield_usd, 2),
            "color": "#475569",
        },
        {
            "name": "Fees & Slippage",
            "key": "trading_fees",
            "value": round(fees_usd, 2),
            "signed_usd": -fees_usd,
            "color": "#B45309",
        },
    ]

    # Downsample equity curves cleanly (~180 points) for crisp ECharts rendering
    step = max(1, total_hours // 180)
    indices = list(range(0, total_hours, step))
    if indices[-1] != total_hours - 1:
        indices.append(total_hours - 1)

    _, primary_dd = _compute_max_drawdown_pct(primary_eq)
    _, bh_dd = _compute_max_drawdown_pct(bh_eq)

    timestamps_ds = [str(df.iloc[i]["timestamp"])[:16].replace("T", " ") for i in indices]
    ts_to_ds_idx = {str(df.iloc[i]["timestamp"])[:16].replace("T", " "): pos for pos, i in enumerate(indices)}

    # Map up to 48 representative Buy/Sell markers onto the downsampled timeline
    buy_markers: List[Dict[str, Any]] = []
    sell_markers: List[Dict[str, Any]] = []
    marker_stride = max(1, len(primary_orders) // 40)
    for o in primary_orders[::marker_stride]:
        # Snap timestamp to nearest downsampled index
        o_ts = o.timestamp[:16].replace("T", " ")
        best_pos = ts_to_ds_idx.get(o_ts)
        if best_pos is None:
            # Find closest timestamp lexicographically
            best_pos = min(
                range(len(timestamps_ds)),
                key=lambda k: abs(
                    pd.Timestamp(timestamps_ds[k]).value - pd.Timestamp(o_ts).value
                ),
            )
        marker = {
            "coord": [timestamps_ds[best_pos], round(float(primary_eq[indices[best_pos]]), 2)],
            "symbol": o.symbol,
            "side": o.side,
            "quote_amount": o.quote_amount,
            "reason": o.reason,
        }
        if o.side == "BUY":
            buy_markers.append(marker)
        else:
            sell_markers.append(marker)

    # Current vs Target Allocation Pie comparison
    target_pct = {k: round(v * 100.0, 1) for k, v in config.normalized_targets().items()}
    allocation_pie = [
        {
            "asset": a,
            "current_pct": primary_meta["final_weights_pct"].get(a, target_pct[a]),
            "target_pct": target_pct[a],
        }
        for a in ALL_ASSETS
    ]

    heatmap = _build_heatmap_7x24(df, primary_orders)
    regime_benchmarks = _build_regime_benchmarks(config)
    monthly_returns = _build_monthly_returns(df, primary_eq, bh_eq)

    result = {
        "regime": regime,
        "total_bars": total_hours,
        "days": round(total_hours / 24.0, 1),
        "initial_capital": cap,
        "ema200_active": config.ema200_filter_enabled,
        "summary": {
            "primary": primary_summary,
            "buy_and_hold": bh_summary,
            "dca": dca_summary,
            "stupidbot_v2": v2_summary,
            "stupidbot_ema200": ema_summary,
        },
        "equity_curve": {
            "timestamps": timestamps_ds,
            "primary": [round(float(primary_eq[i]), 2) for i in indices],
            "stupidbot_v2": [round(float(v2_eq[i]), 2) for i in indices],
            "stupidbot_ema200": [round(float(ema_eq[i]), 2) for i in indices],
            "buy_and_hold": [round(float(bh_eq[i]), 2) for i in indices],
            "dca": [round(float(dca_eq[i]), 2) for i in indices],
            "drawdown_primary": [round(float(primary_dd[i]), 2) for i in indices],
            "drawdown_bh": [round(float(bh_dd[i]), 2) for i in indices],
            "buy_markers": buy_markers,
            "sell_markers": sell_markers,
        },
        "allocation_pie": allocation_pie,
        "profit_attribution_donut": donut_attribution,
        "heatmap_7x24": heatmap,
        "regime_benchmarks": regime_benchmarks,
        "monthly_returns": monthly_returns,
        "recent_trades": [asdict(o) for o in primary_orders[-120:][::-1]],
    }
    if cache_key is not None:
        with _BACKTEST_CACHE_LOCK:
            _BACKTEST_CACHE[cache_key] = copy.deepcopy(result)
            while len(_BACKTEST_CACHE) > _BACKTEST_CACHE_MAX:
                _BACKTEST_CACHE.popitem(last=False)
    return result
