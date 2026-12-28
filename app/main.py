"""
StupidBot Studio — Smart Rebalancing Bot V2
Production FastAPI Application + Real-Time Paper Bot Engine + WebSocket/SSE Stream.

Run locally:
    uvicorn app.main:app --host 127.0.0.1 --port 8000
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import math
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Set

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app import APP_CHANNEL, APP_TITLE, APP_VERSION
from app.database import (
    BASE_DIR,
    BUNDLE_DIR,
    ENV_FILE_PATH,
    Database,
    mask_secret,
    read_local_env,
    update_local_env,
)
from app.models import (
    BacktestRequest,
    BotConfigPayload,
    BotResetRequest,
    BotStartRequest,
    BotTickRequest,
    NotifyTestRequest,
    SettingsUpdateRequest,
)
from data.market_data import get_market_dataframe, get_tick_snapshot
from engine.backtester import run_backtest
from engine.notifier import AsyncNotifier, NotifierConfig
from engine.rebalancer import (
    ALL_ASSETS,
    RISK_ASSETS,
    PortfolioState,
    RebalancerConfig,
    calculate_max_drift_pct,
    compute_effective_targets,
    create_initial_portfolio,
    evaluate_and_rebalance,
)
from exchanges.adapters import BinanceAdapter, BitkubAdapter, PaperExchangeAdapter
from exchanges.market_feed import fetch_binance_hourly_dataframe, fetch_live_prices

STATIC_DIR = BUNDLE_DIR / "static"
BRAND_DIR = BUNDLE_DIR / "brand"

ALLOWED_TRADE_SYMBOLS = frozenset({"ALL", "BTC", "ETH", "SOL", "USDT"})
ALLOWED_TRADE_SIDES = frozenset({"ALL", "BUY", "SELL"})
ALLOWED_BRAND_EXTS = frozenset({".svg", ".png", ".ico", ".json"})
_CSV_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula injection (= + - @ \\t \\r) on string CSV cells."""
    if isinstance(value, (int, float)):
        return value
    text = "" if value is None else str(value)
    stripped = text.lstrip(" ")
    if stripped and stripped[0] in _CSV_FORMULA_PREFIXES:
        return "'" + text
    return text


def _validate_trade_filters(
    symbol: Optional[str],
    side: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    """Enforce strict allowlists for trade query symbol & side filters (returns 422 on invalid input)."""
    norm_sym: Optional[str] = None
    norm_side: Optional[str] = None
    if symbol is not None and symbol.strip() != "":
        norm_sym = symbol.strip().upper()
        if norm_sym not in ALLOWED_TRADE_SYMBOLS:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid symbol '{symbol}'. Allowed: {sorted(ALLOWED_TRADE_SYMBOLS)}",
            )
    if side is not None and side.strip() != "":
        norm_side = side.strip().upper()
        if norm_side not in ALLOWED_TRADE_SIDES:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid side '{side}'. Allowed: {sorted(ALLOWED_TRADE_SIDES)}",
            )
    return norm_sym, norm_side

# Clean inline fallback SVGs served if brand-designer's files are not yet on disk
FALLBACK_SVGS: Dict[str, str] = {
    "stupidbot-logo.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">'
        '<rect width="64" height="64" rx="16" fill="#0B3954"/>'
        '<rect x="14" y="18" width="36" height="28" rx="10" fill="#FFFFFF"/>'
        '<circle cx="25" cy="31" r="4.5" fill="#2563EB"/>'
        '<circle cx="39" cy="31" r="4.5" fill="#10B981"/>'
        '<path d="M25 40c3 2.5 11 2.5 14 0" stroke="#0B3954" stroke-width="3" stroke-linecap="round"/>'
        '<line x1="32" y1="10" x2="32" y2="18" stroke="#38BDF8" stroke-width="3" stroke-linecap="round"/>'
        '<circle cx="32" cy="9" r="3.5" fill="#F59E0B"/>'
        "</svg>"
    ),
    "favicon.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">'
        '<rect width="64" height="64" rx="16" fill="#0B3954"/>'
        '<rect x="14" y="18" width="36" height="28" rx="10" fill="#FFFFFF"/>'
        '<circle cx="25" cy="31" r="4.5" fill="#2563EB"/>'
        '<circle cx="39" cy="31" r="4.5" fill="#10B981"/>'
        '<circle cx="32" cy="9" r="3.5" fill="#F59E0B"/>'
        "</svg>"
    ),
    "logo-horizontal.svg": (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 260 48" fill="none">'
        '<rect x="2" y="4" width="40" height="40" rx="11" fill="#0B3954"/>'
        '<rect x="10" y="15" width="24" height="19" rx="6" fill="#FFFFFF"/>'
        '<circle cx="17.5" cy="24" r="3" fill="#2563EB"/>'
        '<circle cx="26.5" cy="24" r="3" fill="#10B981"/>'
        '<circle cx="22" cy="9.5" r="2.5" fill="#F59E0B"/>'
        '<text x="52" y="25" font-family="Prompt, Inter, sans-serif" font-size="18" font-weight="700" fill="#0B3954">StupidBot</text>'
        '<text x="144" y="25" font-family="Inter, sans-serif" font-size="14" font-weight="600" fill="#2563EB">Studio V2</text>'
        '<text x="52" y="39" font-family="Inter, sans-serif" font-size="10.5" font-weight="500" fill="#64748B">Smart Rebalancing Bot • Open-Source</text>'
        "</svg>"
    ),
}


