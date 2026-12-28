"""
SQLite State Persistence Layer for StupidBot Studio V2.

Ensures restarting the app NEVER loses:
  - User rebalancing configuration
  - Live paper portfolio balances, peak equity, avg entry prices, tick pointer
  - Complete trade audit log (for search/filter & CSV export)
  - Live equity history & activity logs
  - Non-secret app settings (while API keys/secrets are saved cleanly to local .env)
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from engine.rebalancer import ExecutedOrder, PortfolioState, RebalancerConfig


def get_bundle_dir() -> Path:
    """Return read-only bundled assets dir (sys._MEIPASS when frozen, repo root in source)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


def get_runtime_dir() -> Path:
    """Return writable runtime dir (exe folder when frozen, repo root in source)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BUNDLE_DIR = get_bundle_dir()
RUNTIME_DIR = get_runtime_dir()
BASE_DIR = RUNTIME_DIR
DEFAULT_DB_PATH = RUNTIME_DIR / "data" / "stupidbot.db"
ENV_FILE_PATH = RUNTIME_DIR / ".env"

SECRET_ENV_KEYS = (
    "BITKUB_API_KEY",
    "BITKUB_API_SECRET",
    "BINANCE_API_KEY",
    "BINANCE_API_SECRET",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "DISCORD_WEBHOOK_URL",
    "GENERIC_WEBHOOK_URL",
)


def mask_secret(value: str) -> str:
    """Return safely masked secret string for UI display (always contains '****')."""
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * max(4, len(value))
    if len(value) <= 12:
        return f"{value[:2]}****{value[-2:]}"
    return f"{value[:3]}{'*' * min(10, max(4, len(value) - 6))}{value[-3:]}"


def read_local_env(env_path: Path = ENV_FILE_PATH) -> Dict[str, str]:
    """Read key=value pairs from local .env file safely."""
    values: Dict[str, str] = {}
    if not env_path.exists():
        return values
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def update_local_env(updates: Dict[str, str], env_path: Path = ENV_FILE_PATH) -> None:
    """Persist secret keys into local .env (replaces legacy Notepad config.ini!)."""
    existing = read_local_env(env_path)
    for k, v in updates.items():
        if v is None:
            continue
        if v == "":
            existing.pop(k, None)
        else:
            existing[k] = v
    lines = [
        "# StupidBot Studio v2.1.0 — Local Environment Secrets (Auto-managed by Web Settings UI)",
        "# NEVER commit this file to GitHub! (.env is listed in .gitignore)",
        "",
    ]
    for k, v in existing.items():
        safe_val = str(v).replace("\n", "").replace("\r", "").replace("\x00", "").replace('"', "")
        lines.append(f'{k}="{safe_val}"')
    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class Database:
    """Thread-safe SQLite repository for StupidBot Studio V2."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        resolved = db_path or os.environ.get("STUPIDBOT_DB_PATH") or DEFAULT_DB_PATH
        self.db_path = Path(resolved)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        return conn

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        """Thread-safe SQLite session that always commits/rolls back and closes the handle."""
        with self._lock:
            conn = self._connect()
            try:
                with conn:
                    yield conn
            finally:
                conn.close()

    def _init_schema(self) -> None:
        with self._session() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS bot_config (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS portfolio_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    balances_json TEXT NOT NULL,
                    avg_entry_json TEXT NOT NULL,
                    trailing_peaks_json TEXT NOT NULL,
                    peak_equity REAL NOT NULL,
                    defensive_mode INTEGER NOT NULL DEFAULT 0,
                    total_rebalances INTEGER NOT NULL DEFAULT 0,
                    total_fees_paid REAL NOT NULL DEFAULT 0.0,
                    trailing_stop_hits INTEGER NOT NULL DEFAULT 0,
                    partial_tp_hits INTEGER NOT NULL DEFAULT 0,
                    tick_index INTEGER NOT NULL DEFAULT 0,
                    is_running INTEGER NOT NULL DEFAULT 0,
                    speed_multiplier INTEGER NOT NULL DEFAULT 10,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    symbol TEXT NOT NULL,
                    side TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL NOT NULL,
                    quote_amount REAL NOT NULL,
                    fee REAL NOT NULL,
                    reason TEXT NOT NULL,
                    portfolio_value_after REAL NOT NULL,
                    drift_before REAL NOT NULL DEFAULT 0.0,
                    regime TEXT NOT NULL DEFAULT 'live',
                    mode TEXT NOT NULL DEFAULT 'paper'
                );

                CREATE TABLE IF NOT EXISTS equity_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    tick_index INTEGER NOT NULL,
                    timestamp TEXT NOT NULL,
                    equity REAL NOT NULL,
                    bh_equity REAL NOT NULL,
                    btc_price REAL NOT NULL,
                    eth_price REAL NOT NULL,
                    sol_price REAL NOT NULL,
                    defensive_mode INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS activity_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    level TEXT NOT NULL,
                    title TEXT NOT NULL,
                    detail TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS app_settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).isoformat()

    # --- Bot Config ---
    def load_config(self) -> RebalancerConfig:
        with self._session() as conn:
            row = conn.execute("SELECT payload_json FROM bot_config WHERE id = 1").fetchone()
            if not row:
                cfg = RebalancerConfig()
                self.save_config(cfg)
                return cfg
            data = json.loads(row["payload_json"])
            return RebalancerConfig(
                initial_capital=float(data.get("initial_capital", 10000.0)),
                target_allocations=dict(
                    data.get(
                        "target_allocations",
                        {"BTC": 40.0, "ETH": 25.0, "SOL": 15.0, "USDT": 20.0},
                    )
                ),
                rebalance_threshold_pct=float(data.get("rebalance_threshold_pct", 3.0)),
                check_interval_hours=int(data.get("check_interval_hours", 1)),
                trading_fee_pct=float(data.get("trading_fee_pct", 0.10)),
                slippage_pct=float(data.get("slippage_pct", 0.05)),
                min_trade_usd=float(data.get("min_trade_usd", 15.0)),
                ema200_filter_enabled=bool(data.get("ema200_filter_enabled", True)),
                defensive_usdt_pct=float(data.get("defensive_usdt_pct", 65.0)),
                trailing_stop_enabled=bool(data.get("trailing_stop_enabled", True)),
                trailing_stop_pct=float(data.get("trailing_stop_pct", 8.0)),
                partial_tp_enabled=bool(data.get("partial_tp_enabled", True)),
                partial_tp_pct=float(data.get("partial_tp_pct", 15.0)),
            )

    def save_config(self, cfg: RebalancerConfig) -> None:
        payload = {
            "initial_capital": cfg.initial_capital,
            "target_allocations": cfg.target_allocations,
            "rebalance_threshold_pct": cfg.rebalance_threshold_pct,
            "check_interval_hours": cfg.check_interval_hours,
            "trading_fee_pct": cfg.trading_fee_pct,
            "slippage_pct": cfg.slippage_pct,
            "min_trade_usd": cfg.min_trade_usd,
            "ema200_filter_enabled": cfg.ema200_filter_enabled,
            "defensive_usdt_pct": cfg.defensive_usdt_pct,
            "trailing_stop_enabled": cfg.trailing_stop_enabled,
            "trailing_stop_pct": cfg.trailing_stop_pct,
            "partial_tp_enabled": cfg.partial_tp_enabled,
            "partial_tp_pct": cfg.partial_tp_pct,
        }
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO bot_config (id, payload_json, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET payload_json = excluded.payload_json,
                                              updated_at = excluded.updated_at
                """,
                (json.dumps(payload), self._now_iso()),
            )

    # --- Portfolio State ---
    def load_portfolio_state(self) -> Optional[Tuple[PortfolioState, int, bool, int]]:
        with self._session() as conn:
            row = conn.execute("SELECT * FROM portfolio_state WHERE id = 1").fetchone()
            if not row:
                return None
            state = PortfolioState(
                balances=json.loads(row["balances_json"]),
                avg_entry_prices=json.loads(row["avg_entry_json"]),
                trailing_peaks=json.loads(row["trailing_peaks_json"]),
                peak_equity=float(row["peak_equity"]),
                defensive_mode=bool(row["defensive_mode"]),
                total_rebalances=int(row["total_rebalances"]),
                total_fees_paid=float(row["total_fees_paid"]),
                trailing_stop_hits=int(row["trailing_stop_hits"]),
                partial_tp_hits=int(row["partial_tp_hits"]),
            )
            return state, int(row["tick_index"]), bool(row["is_running"]), int(row["speed_multiplier"])

    def save_portfolio_state(
        self,
        state: PortfolioState,
        tick_index: int,
        is_running: bool,
        speed_multiplier: int,
    ) -> None:
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO portfolio_state (
                    id, balances_json, avg_entry_json, trailing_peaks_json,
                    peak_equity, defensive_mode, total_rebalances, total_fees_paid,
                    trailing_stop_hits, partial_tp_hits, tick_index, is_running,
                    speed_multiplier, updated_at
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    balances_json = excluded.balances_json,
                    avg_entry_json = excluded.avg_entry_json,
                    trailing_peaks_json = excluded.trailing_peaks_json,
                    peak_equity = excluded.peak_equity,
                    defensive_mode = excluded.defensive_mode,
                    total_rebalances = excluded.total_rebalances,
                    total_fees_paid = excluded.total_fees_paid,
                    trailing_stop_hits = excluded.trailing_stop_hits,
                    partial_tp_hits = excluded.partial_tp_hits,
                    tick_index = excluded.tick_index,
                    is_running = excluded.is_running,
                    speed_multiplier = excluded.speed_multiplier,
                    updated_at = excluded.updated_at
                """,
                (
                    json.dumps(state.balances),
                    json.dumps(state.avg_entry_prices),
                    json.dumps(state.trailing_peaks),
                    state.peak_equity,
                    int(state.defensive_mode),
                    state.total_rebalances,
                    state.total_fees_paid,
                    state.trailing_stop_hits,
                    state.partial_tp_hits,
                    int(tick_index),
                    int(is_running),
                    int(speed_multiplier),
                    self._now_iso(),
                ),
            )

    # --- Trades ---
    def record_trades(self, orders: List[ExecutedOrder], mode: str = "paper") -> None:
        if not orders:
            return
        with self._session() as conn:
            conn.executemany(
                """
                INSERT INTO trades (
                    timestamp, symbol, side, quantity, price, quote_amount,
                    fee, reason, portfolio_value_after, drift_before, regime, mode
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        o.timestamp,
                        o.symbol,
                        o.side,
                        o.quantity,
                        o.price,
                        o.quote_amount,
                        o.fee,
                        o.reason,
                        o.portfolio_value_after,
                        o.drift_before,
                        o.regime,
                        mode,
                    )
                    for o in orders
                ],
            )

    def get_trades(
        self,
        symbol: Optional[str] = None,
        side: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        query = "SELECT * FROM trades WHERE 1=1"
        params: List[Any] = []
        if symbol and symbol.upper() != "ALL":
            query += " AND UPPER(symbol) = ?"
            params.append(symbol.upper())
        if side and side.upper() != "ALL":
            query += " AND UPPER(side) = ?"
            params.append(side.upper())
        if search:
            escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            query += (
                " AND (symbol LIKE ? ESCAPE '\\' OR reason LIKE ? ESCAPE '\\'"
                " OR side LIKE ? ESCAPE '\\' OR timestamp LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like])
        query += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(limit, 5000)))

        with self._session() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def get_trades_summary(
        self,
        symbol: Optional[str] = None,
        side: Optional[str] = None,
        search: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Exact aggregate stats over ALL matching trades (never truncated by page limit)."""
        query = (
            "SELECT COUNT(*) AS total_count, "
            "COALESCE(SUM(quote_amount), 0.0) AS total_volume_usd, "
            "COALESCE(SUM(fee), 0.0) AS total_fees_usd, "
            "COALESCE(SUM(CASE WHEN UPPER(side) = 'BUY' THEN 1 ELSE 0 END), 0) AS buy_count, "
            "COALESCE(SUM(CASE WHEN UPPER(side) = 'SELL' THEN 1 ELSE 0 END), 0) AS sell_count "
            "FROM trades WHERE 1=1"
        )
        params: List[Any] = []
        if symbol and symbol.upper() != "ALL":
            query += " AND UPPER(symbol) = ?"
            params.append(symbol.upper())
        if side and side.upper() != "ALL":
            query += " AND UPPER(side) = ?"
            params.append(side.upper())
        if search:
            escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{escaped}%"
            query += (
                " AND (symbol LIKE ? ESCAPE '\\' OR reason LIKE ? ESCAPE '\\'"
                " OR side LIKE ? ESCAPE '\\' OR timestamp LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like])

        with self._session() as conn:
            row = conn.execute(query, params).fetchone()
            return {
                "total_count": int(row["total_count"]),
                "total_volume_usd": round(float(row["total_volume_usd"]), 2),
                "total_fees_usd": round(float(row["total_fees_usd"]), 4),
                "buy_count": int(row["buy_count"]),
                "sell_count": int(row["sell_count"]),
            }

    def clear_runtime_history(self) -> None:
        with self._session() as conn:
            conn.execute("DELETE FROM trades")
            conn.execute("DELETE FROM equity_history")
            conn.execute("DELETE FROM activity_logs")

    # --- Equity History ---
    def append_equity_point(
        self,
        tick_index: int,
        timestamp: str,
        equity: float,
        bh_equity: float,
        prices: Dict[str, float],
        defensive_mode: bool,
    ) -> None:
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO equity_history (
                    tick_index, timestamp, equity, bh_equity,
                    btc_price, eth_price, sol_price, defensive_mode
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tick_index,
                    timestamp,
                    round(equity, 2),
                    round(bh_equity, 2),
                    round(float(prices.get("BTC", 0.0)), 2),
                    round(float(prices.get("ETH", 0.0)), 2),
                    round(float(prices.get("SOL", 0.0)), 2),
                    int(defensive_mode),
                ),
            )
            # Keep last 2000 live equity points bounded
            conn.execute(
                """
                DELETE FROM equity_history
                WHERE id NOT IN (SELECT id FROM equity_history ORDER BY id DESC LIMIT 2000)
                """
            )

    def get_equity_history(self, limit: int = 240) -> List[Dict[str, Any]]:
        with self._session() as conn:
            rows = conn.execute(
                "SELECT * FROM equity_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in reversed(rows)]

    # --- Activity Logs ---
    def add_activity(self, level: str, title: str, detail: str) -> Dict[str, Any]:
        ts = self._now_iso()
        with self._session() as conn:
            cur = conn.execute(
                "INSERT INTO activity_logs (timestamp, level, title, detail) VALUES (?, ?, ?, ?)",
                (ts, level, title, detail),
            )
            conn.execute(
                """
                DELETE FROM activity_logs
                WHERE id NOT IN (SELECT id FROM activity_logs ORDER BY id DESC LIMIT 200)
                """
            )
            return {
                "id": cur.lastrowid,
                "timestamp": ts,
                "level": level,
                "title": title,
                "detail": detail,
            }

    def get_activities(self, limit: int = 30) -> List[Dict[str, Any]]:
        with self._session() as conn:
            rows = conn.execute(
                "SELECT * FROM activity_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    # --- Settings ---
    def load_settings(self) -> Dict[str, Any]:
        defaults = {
            "exchange_mode": "paper",
            "dry_run_lock": True,
            "telegram_enabled": False,
            "discord_enabled": False,
            "webhook_enabled": False,
            "notify_on_trade": True,
        }
        with self._session() as conn:
            row = conn.execute("SELECT payload_json FROM app_settings WHERE id = 1").fetchone()
            if row:
                stored = json.loads(row["payload_json"])
                defaults.update(stored)
        return defaults

    def save_settings(self, settings: Dict[str, Any]) -> None:
        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO app_settings (id, payload_json, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET payload_json = excluded.payload_json,
                                              updated_at = excluded.updated_at
                """,
                (json.dumps(settings), self._now_iso()),
            )
