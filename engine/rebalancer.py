"""
Core Smart Rebalancing Math Engine for StupidBot Studio V2.

Features:
  1. Multi-Asset Threshold Rebalancing (BTC / ETH / SOL / USDT, editable weights summing to 100%)
  2. EMA 200 Trend Filter (Defensive Shield): shifts risk-asset target weight into USDT
     whenever price closes below EMA 200 to cut bear-market drawdown.
  3. Trailing Stop & Partial Take-Profit:
     - Locks partial gains when an asset surges above +partial_tp_pct from avg entry.
     - Protects downside when an asset drops -trailing_stop_pct from its trailing high.
  4. Accurate fee & slippage modeling + sell-before-buy cash sequencing + min notional dust filter.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

RISK_ASSETS = ("BTC", "ETH", "SOL")
ALL_ASSETS = ("BTC", "ETH", "SOL", "USDT")


@dataclass
class RebalancerConfig:
    """User-configurable rebalancing & risk management parameters."""

    initial_capital: float = 10000.0
    target_allocations: Dict[str, float] = field(
        default_factory=lambda: {
            "BTC": 40.0,
            "ETH": 25.0,
            "SOL": 15.0,
            "USDT": 20.0,
        }
    )
    rebalance_threshold_pct: float = 3.0
    check_interval_hours: int = 1
    trading_fee_pct: float = 0.10
    slippage_pct: float = 0.05
    min_trade_usd: float = 15.0

    # EMA 200 Defensive Trend Filter (top viewer request!)
    ema200_filter_enabled: bool = True
    defensive_usdt_pct: float = 65.0  # Target USDT allocation when BTC < EMA200
    ema200_hysteresis_pct: float = 1.5  # ±1.5% buffer band to prevent EMA whipsaw overtrading

    # Trailing Stop & Partial Take-Profit (top viewer request!)
    trailing_stop_enabled: bool = True
    trailing_stop_pct: float = 8.0
    trailing_stop_sell_ratio: float = 0.35  # Trim 35% of asset on trailing stop trigger

    partial_tp_enabled: bool = True
    partial_tp_pct: float = 15.0
    partial_tp_sell_ratio: float = 0.25  # Lock 25% of asset on partial TP trigger

    def normalized_targets(self) -> Dict[str, float]:
        """Return target weights normalized to decimals summing to 1.0."""
        raw = {a: max(0.0, float(self.target_allocations.get(a, 0.0))) for a in ALL_ASSETS}
        total = sum(raw.values())
        if total <= 0:
            return {"BTC": 0.40, "ETH": 0.25, "SOL": 0.15, "USDT": 0.20}
        return {k: v / total for k, v in raw.items()}


@dataclass
class PortfolioState:
    """Live or simulated portfolio holdings and risk-tracker state."""

    balances: Dict[str, float]
    avg_entry_prices: Dict[str, float]
    trailing_peaks: Dict[str, float]
    peak_equity: float
    defensive_mode: bool = False
    total_rebalances: int = 0
    total_fees_paid: float = 0.0
    trailing_stop_hits: int = 0
    partial_tp_hits: int = 0
    buy_cooldown_bars: Dict[str, int] = field(default_factory=dict)

    def equity(self, prices: Dict[str, float]) -> float:
        return float(
            sum(self.balances.get(a, 0.0) * prices.get(a, 1.0) for a in ALL_ASSETS)
        )

    def weights(self, prices: Dict[str, float]) -> Dict[str, float]:
        eq = self.equity(prices)
        if eq <= 0:
            return {a: 0.0 for a in ALL_ASSETS}
        return {
            a: (self.balances.get(a, 0.0) * prices.get(a, 1.0)) / eq
            for a in ALL_ASSETS
        }


@dataclass
class ExecutedOrder:
    """Single executed rebalance/risk trade leg."""

    timestamp: str
    symbol: str
    side: str  # "BUY" or "SELL"
    quantity: float
    price: float
    quote_amount: float
    fee: float
    reason: str
    portfolio_value_after: float
    drift_before: float
    regime: str = "live"


def create_initial_portfolio(
    config: RebalancerConfig,
    prices: Dict[str, float],
    ema200: Optional[Dict[str, float]] = None,
) -> PortfolioState:
    """Initialize portfolio according to effective target allocations at bar 0."""
    targets, defensive = compute_effective_targets(config, prices, ema200)
    balances: Dict[str, float] = {}
    avg_entry: Dict[str, float] = {}
    peaks: Dict[str, float] = {}

    for asset in ALL_ASSETS:
        usd_alloc = config.initial_capital * targets[asset]
        price = float(prices.get(asset, 1.0))
        balances[asset] = usd_alloc / price if price > 0 else 0.0
        avg_entry[asset] = price
        peaks[asset] = price

    return PortfolioState(
        balances=balances,
        avg_entry_prices=avg_entry,
        trailing_peaks=peaks,
        peak_equity=config.initial_capital,
        defensive_mode=defensive,
    )


def compute_effective_targets(
    config: RebalancerConfig,
    prices: Dict[str, float],
    ema200: Optional[Dict[str, float]] = None,
    currently_defensive: bool = False,
) -> Tuple[Dict[str, float], bool]:
    """
    Compute effective target weights (0..1) taking EMA 200 Trend Filter into account.

    Uses a ±ema200_hysteresis_pct buffer band around EMA 200 to avoid whipsaw overtrading:
      - Enters Defensive Shield when BTC closes below EMA200 * (1 - hysteresis).
      - Exits Defensive Shield when BTC reclaims above EMA200 * (1 + hysteresis).
    """
    base = config.normalized_targets()
    if not config.ema200_filter_enabled or not ema200:
        return base, False

    btc_price = float(prices.get("BTC", 0.0))
    btc_ema = float(ema200.get("BTC", 0.0))
    if btc_price <= 0 or btc_ema <= 0:
        return base, False

    hyst = max(0.0, config.ema200_hysteresis_pct) / 100.0
    if currently_defensive:
        # Stay defensive until BTC convincingly reclaims above EMA200 + band
        defensive_now = btc_price < btc_ema * (1.0 + hyst)
    else:
        # Activate defensive shield once BTC breaks below EMA200 - band
        defensive_now = btc_price < btc_ema * (1.0 - hyst)

    if defensive_now:
        base_risk_sum = sum(base[a] for a in RISK_ASSETS)
        if base_risk_sum <= 1e-12:
            # Portfolio is already 100% USDT; never reduce stablecoin share or break 100% sum
            return {"BTC": 0.0, "ETH": 0.0, "SOL": 0.0, "USDT": 1.0}, True

        target_def_usdt = min(0.90, max(0.0, config.defensive_usdt_pct / 100.0))
        defensive_usdt = min(1.0, max(base["USDT"], target_def_usdt))
        risk_budget = max(0.0, 1.0 - defensive_usdt)

        effective: Dict[str, float] = {"USDT": defensive_usdt}
        for a in RISK_ASSETS:
            effective[a] = risk_budget * (base[a] / base_risk_sum)
        return effective, True

    return base, False


def calculate_max_drift_pct(
    current_weights: Dict[str, float],
    target_weights: Dict[str, float],
) -> float:
    """Return the maximum absolute percentage-point drift across all assets."""
    return max(
        abs(current_weights.get(a, 0.0) - target_weights.get(a, 0.0)) * 100.0
        for a in ALL_ASSETS
    )


def _execute_leg(
    state: PortfolioState,
    config: RebalancerConfig,
    timestamp: str,
    symbol: str,
    side: str,
    quote_usd: float,
    price: float,
    reason: str,
    drift_before: float,
    regime: str,
    prices: Dict[str, float],
) -> Optional[ExecutedOrder]:
    """Apply a single BUY or SELL order against USDT with fee and slippage."""
    if quote_usd < config.min_trade_usd or price <= 0:
        return None

    fee_rate = max(0.0, config.trading_fee_pct) / 100.0
    slip_rate = max(0.0, config.slippage_pct) / 100.0

    if side == "SELL":
        exec_price = price * (1.0 - slip_rate)
        max_qty = state.balances.get(symbol, 0.0)
        qty = min(max_qty, quote_usd / exec_price)
        actual_quote = qty * exec_price
        if actual_quote < config.min_trade_usd or qty <= 0:
            return None

        fee = actual_quote * fee_rate
        net_usdt = actual_quote - fee

        state.balances[symbol] = max(0.0, state.balances[symbol] - qty)
        state.balances["USDT"] = state.balances.get("USDT", 0.0) + net_usdt
        state.total_fees_paid += fee
        # Reset peak slightly on sell so trailing stop doesn't immediately refire
        state.trailing_peaks[symbol] = price
    else:
        exec_price = price * (1.0 + slip_rate)
        available_usdt = state.balances.get("USDT", 0.0)
        spend_usdt = min(available_usdt, quote_usd)
        if spend_usdt < config.min_trade_usd:
            return None

        fee = spend_usdt * fee_rate
        net_quote = spend_usdt - fee
        qty = net_quote / exec_price
        if qty <= 0:
            return None

        prev_qty = state.balances.get(symbol, 0.0)
        prev_entry = state.avg_entry_prices.get(symbol, exec_price)
        new_qty = prev_qty + qty
        if new_qty > 0:
            state.avg_entry_prices[symbol] = (
                (prev_qty * prev_entry) + (qty * exec_price)
            ) / new_qty

        state.balances["USDT"] = max(0.0, available_usdt - spend_usdt)
        state.balances[symbol] = new_qty
        state.total_fees_paid += fee
        state.trailing_peaks[symbol] = max(state.trailing_peaks.get(symbol, price), price)
        actual_quote = spend_usdt

    equity_after = state.equity(prices)
    state.peak_equity = max(state.peak_equity, equity_after)

    return ExecutedOrder(
        timestamp=timestamp,
        symbol=symbol,
        side=side,
        quantity=round(qty, 8),
        price=round(exec_price, 4),
        quote_amount=round(actual_quote, 2),
        fee=round(fee, 4),
        reason=reason,
        portfolio_value_after=round(equity_after, 2),
        drift_before=round(drift_before, 2),
        regime=regime,
    )


def evaluate_and_rebalance(
    state: PortfolioState,
    config: RebalancerConfig,
    timestamp: str,
    prices: Dict[str, float],
    ema200: Optional[Dict[str, float]] = None,
    regime: str = "live",
    allow_rebalance: bool = True,
) -> List[ExecutedOrder]:
    """
    Evaluate one market tick and execute any triggered risk rules or smart rebalance trades.

    Priority order:
      1. Update trailing peaks & peak equity.
      2. Check Partial Take-Profit (if enabled & asset gain >= partial_tp_pct).
      3. Check Trailing Stop (if enabled & drop from peak >= trailing_stop_pct).
      4. Evaluate Effective Targets (with EMA 200 Trend Filter if enabled).
      5. If max drift >= rebalance_threshold_pct (or EMA defensive state flipped),
         execute SELLs first, then BUYs to restore target weights cleanly.
    """
    orders: List[ExecutedOrder] = []
    current_equity = state.equity(prices)
    state.peak_equity = max(state.peak_equity, current_equity)

    # 1. Update trailing peaks and decrement per-asset buy cooldowns
    for asset in RISK_ASSETS:
        p = float(prices.get(asset, 0.0))
        if p > 0:
            state.trailing_peaks[asset] = max(state.trailing_peaks.get(asset, p), p)
        cd = state.buy_cooldown_bars.get(asset, 0)
        if cd > 1:
            state.buy_cooldown_bars[asset] = cd - 1
        elif cd == 1:
            state.buy_cooldown_bars.pop(asset, None)

    effective_targets, defensive_now = compute_effective_targets(
        config, prices, ema200, currently_defensive=state.defensive_mode
    )

    # 2. Partial Take-Profit check
    if config.partial_tp_enabled and config.partial_tp_pct > 0:
        for asset in RISK_ASSETS:
            qty = state.balances.get(asset, 0.0)
            price = float(prices.get(asset, 0.0))
            entry = float(state.avg_entry_prices.get(asset, price))
            if qty * price < config.min_trade_usd * 2.0 or entry <= 0:
                continue
            gain_pct = ((price / entry) - 1.0) * 100.0
            if gain_pct >= config.partial_tp_pct:
                sell_usd = qty * price * config.partial_tp_sell_ratio
                weights_now = state.weights(prices)
                drift = calculate_max_drift_pct(weights_now, effective_targets)
                order = _execute_leg(
                    state=state,
                    config=config,
                    timestamp=timestamp,
                    symbol=asset,
                    side="SELL",
                    quote_usd=sell_usd,
                    price=price,
                    reason=f"Partial Take-Profit (+{gain_pct:.1f}% >= +{config.partial_tp_pct:.1f}%)",
                    drift_before=drift,
                    regime=regime,
                    prices=prices,
                )
                if order:
                    orders.append(order)
                    state.partial_tp_hits += 1
                    # Advance entry price upward so TP doesn't fire every consecutive bar
                    state.avg_entry_prices[asset] = price
                    # Prevent immediate rebalance whipsaw re-buying what TP just locked
                    state.buy_cooldown_bars[asset] = 12

    # 3. Trailing Stop check
    if config.trailing_stop_enabled and config.trailing_stop_pct > 0:
        for asset in RISK_ASSETS:
            qty = state.balances.get(asset, 0.0)
            price = float(prices.get(asset, 0.0))
            peak = float(state.trailing_peaks.get(asset, price))
            if qty * price < config.min_trade_usd * 2.0 or peak <= 0:
                continue
            drop_pct = ((peak - price) / peak) * 100.0
            if drop_pct >= config.trailing_stop_pct:
                sell_usd = qty * price * config.trailing_stop_sell_ratio
                weights_now = state.weights(prices)
                drift = calculate_max_drift_pct(weights_now, effective_targets)
                order = _execute_leg(
                    state=state,
                    config=config,
                    timestamp=timestamp,
                    symbol=asset,
                    side="SELL",
                    quote_usd=sell_usd,
                    price=price,
                    reason=f"Trailing Stop (-{drop_pct:.1f}% from peak ${peak:,.0f})",
                    drift_before=drift,
                    regime=regime,
                    prices=prices,
                )
                if order:
                    orders.append(order)
                    state.trailing_stop_hits += 1
                    state.trailing_peaks[asset] = price
                    state.avg_entry_prices[asset] = price
                    state.buy_cooldown_bars[asset] = 12

    if not allow_rebalance:
        return orders

    # Update EMA200 defensive mode only on rebalance-eligible bars so regime flips are never silently dropped
    defensive_flipped = defensive_now != state.defensive_mode
    state.defensive_mode = defensive_now
    if defensive_flipped and not defensive_now:
        state.buy_cooldown_bars.clear()

    # 4. Smart Threshold Rebalancing (or EMA200 Regime Shift)
    current_weights = state.weights(prices)
    max_drift = calculate_max_drift_pct(current_weights, effective_targets)

    # Avoid fighting a just-fired trailing stop or partial take-profit
    just_trimmed_symbols = {
        o.symbol
        for o in orders
        if o.reason.startswith(("Trailing Stop", "Partial Take-Profit"))
    }
    cooling_symbols = {
        a for a in RISK_ASSETS
        if a in just_trimmed_symbols or state.buy_cooldown_bars.get(a, 0) > 0
    }

    # Intentional cash held during a post-TP/TS cooldown must not trigger hourly
    # micro-rebalances on other assets that haven't breached threshold themselves.
    if cooling_symbols:
        actionable_drifts = [
            abs(current_weights.get(a, 0.0) - effective_targets.get(a, 0.0)) * 100.0
            for a in RISK_ASSETS
            if not (a in cooling_symbols and current_weights.get(a, 0.0) < effective_targets.get(a, 0.0))
        ]
        trigger_drift = max(actionable_drifts) if actionable_drifts else 0.0
    else:
        trigger_drift = max_drift

    should_rebalance = (trigger_drift >= config.rebalance_threshold_pct) or defensive_flipped
    if not should_rebalance:
        return orders

    eq = state.equity(prices)
    sells: List[Tuple[str, float]] = []
    buys: List[Tuple[str, float]] = []

    for asset in RISK_ASSETS:
        target_usd = eq * effective_targets[asset]
        current_usd = state.balances.get(asset, 0.0) * prices.get(asset, 1.0)
        delta_usd = target_usd - current_usd
        if abs(delta_usd) < config.min_trade_usd:
            continue
        if delta_usd < 0:
            sells.append((asset, abs(delta_usd)))
        else:
            if asset not in cooling_symbols:
                buys.append((asset, delta_usd))

    if not sells and not buys:
        return orders

    if defensive_flipped:
        base_reason = (
            "EMA 200 Defensive Shield ON (Shift to USDT)"
            if defensive_now
            else "EMA 200 Bull Reclaim (Restore Risk Targets)"
        )
    else:
        base_reason = f"Smart Rebalance (Drift {max_drift:.2f}% >= {config.rebalance_threshold_pct:.1f}%)"

    executed_in_cycle = 0
    # Execute SELL legs first so proceeds replenish USDT for BUY legs
    for asset, amount_usd in sells:
        order = _execute_leg(
            state=state,
            config=config,
            timestamp=timestamp,
            symbol=asset,
            side="SELL",
            quote_usd=amount_usd,
            price=float(prices[asset]),
            reason=base_reason,
            drift_before=max_drift,
            regime=regime,
            prices=prices,
        )
        if order:
            orders.append(order)
            executed_in_cycle += 1

    for asset, amount_usd in buys:
        order = _execute_leg(
            state=state,
            config=config,
            timestamp=timestamp,
            symbol=asset,
            side="BUY",
            quote_usd=amount_usd,
            price=float(prices[asset]),
            reason=base_reason,
            drift_before=max_drift,
            regime=regime,
            prices=prices,
        )
        if order:
            orders.append(order)
            executed_in_cycle += 1

    if executed_in_cycle > 0:
        state.total_rebalances += 1

    return orders