class BotRuntime:
    """Manages persistent live paper-bot state, background loop, and real-time broadcasts."""

    LIVE_START_BAR: int = 1440

    def __init__(self, db: Database, env_path: Optional[Path] = None) -> None:
        self.db = db
        self.env_path: Path = Path(env_path) if env_path is not None else ENV_FILE_PATH
        self.notifier = AsyncNotifier()
        self.config: RebalancerConfig = db.load_config()
        self.tick_index: int = 0
        self.is_running: bool = False
        self.speed_multiplier: int = 10
        self.state: PortfolioState = self._load_or_seed_state()
        self._ws_clients: Set[WebSocket] = set()
        self._sse_queues: Set[asyncio.Queue] = set()
        self._bg_tasks: Set[asyncio.Task[Any]] = set()
        self._loop_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    def _bh_reference_equity(self, tick_idx: int) -> float:
        """Compute Buy & Hold reference equity anchored at the exact same LIVE_START_BAR."""
        first_snap = get_tick_snapshot(self.LIVE_START_BAR)
        curr_snap = get_tick_snapshot(tick_idx)
        targets = self.config.normalized_targets()
        first_p = first_snap["prices"]
        curr_p = curr_snap["prices"]
        eq = 0.0
        for a in ALL_ASSETS:
            units = (self.config.initial_capital * targets[a]) / float(first_p[a])  # type: ignore[index]
            eq += units * float(curr_p[a])  # type: ignore[index]
        return round(eq, 2)

    def _load_or_seed_state(self) -> PortfolioState:
        loaded = self.db.load_portfolio_state()
        if loaded is not None:
            state, tick_index, is_running, speed = loaded
            self.tick_index = tick_index
            self.is_running = False  # Always boot safely paused until user clicks Start
            self.speed_multiplier = speed if speed in (1, 10, 60) else 10
            return state
        return self._seed_fresh_portfolio(initial_capital=self.config.initial_capital, warmup_ticks=96)

    def _seed_fresh_portfolio(self, initial_capital: float, warmup_ticks: int = 96) -> PortfolioState:
        """Create a clean portfolio and simulate initial warmup bars so dashboard is rich on first visit."""
        self.config.initial_capital = initial_capital
        self.db.save_config(self.config)
        self.db.clear_runtime_history()

        # Start inside an active sideways/bull transition bar so rebalance activity is visible
        start_bar = self.LIVE_START_BAR  # Start of Sideways Chop regime for rich live rebalancing showcase
        snap0 = get_tick_snapshot(start_bar)
        state = create_initial_portfolio(
            self.config,
            snap0["prices"],  # type: ignore[arg-type]
            snap0["ema200"],  # type: ignore[arg-type]
        )
        self.tick_index = start_bar
        self.is_running = False

        self.db.add_activity(
            "info",
            f"StupidBot Studio v{APP_VERSION} Initialized",
            f"Paper portfolio started with ${initial_capital:,.2f} (100% Safe Paper Mode).",
        )

        # Warmup bars so trade audit & live equity chart have authentic history immediately
        for step in range(1, warmup_ticks + 1):
            idx = start_bar + step
            snap = get_tick_snapshot(idx)
            prices = snap["prices"]  # type: ignore[assignment]
            ema200 = snap["ema200"]  # type: ignore[assignment]
            orders = evaluate_and_rebalance(
                state=state,
                config=self.config,
                timestamp=str(snap["timestamp"]),
                prices=prices,  # type: ignore[arg-type]
                ema200=ema200,  # type: ignore[arg-type]
                regime=str(snap["regime"]),
                allow_rebalance=(step % max(1, self.config.check_interval_hours)) == 0,
            )
            if orders:
                self.db.record_trades(orders, mode="paper")
                for o in orders:
                    self.db.add_activity(
                        "trade",
                        f"{o.side} {o.symbol} (${o.quote_amount:,.2f})",
                        f"{o.reason} @ ${o.price:,.2f} | Portfolio ${o.portfolio_value_after:,.2f}",
                    )
            if step % 2 == 0 or orders or step == warmup_ticks:
                eq = state.equity(prices)  # type: ignore[arg-type]
                self.db.append_equity_point(
                    tick_index=idx,
                    timestamp=str(snap["timestamp"]),
                    equity=eq,
                    bh_equity=self._bh_reference_equity(idx),
                    prices=prices,  # type: ignore[arg-type]
                    defensive_mode=state.defensive_mode,
                )
            self.tick_index = idx

        self.db.save_portfolio_state(state, self.tick_index, self.is_running, self.speed_multiplier)
        return state

    def _build_notifier_config(self) -> NotifierConfig:
        settings = self.db.load_settings()
        env = read_local_env(self.env_path)
        return NotifierConfig(
            telegram_enabled=bool(settings.get("telegram_enabled", False)),
            telegram_bot_token=env.get("TELEGRAM_BOT_TOKEN", ""),
            telegram_chat_id=env.get("TELEGRAM_CHAT_ID", ""),
            discord_enabled=bool(settings.get("discord_enabled", False)),
            discord_webhook_url=env.get("DISCORD_WEBHOOK_URL", ""),
            webhook_enabled=bool(settings.get("webhook_enabled", False)),
            generic_webhook_url=env.get("GENERIC_WEBHOOK_URL", ""),
        )

    def get_exchange_adapter(self):
        settings = self.db.load_settings()
        env = read_local_env(self.env_path)
        mode = settings.get("exchange_mode", "paper")
        dry_run = bool(settings.get("dry_run_lock", True))
        if mode == "bitkub_dry_run":
            return BitkubAdapter(
                api_key=env.get("BITKUB_API_KEY", ""),
                api_secret=env.get("BITKUB_API_SECRET", ""),
                dry_run=dry_run,
            )
        if mode == "binance_dry_run":
            return BinanceAdapter(
                api_key=env.get("BINANCE_API_KEY", ""),
                api_secret=env.get("BINANCE_API_SECRET", ""),
                dry_run=dry_run,
            )
        return PaperExchangeAdapter(self.state.balances)

    async def step_ticks(self, steps: int = 1) -> Dict[str, Any]:
        """Advance live paper simulation by `steps` hourly bars and persist everything."""
        executed_orders_dicts: List[Dict[str, Any]] = []
        async with self._lock:
            settings = self.db.load_settings()
            mode = settings.get("exchange_mode", "paper")
            for _ in range(max(1, steps)):
                self.tick_index = (self.tick_index + 1) % len(get_market_dataframe())
                snap = get_tick_snapshot(self.tick_index)
                prices = snap["prices"]  # type: ignore[assignment]
                ema200 = snap["ema200"]  # type: ignore[assignment]
                orders = evaluate_and_rebalance(
                    state=self.state,
                    config=self.config,
                    timestamp=str(snap["timestamp"]),
                    prices=prices,  # type: ignore[arg-type]
                    ema200=ema200,  # type: ignore[arg-type]
                    regime=str(snap["regime"]),
                    allow_rebalance=(self.tick_index % max(1, self.config.check_interval_hours)) == 0,
                )
                if orders:
                    self.db.record_trades(orders, mode=mode)
                    for o in orders:
                        self.db.add_activity(
                            "trade",
                            f"{o.side} {o.symbol} (${o.quote_amount:,.2f})",
                            f"{o.reason} @ ${o.price:,.2f} | Portfolio ${o.portfolio_value_after:,.2f}",
                        )
                        executed_orders_dicts.append(
                            {
                                "timestamp": o.timestamp,
                                "symbol": o.symbol,
                                "side": o.side,
                                "quantity": o.quantity,
                                "price": o.price,
                                "quote_amount": o.quote_amount,
                                "fee": o.fee,
                                "reason": o.reason,
                                "portfolio_value_after": o.portfolio_value_after,
                                "drift_before": o.drift_before,
                            }
                        )

                eq = self.state.equity(prices)  # type: ignore[arg-type]
                self.db.append_equity_point(
                    tick_index=self.tick_index,
                    timestamp=str(snap["timestamp"]),
                    equity=eq,
                    bh_equity=self._bh_reference_equity(self.tick_index),
                    prices=prices,  # type: ignore[arg-type]
                    defensive_mode=self.state.defensive_mode,
                )

            self.db.save_portfolio_state(
                self.state, self.tick_index, self.is_running, self.speed_multiplier
            )

        status_payload = self.build_status_payload()
        event = {
            "type": "tick",
            "new_trades": executed_orders_dicts,
            "status": status_payload,
        }
        await self.broadcast(event)

        # Dispatch live alerts asynchronously when user enabled any notification channel
        if executed_orders_dicts and settings.get("notify_on_trade", True):
            ncfg = self._build_notifier_config()
            if ncfg.telegram_enabled or ncfg.discord_enabled or ncfg.webhook_enabled:
                first_o = executed_orders_dicts[0]
                msg = self.notifier.build_trade_message(
                    symbol=str(first_o["symbol"]),
                    side=str(first_o["side"]),
                    quote_amount=float(first_o["quote_amount"]),
                    price=float(first_o["price"]),
                    fee=float(first_o["fee"]),
                    reason=str(first_o["reason"]),
                    portfolio_value=float(first_o["portfolio_value_after"]),
                    mode=str(mode).upper(),
                )
                task = asyncio.create_task(
                    self.notifier.send(
                        cfg=ncfg,
                        title=f"StupidBot Studio v{APP_VERSION} — {first_o['side']} {first_o['symbol']}",
                        message=msg,
                        dry_run=False,
                    )
                )
                self._bg_tasks.add(task)
                task.add_done_callback(self._bg_tasks.discard)

        return event

    def build_status_payload(self) -> Dict[str, Any]:
        snap = get_tick_snapshot(self.tick_index)
        prices: Dict[str, float] = snap["prices"]  # type: ignore[assignment]
        ema200: Dict[str, float] = snap["ema200"]  # type: ignore[assignment]
        change_24h: Dict[str, float] = snap["change_24h_pct"]  # type: ignore[assignment]

        equity = round(self.state.equity(prices), 2)
        net_profit = round(equity - self.config.initial_capital, 2)
        total_return_pct = round(
            ((equity / max(1.0, self.config.initial_capital)) - 1.0) * 100.0, 2
        )
        drawdown_pct = round(
            ((equity - self.state.peak_equity) / max(1.0, self.state.peak_equity)) * 100.0,
            2,
        )

        weights = self.state.weights(prices)
        effective_targets, defensive_now = compute_effective_targets(
            self.config, prices, ema200, currently_defensive=self.state.defensive_mode
        )
        base_targets = self.config.normalized_targets()
        max_drift_pct = round(calculate_max_drift_pct(weights, effective_targets), 2)

        positions: List[Dict[str, Any]] = []
        for asset in ALL_ASSETS:
            qty = self.state.balances.get(asset, 0.0)
            p = float(prices.get(asset, 1.0))
            val_usd = round(qty * p, 2)
            curr_w = round(weights.get(asset, 0.0) * 100.0, 2)
            eff_w = round(effective_targets.get(asset, 0.0) * 100.0, 2)
            base_w = round(base_targets.get(asset, 0.0) * 100.0, 2)
            avg_e = float(self.state.avg_entry_prices.get(asset, p))
            pnl_pct = round(((p / avg_e) - 1.0) * 100.0, 2) if asset != "USDT" and avg_e > 0 else 0.0
            positions.append(
                {
                    "asset": asset,
                    "balance": round(qty, 6),
                    "price": round(p, 2),
                    "change_24h_pct": change_24h.get(asset, 0.0),
                    "value_usd": val_usd,
                    "current_weight_pct": curr_w,
                    "target_weight_pct": base_w,
                    "effective_target_pct": eff_w,
                    "drift_pct": round(curr_w - eff_w, 2),
                    "avg_entry_price": round(avg_e, 2),
                    "trailing_peak_price": round(float(self.state.trailing_peaks.get(asset, p)), 2),
                    "unrealized_pnl_pct": pnl_pct,
                }
            )

        settings = self.db.load_settings()
        return {
            "ok": True,
            "is_running": self.is_running,
            "speed_multiplier": self.speed_multiplier,
            "exchange_mode": settings.get("exchange_mode", "paper"),
            "dry_run_lock": bool(settings.get("dry_run_lock", True)),
            "tick_index": self.tick_index,
            "sim_timestamp": snap["timestamp"],
            "regime": snap["regime"],
            "portfolio": {
                "equity_usd": equity,
                "initial_capital_usd": self.config.initial_capital,
                "net_profit_usd": net_profit,
                "total_return_pct": total_return_pct,
                "peak_equity_usd": round(self.state.peak_equity, 2),
                "current_drawdown_pct": drawdown_pct,
                "max_drift_pct": max_drift_pct,
                "rebalance_threshold_pct": self.config.rebalance_threshold_pct,
                "total_rebalances": self.state.total_rebalances,
                "total_fees_paid_usd": round(self.state.total_fees_paid, 2),
                "trailing_stop_hits": self.state.trailing_stop_hits,
                "partial_tp_hits": self.state.partial_tp_hits,
            },
            "ema200_status": {
                "enabled": self.config.ema200_filter_enabled,
                "defensive_mode": defensive_now,
                "btc_price": round(float(prices["BTC"]), 2),
                "btc_ema200": round(float(ema200["BTC"]), 2),
                "distance_pct": round(
                    ((float(prices["BTC"]) / max(1.0, float(ema200["BTC"]))) - 1.0) * 100.0, 2
                ),
            },
            "positions": positions,
            "config": {
                "initial_capital": self.config.initial_capital,
                "target_allocations": self.config.target_allocations,
                "rebalance_threshold_pct": self.config.rebalance_threshold_pct,
                "check_interval_hours": self.config.check_interval_hours,
                "trading_fee_pct": self.config.trading_fee_pct,
                "slippage_pct": self.config.slippage_pct,
                "min_trade_usd": self.config.min_trade_usd,
                "ema200_filter_enabled": self.config.ema200_filter_enabled,
                "defensive_usdt_pct": self.config.defensive_usdt_pct,
                "trailing_stop_enabled": self.config.trailing_stop_enabled,
                "trailing_stop_pct": self.config.trailing_stop_pct,
                "partial_tp_enabled": self.config.partial_tp_enabled,
                "partial_tp_pct": self.config.partial_tp_pct,
            },
            "recent_equity": self.db.get_equity_history(limit=120),
            "activities": self.db.get_activities(limit=25),
        }

    async def broadcast(self, message: Dict[str, Any]) -> None:
        raw = json.dumps(message)
        stale_ws: List[WebSocket] = []
        for ws in list(self._ws_clients):
            try:
                await ws.send_text(raw)
            except Exception:
                stale_ws.append(ws)
        for ws in stale_ws:
            self._ws_clients.discard(ws)

        for q in list(self._sse_queues):
            try:
                q.put_nowait(raw)
            except asyncio.QueueFull:
                pass

    async def start_background_loop(self) -> None:
        if self._loop_task and not self._loop_task.done():
            return
        self._loop_task = asyncio.create_task(self._runner())

    async def stop_background_loop(self) -> None:
        self.is_running = False
        if self._loop_task and not self._loop_task.done():
            self._loop_task.cancel()
            try:
                await self._loop_task
            except asyncio.CancelledError:
                pass
        for task in list(self._bg_tasks):
            if not task.done():
                task.cancel()
        self._bg_tasks.clear()

    async def _runner(self) -> None:
        while True:
            try:
                if self.is_running:
                    # 1x => 1 bar every 2.2s | 10x => 2 bars every 1.1s | 60x => 6 bars every 0.8s
                    if self.speed_multiplier >= 60:
                        steps, delay = 6, 0.8
                    elif self.speed_multiplier >= 10:
                        steps, delay = 2, 1.1
                    else:
                        steps, delay = 1, 2.2
                    await self.step_ticks(steps=steps)
                    await asyncio.sleep(delay)
                else:
                    await asyncio.sleep(0.4)
            except asyncio.CancelledError:
                break
            except Exception:
                await asyncio.sleep(1.0)


def _sanitize_json_value(val: Any) -> Any:
    """Recursively sanitize non-finite floats and Exception objects for safe JSON error responses."""
    if isinstance(val, float):
        return str(val) if (math.isnan(val) or math.isinf(val)) else val
    if isinstance(val, BaseException):
        return str(val)
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    if isinstance(val, dict):
        return {str(k): _sanitize_json_value(v) for k, v in val.items()}
    if isinstance(val, (list, tuple)):
        return [_sanitize_json_value(v) for v in val]
    return val


def create_app(
    db_path: Optional[str | Path] = None,
    env_path: Optional[str | Path] = None,
) -> FastAPI:
    """Application factory so tests can spin up isolated SQLite DB & .env instances cleanly."""
    database = Database(db_path=db_path)
    resolved_env_path = Path(env_path) if env_path is not None else ENV_FILE_PATH
    runtime = BotRuntime(database, env_path=resolved_env_path)

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        await runtime.start_background_loop()
        yield
        await runtime.stop_background_loop()

    application = FastAPI(
        title=f"{APP_TITLE} v{APP_VERSION}",
        description="Open-Source Smart Crypto Rebalancing Bot with EMA 200 Shield, Trailing Stop, Backtest Lab & Swiss-Modern Web UI by Stupid Bot Channel (@nutthawut10).",
        version=APP_VERSION,
        lifespan=lifespan,
    )
    application.state.db = database
    application.state.runtime = runtime

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=422,
            content={"detail": _sanitize_json_value(exc.errors())},
        )

    application.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$",
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    # --- Brand Asset Route (serves brand-designer's SVGs live, with zero-404 inline fallback) ---
    @application.get("/brand/{filename}")
    async def serve_brand_asset(filename: str):
        safe_name = Path(filename).name
        if not safe_name or safe_name != filename or Path(safe_name).suffix.lower() not in ALLOWED_BRAND_EXTS:
            raise HTTPException(status_code=404, detail="Brand asset not found")
        target = (BRAND_DIR / safe_name).resolve()
        try:
            brand_root = BRAND_DIR.resolve()
            if target.parent != brand_root:
                raise HTTPException(status_code=404, detail="Brand asset not found")
        except OSError:
            raise HTTPException(status_code=404, detail="Brand asset not found")
        if target.exists() and target.is_file():
            media = (
                "image/svg+xml"
                if safe_name.endswith(".svg")
                else "image/png"
                if safe_name.endswith(".png")
                else "image/x-icon"
                if safe_name.endswith(".ico")
                else "application/json"
                if safe_name.endswith(".json")
                else "application/octet-stream"
            )
            return FileResponse(str(target), media_type=media)
        if safe_name in FALLBACK_SVGS:
            return Response(content=FALLBACK_SVGS[safe_name], media_type="image/svg+xml")
        raise HTTPException(status_code=404, detail="Brand asset not found")

    @application.get("/favicon.ico")
    async def favicon():
        ico = BRAND_DIR / "stupidbot-logo.ico"
        if ico.exists():
            return FileResponse(str(ico), media_type="image/x-icon")
        fav = BRAND_DIR / "favicon.svg"
        if fav.exists():
            return FileResponse(str(fav), media_type="image/svg+xml")
        return Response(content=FALLBACK_SVGS["favicon.svg"], media_type="image/svg+xml")

    @application.get("/", response_class=HTMLResponse)
    async def index():
        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            return HTMLResponse(f"<h1>StupidBot Studio v{APP_VERSION}</h1><p>UI static/index.html missing.</p>")
        return FileResponse(
            str(index_file),
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    # --- Core Health & Status APIs ---
    @application.get("/api/health")
    async def api_health():
        return {
            "ok": True,
            "app": f"{APP_TITLE} v{APP_VERSION}",
            "version": APP_VERSION,
            "channel": APP_CHANNEL,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @application.get("/api/status")
    async def api_status():
        async with runtime._lock:
            return runtime.build_status_payload()

    @application.get("/api/config")
    async def api_get_config():
        async with runtime._lock:
            return {"ok": True, "config": runtime.build_status_payload()["config"]}

    @application.put("/api/config")
    async def api_update_config(payload: BotConfigPayload):
        async with runtime._lock:
            runtime.config = RebalancerConfig(
                initial_capital=payload.initial_capital,
                target_allocations=payload.target_allocations.as_dict(),
                rebalance_threshold_pct=payload.rebalance_threshold_pct,
                check_interval_hours=payload.check_interval_hours,
                trading_fee_pct=payload.trading_fee_pct,
                slippage_pct=payload.slippage_pct,
                min_trade_usd=payload.min_trade_usd,
                ema200_filter_enabled=payload.ema200_filter_enabled,
                defensive_usdt_pct=payload.defensive_usdt_pct,
                trailing_stop_enabled=payload.trailing_stop_enabled,
                trailing_stop_pct=payload.trailing_stop_pct,
                partial_tp_enabled=payload.partial_tp_enabled,
                partial_tp_pct=payload.partial_tp_pct,
            )
            database.save_config(runtime.config)
            database.add_activity(
                "config",
                "Strategy Configuration Updated",
                (
                    f"Targets BTC {payload.target_allocations.BTC:.0f}% / ETH {payload.target_allocations.ETH:.0f}% / "
                    f"SOL {payload.target_allocations.SOL:.0f}% / USDT {payload.target_allocations.USDT:.0f}% | "
                    f"Threshold {payload.rebalance_threshold_pct:.1f}% | "
                    f"EMA200 {'ON' if payload.ema200_filter_enabled else 'OFF'}"
                ),
            )
        status = runtime.build_status_payload()
        await runtime.broadcast({"type": "config_updated", "status": status})
        return {"ok": True, "status": status}

    # --- Bot Controls ---
    @application.post("/api/bot/start")
    async def api_bot_start(payload: BotStartRequest = BotStartRequest()):
        async with runtime._lock:
            runtime.speed_multiplier = payload.speed_multiplier
            runtime.is_running = True
            database.save_portfolio_state(
                runtime.state, runtime.tick_index, runtime.is_running, runtime.speed_multiplier
            )
            database.add_activity(
                "info",
                f"Paper Bot Started ({payload.speed_multiplier}x Speed)",
                "Monitoring portfolio drift and EMA 200 trend shield continuously.",
            )
        status = runtime.build_status_payload()
        await runtime.broadcast({"type": "bot_started", "status": status})
        return {"ok": True, "status": status}

    @application.post("/api/bot/speed")
    async def api_bot_speed(payload: BotStartRequest):
        async with runtime._lock:
            runtime.speed_multiplier = payload.speed_multiplier
            database.save_portfolio_state(
                runtime.state, runtime.tick_index, runtime.is_running, runtime.speed_multiplier
            )
        status = runtime.build_status_payload()
        await runtime.broadcast({"type": "speed_updated", "status": status})
        return {"ok": True, "status": status}

    @application.post("/api/bot/stop")
    async def api_bot_stop():
        async with runtime._lock:
            runtime.is_running = False
            database.save_portfolio_state(
                runtime.state, runtime.tick_index, runtime.is_running, runtime.speed_multiplier
            )
            database.add_activity(
                "info",
                "Paper Bot Paused",
                "Portfolio positions and history safely persisted in SQLite.",
            )
        status = runtime.build_status_payload()
        await runtime.broadcast({"type": "bot_stopped", "status": status})
        return {"ok": True, "status": status}

    @application.post("/api/bot/reset")
    async def api_bot_reset(payload: BotResetRequest = BotResetRequest()):
        async with runtime._lock:
            cap = payload.initial_capital if payload.initial_capital is not None else runtime.config.initial_capital
            runtime.state = runtime._seed_fresh_portfolio(initial_capital=cap, warmup_ticks=96)
        status = runtime.build_status_payload()
        await runtime.broadcast({"type": "bot_reset", "status": status})
        return {"ok": True, "status": status}

    @application.post("/api/bot/tick")
    async def api_bot_tick(payload: BotTickRequest = BotTickRequest()):
        result = await runtime.step_ticks(steps=payload.steps)
        return {"ok": True, **result}

    # --- Backtest & Analytics ---
    @application.post("/api/backtest")
    async def api_run_backtest(payload: BacktestRequest):
        cfg = RebalancerConfig(
            initial_capital=payload.initial_capital,
            target_allocations=payload.target_allocations.as_dict(),
            rebalance_threshold_pct=payload.rebalance_threshold_pct,
            check_interval_hours=payload.check_interval_hours,
            trading_fee_pct=payload.trading_fee_pct,
            slippage_pct=payload.slippage_pct,
            min_trade_usd=payload.min_trade_usd,
            ema200_filter_enabled=payload.ema200_filter_enabled,
            defensive_usdt_pct=payload.defensive_usdt_pct,
            trailing_stop_enabled=payload.trailing_stop_enabled,
            trailing_stop_pct=payload.trailing_stop_pct,
            partial_tp_enabled=payload.partial_tp_enabled,
            partial_tp_pct=payload.partial_tp_pct,
        )
        custom_df = None
        actual_regime = payload.regime
        data_source = "bundled_180d_multi_regime"

        if payload.regime == "live_binance":
            live_df = await fetch_binance_hourly_dataframe(limit=500, interval=payload.timeframe)
            if live_df is not None:
                custom_df = live_df
                data_source = "binance_live_500h_klines"
            else:
                actual_regime = "all"
                data_source = "bundled_180d_fallback"

        result = await asyncio.to_thread(
            run_backtest,
            cfg,
            actual_regime if actual_regime != "live_binance" else "all",  # type: ignore[arg-type]
            custom_df,
        )
        result["data_source"] = data_source
        result["timeframe"] = payload.timeframe
        return {"ok": True, **result}

    @application.get("/api/analytics")
    async def api_analytics(
        regime: Literal["all", "bull", "sideways", "bear"] = Query("all"),
        timeframe: Literal["1h"] = Query("1h"),
    ):
        async with runtime._lock:
            cfg_snapshot = RebalancerConfig(
                initial_capital=runtime.config.initial_capital,
                target_allocations=dict(runtime.config.target_allocations),
                rebalance_threshold_pct=runtime.config.rebalance_threshold_pct,
                check_interval_hours=runtime.config.check_interval_hours,
                trading_fee_pct=runtime.config.trading_fee_pct,
                slippage_pct=runtime.config.slippage_pct,
                min_trade_usd=runtime.config.min_trade_usd,
                ema200_filter_enabled=runtime.config.ema200_filter_enabled,
                defensive_usdt_pct=runtime.config.defensive_usdt_pct,
                trailing_stop_enabled=runtime.config.trailing_stop_enabled,
                trailing_stop_pct=runtime.config.trailing_stop_pct,
                partial_tp_enabled=runtime.config.partial_tp_enabled,
                partial_tp_pct=runtime.config.partial_tp_pct,
            )
            status = runtime.build_status_payload()

        result = await asyncio.to_thread(run_backtest, cfg_snapshot, regime)  # type: ignore[arg-type]
        # Inject live current portfolio weights alongside target weights for the Overview Pie Chart
        live_pie = [
            {
                "asset": pos["asset"],
                "current_pct": pos["current_weight_pct"],
                "target_pct": pos["effective_target_pct"],
                "base_target_pct": pos["target_weight_pct"],
                "value_usd": pos["value_usd"],
            }
            for pos in status["positions"]
        ]
        result["live_allocation_pie"] = live_pie
        result["timeframe"] = timeframe
        return {"ok": True, **result}

    # --- Trade Audit & CSV Export ---
    @application.get("/api/trades")
    async def api_trades(
        symbol: Optional[str] = Query(None),
        side: Optional[str] = Query(None),
        search: Optional[str] = Query(None, max_length=120),
        limit: int = Query(200, ge=1, le=2000),
    ):
        norm_sym, norm_side = _validate_trade_filters(symbol, side)
        trades = database.get_trades(symbol=norm_sym, side=norm_side, search=search, limit=limit)
        agg = database.get_trades_summary(symbol=norm_sym, side=norm_side, search=search)
        return {
            "ok": True,
            "count": agg["total_count"],
            "returned_count": len(trades),
            "summary": {
                "total_volume_usd": agg["total_volume_usd"],
                "total_fees_usd": agg["total_fees_usd"],
                "buy_count": agg["buy_count"],
                "sell_count": agg["sell_count"],
            },
            "trades": trades,
        }

    @application.get("/api/trades/export.csv")
    async def api_trades_export_csv(
        symbol: Optional[str] = Query(None),
        side: Optional[str] = Query(None),
        search: Optional[str] = Query(None, max_length=120),
    ):
        norm_sym, norm_side = _validate_trade_filters(symbol, side)
        trades = database.get_trades(symbol=norm_sym, side=norm_side, search=search, limit=5000)
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(
            [
                "id",
                "timestamp",
                "symbol",
                "side",
                "quantity",
                "price_usd",
                "quote_amount_usd",
                "fee_usd",
                "drift_before_pct",
                "reason",
                "portfolio_value_after_usd",
                "regime",
                "mode",
            ]
        )
        for t in trades:
            writer.writerow(
                [
                    _csv_safe_cell(t["id"]),
                    _csv_safe_cell(t["timestamp"]),
                    _csv_safe_cell(t["symbol"]),
                    _csv_safe_cell(t["side"]),
                    _csv_safe_cell(t["quantity"]),
                    _csv_safe_cell(t["price"]),
                    _csv_safe_cell(t["quote_amount"]),
                    _csv_safe_cell(t["fee"]),
                    _csv_safe_cell(t["drift_before"]),
                    _csv_safe_cell(t["reason"]),
                    _csv_safe_cell(t["portfolio_value_after"]),
                    _csv_safe_cell(t["regime"]),
                    _csv_safe_cell(t["mode"]),
                ]
            )
        filename = f"stupidbot_trades_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.csv"
        return Response(
            content=buf.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    # --- Live Public Market Prices ---
    @application.get("/api/prices/live")
    async def api_prices_live(force: bool = Query(False)):
        return await fetch_live_prices(force_refresh=force)

    # --- Settings & Alerts (Replaces legacy Notepad config.ini!) ---
    @application.get("/api/settings")
    async def api_get_settings():
        settings = database.load_settings()
        env = read_local_env(resolved_env_path)
        adapter = runtime.get_exchange_adapter()
        return {
            "ok": True,
            "settings": {
                **settings,
                "adapter_info": adapter.info(),
                "secrets_status": {
                    "bitkub_api_key_set": bool(env.get("BITKUB_API_KEY")),
                    "bitkub_api_key_masked": mask_secret(env.get("BITKUB_API_KEY", "")),
                    "bitkub_api_secret_set": bool(env.get("BITKUB_API_SECRET")),
                    "binance_api_key_set": bool(env.get("BINANCE_API_KEY")),
                    "binance_api_key_masked": mask_secret(env.get("BINANCE_API_KEY", "")),
                    "binance_api_secret_set": bool(env.get("BINANCE_API_SECRET")),
                    "telegram_bot_token_set": bool(env.get("TELEGRAM_BOT_TOKEN")),
                    "telegram_bot_token_masked": mask_secret(env.get("TELEGRAM_BOT_TOKEN", "")),
                    "telegram_chat_id": env.get("TELEGRAM_CHAT_ID", ""),
                    "discord_webhook_set": bool(env.get("DISCORD_WEBHOOK_URL")),
                    "discord_webhook_masked": mask_secret(env.get("DISCORD_WEBHOOK_URL", "")),
                    "generic_webhook_set": bool(env.get("GENERIC_WEBHOOK_URL")),
                    "generic_webhook_masked": mask_secret(env.get("GENERIC_WEBHOOK_URL", "")),
                },
            },
        }

    @application.put("/api/settings")
    async def api_update_settings(payload: SettingsUpdateRequest):
        stored = {
            "exchange_mode": payload.exchange_mode,
            "dry_run_lock": payload.dry_run_lock,
            "telegram_enabled": payload.telegram_enabled,
            "discord_enabled": payload.discord_enabled,
            "webhook_enabled": payload.webhook_enabled,
            "notify_on_trade": payload.notify_on_trade,
        }
        database.save_settings(stored)

        env_updates: Dict[str, str] = {}
        mapping = {
            "BITKUB_API_KEY": payload.bitkub_api_key,
            "BITKUB_API_SECRET": payload.bitkub_api_secret,
            "BINANCE_API_KEY": payload.binance_api_key,
            "BINANCE_API_SECRET": payload.binance_api_secret,
            "TELEGRAM_BOT_TOKEN": payload.telegram_bot_token,
            "TELEGRAM_CHAT_ID": payload.telegram_chat_id,
            "DISCORD_WEBHOOK_URL": payload.discord_webhook_url,
            "GENERIC_WEBHOOK_URL": payload.generic_webhook_url,
        }
        for env_key, val in mapping.items():
            if val is None or "****" in val:
                continue
            cleaned = val.strip()
            if env_key == "TELEGRAM_CHAT_ID":
                env_updates[env_key] = cleaned
            elif cleaned != "":
                env_updates[env_key] = cleaned

        if env_updates:
            update_local_env(env_updates, env_path=resolved_env_path)

        database.add_activity(
            "info",
            "Settings & Alerts Saved",
            f"Mode: {payload.exchange_mode} (Dry-Run Lock: {'ON' if payload.dry_run_lock else 'OFF'})",
        )
        await runtime.broadcast({"type": "settings_updated", "status": runtime.build_status_payload()})
        return await api_get_settings()

    @application.post("/api/notify/test")
    async def api_notify_test(payload: NotifyTestRequest = NotifyTestRequest()):
        cfg = runtime._build_notifier_config()
        status = runtime.build_status_payload()
        msg = payload.custom_message or runtime.notifier.build_trade_message(
            symbol="BTC",
            side="BUY",
            quote_amount=320.50,
            price=status["ema200_status"]["btc_price"],
            fee=0.32,
            reason=f"Test Alert from StupidBot Studio v{APP_VERSION} Settings",
            portfolio_value=status["portfolio"]["equity_usd"],
            mode=status["exchange_mode"].upper(),
        )
        return await runtime.notifier.send(
            cfg=cfg,
            title=f"StupidBot Studio v{APP_VERSION} — Test Alert",
            message=msg,
            dry_run=payload.dry_run,
            channels=payload.channels,
        )

    # --- Real-Time WebSocket & SSE Streams ---
    @application.websocket("/ws/live")
    async def ws_live(websocket: WebSocket):
        await websocket.accept()
        runtime._ws_clients.add(websocket)
        try:
            await websocket.send_text(
                json.dumps({"type": "hello", "status": runtime.build_status_payload()})
            )
            while True:
                # Keepalive receive loop (client can send "ping")
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
        except WebSocketDisconnect:
            runtime._ws_clients.discard(websocket)
        except Exception:
            runtime._ws_clients.discard(websocket)

    @application.get("/api/stream")
    async def sse_stream():
        queue: asyncio.Queue = asyncio.Queue(maxsize=20)
        runtime._sse_queues.add(queue)

        async def event_generator():
            try:
                initial = json.dumps({"type": "hello", "status": runtime.build_status_payload()})
                yield f"data: {initial}\n\n"
                while True:
                    try:
                        data = await asyncio.wait_for(queue.get(), timeout=15.0)
                        yield f"data: {data}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keepalive\n\n"
            finally:
                runtime._sse_queues.discard(queue)

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    return application


app = create_app()
