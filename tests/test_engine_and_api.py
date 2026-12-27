"""
Comprehensive Pytest Suite for StupidBot Studio — Smart Rebalancing Bot V2.

Covers:
  1. Smart Rebalancing math (threshold trigger, sell-before-buy, fee & slippage accounting)
  2. EMA 200 Trend Filter Defensive Shield activation & bull reclaim restoration
  3. Trailing Stop & Partial Take-Profit execution rules
  4. Strategy Backtester (Buy & Hold vs DCA vs V2 vs V2+EMA200, metrics, 7x24 heatmap, 3 regimes)
  5. SQLite state persistence across application restarts (zero state loss!)
  6. Exchange adapters (Paper, Bitkub dry-run, Binance dry-run safety lock)
  7. Async Notifier dry-run preview
  8. Full FastAPI REST endpoints + CSV export + WebSocket live stream + Brand assets
"""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import Database
from app.main import create_app
from data.market_data import get_market_dataframe, get_regime_slice
from engine.backtester import run_backtest
from engine.notifier import AsyncNotifier, NotifierConfig
from engine.rebalancer import (
    RebalancerConfig,
    calculate_max_drift_pct,
    compute_effective_targets,
    create_initial_portfolio,
    evaluate_and_rebalance,
)
from exchanges.adapters import BinanceAdapter, BitkubAdapter, PaperExchangeAdapter


# =====================================================================
# 1. Core Rebalancing Math & Risk Rules
# =====================================================================


def test_rebalance_triggers_when_drift_exceeds_threshold():
    cfg = RebalancerConfig(
        initial_capital=10000.0,
        target_allocations={"BTC": 40.0, "ETH": 25.0, "SOL": 15.0, "USDT": 20.0},
        rebalance_threshold_pct=3.0,
        trading_fee_pct=0.10,
        slippage_pct=0.05,
        ema200_filter_enabled=False,
        trailing_stop_enabled=False,
        partial_tp_enabled=False,
    )
    init_prices = {"BTC": 50000.0, "ETH": 2500.0, "SOL": 100.0, "USDT": 1.0}
    state = create_initial_portfolio(cfg, init_prices)
    assert pytest.approx(state.equity(init_prices), rel=1e-4) == 10000.0

    # Small move (<3% drift) should NOT trigger rebalance
    mild_prices = {"BTC": 51000.0, "ETH": 2500.0, "SOL": 100.0, "USDT": 1.0}
    orders_mild = evaluate_and_rebalance(state, cfg, "2026-01-01T01:00:00Z", mild_prices)
    assert orders_mild == []
    assert state.total_rebalances == 0

    # Large BTC rally (+35%) pushes BTC weight far over 40% -> triggers SELL BTC & BUY others
    rally_prices = {"BTC": 67500.0, "ETH": 2500.0, "SOL": 100.0, "USDT": 1.0}
    drift_before = calculate_max_drift_pct(state.weights(rally_prices), cfg.normalized_targets())
    assert drift_before > 3.0

    orders = evaluate_and_rebalance(state, cfg, "2026-01-01T02:00:00Z", rally_prices)
    assert len(orders) >= 1
    assert any(o.symbol == "BTC" and o.side == "SELL" for o in orders)
    assert state.total_rebalances == 1
    assert state.total_fees_paid > 0.0

    # Drift after rebalance should collapse back below threshold
    drift_after = calculate_max_drift_pct(state.weights(rally_prices), cfg.normalized_targets())
    assert drift_after < 1.0


def test_ema200_defensive_shield_shifts_to_usdt_and_restores():
    cfg = RebalancerConfig(
        initial_capital=10000.0,
        target_allocations={"BTC": 40.0, "ETH": 25.0, "SOL": 15.0, "USDT": 20.0},
        rebalance_threshold_pct=3.0,
        ema200_filter_enabled=True,
        defensive_usdt_pct=65.0,
        trailing_stop_enabled=False,
        partial_tp_enabled=False,
    )
    bull_prices = {"BTC": 65000.0, "ETH": 3000.0, "SOL": 150.0, "USDT": 1.0}
    ema_bull = {"BTC": 60000.0, "ETH": 2800.0, "SOL": 140.0}

    targets_bull, def_bull = compute_effective_targets(cfg, bull_prices, ema_bull)
    assert def_bull is False
    assert pytest.approx(targets_bull["USDT"], abs=1e-4) == 0.20

    state = create_initial_portfolio(cfg, bull_prices, ema_bull)
    assert state.defensive_mode is False

    # BTC drops below EMA 200 -> Defensive Shield activates!
    bear_prices = {"BTC": 56000.0, "ETH": 2700.0, "SOL": 130.0, "USDT": 1.0}
    ema_bear = {"BTC": 60000.0, "ETH": 2900.0, "SOL": 142.0}
    targets_bear, def_bear = compute_effective_targets(cfg, bear_prices, ema_bear)
    assert def_bear is True
    assert pytest.approx(targets_bear["USDT"], abs=1e-4) == 0.65

    orders = evaluate_and_rebalance(state, cfg, "2026-01-02T00:00:00Z", bear_prices, ema_bear)
    assert state.defensive_mode is True
    assert len(orders) >= 1
    assert all(o.side == "SELL" for o in orders)
    assert state.weights(bear_prices)["USDT"] >= 0.60

    # BTC reclaims EMA 200 -> Re-deploys risk assets
    reclaim_prices = {"BTC": 62000.0, "ETH": 2950.0, "SOL": 148.0, "USDT": 1.0}
    orders_reclaim = evaluate_and_rebalance(
        state, cfg, "2026-01-03T00:00:00Z", reclaim_prices, ema_bear
    )
    assert state.defensive_mode is False
    assert any(o.side == "BUY" for o in orders_reclaim)
    assert state.weights(reclaim_prices)["USDT"] <= 0.25


def test_trailing_stop_and_partial_take_profit_triggers():
    cfg = RebalancerConfig(
        initial_capital=10000.0,
        rebalance_threshold_pct=50.0,  # isolate risk triggers from normal rebalance
        ema200_filter_enabled=False,
        trailing_stop_enabled=True,
        trailing_stop_pct=8.0,
        partial_tp_enabled=True,
        partial_tp_pct=15.0,
    )
    p0 = {"BTC": 50000.0, "ETH": 3000.0, "SOL": 100.0, "USDT": 1.0}
    state = create_initial_portfolio(cfg, p0)

    # SOL surges +20% -> Partial Take-Profit must fire
    p_tp = {"BTC": 50000.0, "ETH": 3000.0, "SOL": 120.0, "USDT": 1.0}
    tp_orders = evaluate_and_rebalance(state, cfg, "2026-01-01T05:00:00Z", p_tp)
    assert any(o.symbol == "SOL" and "Partial Take-Profit" in o.reason for o in tp_orders)
    assert state.partial_tp_hits == 1

    # ETH peaks at 3300 then drops -10% to 2970 -> Trailing Stop must fire
    p_peak = {"BTC": 50000.0, "ETH": 3300.0, "SOL": 120.0, "USDT": 1.0}
    evaluate_and_rebalance(state, cfg, "2026-01-01T06:00:00Z", p_peak)
    p_drop = {"BTC": 50000.0, "ETH": 2970.0, "SOL": 120.0, "USDT": 1.0}
    ts_orders = evaluate_and_rebalance(state, cfg, "2026-01-01T07:00:00Z", p_drop)
    assert any(o.symbol == "ETH" and "Trailing Stop" in o.reason for o in ts_orders)
    assert state.trailing_stop_hits >= 1


# =====================================================================
# 2. Backtest Engine, Benchmark Metrics & 7x24 Heatmap
# =====================================================================


def test_market_dataset_and_backtester_output_complete():
    df = get_market_dataframe()
    assert len(df) == 180 * 24
    assert set(df["regime"].unique()) == {"bull", "sideways", "bear"}
    assert len(get_regime_slice("sideways")) == 60 * 24

    cfg = RebalancerConfig(initial_capital=10000.0, ema200_filter_enabled=True)
    res = run_backtest(cfg, regime="all")

    assert res["total_bars"] == 4320
    assert "primary" in res["summary"]
    assert "buy_and_hold" in res["summary"]
    assert "dca" in res["summary"]
    assert "stupidbot_v2" in res["summary"]
    assert "stupidbot_ema200" in res["summary"]

    # EMA 200 Shield should protect drawdown noticeably vs passive Buy & Hold across bear cycle
    bh_dd = abs(res["summary"]["buy_and_hold"]["max_drawdown_pct"])
    ema_dd = abs(res["summary"]["stupidbot_ema200"]["max_drawdown_pct"])
    assert ema_dd < bh_dd

    # Verify all 5 chart payloads are well-formed
    assert len(res["equity_curve"]["timestamps"]) >= 100
    assert len(res["allocation_pie"]) == 4
    assert len(res["profit_attribution_donut"]) == 4
    assert len(res["heatmap_7x24"]["data"]) == 7 * 24
    assert len(res["regime_benchmarks"]) == 3
    assert len(res["monthly_returns"]) >= 5


# =====================================================================
# 3. SQLite State Persistence Across Restarts
# =====================================================================


def test_sqlite_state_persists_across_app_restart(tmp_path: Path):
    db_file = tmp_path / "persist_test.db"

    # First lifecycle: update config, step ticks, record trades
    app1 = create_app(db_path=db_file)
    with TestClient(app1) as client1:
        r_cfg = client1.put(
            "/api/config",
            json={
                "initial_capital": 12000.0,
                "target_allocations": {"BTC": 45, "ETH": 25, "SOL": 10, "USDT": 20},
                "rebalance_threshold_pct": 2.5,
                "check_interval_hours": 1,
                "trading_fee_pct": 0.1,
                "slippage_pct": 0.05,
                "min_trade_usd": 15.0,
                "ema200_filter_enabled": True,
                "defensive_usdt_pct": 65.0,
                "trailing_stop_enabled": True,
                "trailing_stop_pct": 8.0,
                "partial_tp_enabled": True,
                "partial_tp_pct": 15.0,
            },
        )
        assert r_cfg.status_code == 200

        r_tick = client1.post("/api/bot/tick", json={"steps": 24})
        assert r_tick.status_code == 200
        status_before = r_tick.json()["status"]
        saved_tick = status_before["tick_index"]
        saved_equity = status_before["portfolio"]["equity_usd"]

    # Second lifecycle (fresh FastAPI + BotRuntime pointing to same SQLite DB)
    app2 = create_app(db_path=db_file)
    with TestClient(app2) as client2:
        status_after = client2.get("/api/status").json()
        assert status_after["tick_index"] == saved_tick
        assert status_after["portfolio"]["equity_usd"] == saved_equity
        assert status_after["config"]["target_allocations"]["BTC"] == 45.0
        assert status_after["config"]["rebalance_threshold_pct"] == 2.5


# =====================================================================
# 4. Exchange Adapters & Async Notifier
# =====================================================================


def test_exchange_adapters_enforce_dry_run_default():
    paper = PaperExchangeAdapter()
    bk = BitkubAdapter()
    bn = BinanceAdapter()
    assert paper.dry_run is True
    assert bk.dry_run is True
    assert bn.dry_run is True

    bk_res = asyncio.run(bk.place_market_order("BTC", "BUY", 250.0, 62000.0))
    bn_res = asyncio.run(bn.place_market_order("ETH", "SELL", 180.0, 3100.0))
    assert bk_res["ok"] is True and bk_res["dry_run"] is True
    assert bn_res["ok"] is True and bn_res["dry_run"] is True
    assert "/api/v3/order/test" in bn_res["endpoint"]


def test_notifier_dry_run_preview():
    notifier = AsyncNotifier()
    res = asyncio.run(
        notifier.send(
            cfg=NotifierConfig(),
            title="Test",
            message="Hello StupidBot",
            dry_run=True,
        )
    )
    assert res["ok"] is True
    assert len(res["results"]) == 3
    assert all(r["status"] == "dry_run_preview" for r in res["results"])


# =====================================================================
# 5. Full FastAPI REST + CSV + Brand + WebSocket Integration Tests
# =====================================================================


def test_all_fastapi_endpoints_end_to_end(tmp_path: Path):
    app = create_app(db_path=tmp_path / "api_test.db")
    with TestClient(app) as client:
        # Root HTML & Brand assets (zero 404s!)
        assert client.get("/").status_code == 200
        assert client.get("/brand/logo-horizontal.svg").status_code == 200
        assert client.get("/brand/stupidbot-logo.svg").status_code == 200
        assert client.get("/brand/favicon.svg").status_code == 200
        assert client.get("/favicon.ico").status_code == 200

        # Health & Status
        assert client.get("/api/health").json()["ok"] is True
        st = client.get("/api/status").json()
        assert st["ok"] is True
        assert len(st["positions"]) == 4
        # Verify Live Equity and Buy & Hold Ref are apples-to-apples anchored near $10,000
        assert abs(st["recent_equity"][0]["bh_equity"] - 10000.0) < 1000.0
        assert abs(st["recent_equity"][0]["equity"] - 10000.0) < 1000.0

        # Invalid allocation sum rejected cleanly (422)
        bad_cfg = client.put(
            "/api/config",
            json={"target_allocations": {"BTC": 50, "ETH": 50, "SOL": 50, "USDT": 0}},
        )
        assert bad_cfg.status_code == 422

        # Bot Start / Tick / Stop / Reset
        assert client.post("/api/bot/start", json={"speed_multiplier": 60}).json()["status"]["is_running"] is True
        assert client.post("/api/bot/stop").json()["status"]["is_running"] is False
        assert client.post("/api/bot/tick", json={"steps": 12}).status_code == 200

        # Analytics & Backtest
        an = client.get("/api/analytics?regime=sideways").json()
        assert an["ok"] is True
        assert len(an["live_allocation_pie"]) == 4
        assert len(an["heatmap_7x24"]["data"]) == 168

        bt = client.post(
            "/api/backtest",
            json={
                "regime": "bear",
                "initial_capital": 15000.0,
                "target_allocations": {"BTC": 40, "ETH": 25, "SOL": 15, "USDT": 20},
                "rebalance_threshold_pct": 3.0,
                "ema200_filter_enabled": True,
            },
        ).json()
        assert bt["ok"] is True
        assert bt["initial_capital"] == 15000.0

        # Trades & CSV Export
        tr = client.get("/api/trades").json()
        assert tr["ok"] is True
        csv_resp = client.get("/api/trades/export.csv")
        assert csv_resp.status_code == 200
        assert "text/csv" in csv_resp.headers["content-type"]
        assert "portfolio_value_after_usd" in csv_resp.text

        # Settings & Dry-Run Notify Test
        s_get = client.get("/api/settings").json()
        assert s_get["ok"] is True
        assert s_get["settings"]["exchange_mode"] == "paper"

        n_test = client.post("/api/notify/test", json={"dry_run": True}).json()
        assert n_test["ok"] is True
        assert len(n_test["results"]) == 3

        # WebSocket live handshake
        with client.websocket_connect("/ws/live") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "hello"
            assert "status" in hello
            ws.send_text("ping")
            assert ws.receive_json()["type"] == "pong"


def test_pyinstaller_paths_and_launcher_helpers(monkeypatch, tmp_path: Path):
    import sys

    import launcher
    from app.database import get_bundle_dir, get_runtime_dir

    # Source mode: bundle & runtime both resolve to repo root
    repo_root = Path(__file__).resolve().parent.parent
    assert get_bundle_dir() == repo_root
    assert get_runtime_dir() == repo_root

    # Frozen PyInstaller mode: assets from _MEIPASS, writable data next to .exe
    fake_meipass = tmp_path / "meipass_assets"
    fake_exe_dir = tmp_path / "portable_exe_dir"
    fake_exe = fake_exe_dir / "StupidBotStudioV2.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(fake_meipass), raising=False)
    monkeypatch.setattr(sys, "executable", str(fake_exe))

    assert get_bundle_dir() == fake_meipass
    assert get_runtime_dir() == fake_exe_dir.resolve()

    # Launcher CLI flags & port selection
    args = launcher.parse_args(["--port", "8029", "--no-browser"])
    assert args.port == 8029
    assert args.no_browser is True
    free_port = launcher.pick_available_port("127.0.0.1", preferred_port=8029)
    assert 8029 <= free_port <= 8039


# =====================================================================
# 6. QA Regression Tests (Edge Cases, Math Invariants & Secret Safety)
# =====================================================================


def test_defensive_shield_preserves_high_usdt_allocations_and_exact_sum():
    """High-USDT portfolios (>=90%) must never drop USDT or lose 100% target sum under EMA200 bear shield."""
    bear_prices = {"BTC": 50000.0, "ETH": 2500.0, "SOL": 100.0, "USDT": 1.0}
    bear_ema = {"BTC": 60000.0, "ETH": 2900.0, "SOL": 130.0}

    # 100% USDT portfolio
    cfg_100 = RebalancerConfig(
        target_allocations={"BTC": 0.0, "ETH": 0.0, "SOL": 0.0, "USDT": 100.0},
        ema200_filter_enabled=True,
        defensive_usdt_pct=65.0,
    )
    eff_100, is_def_100 = compute_effective_targets(cfg_100, bear_prices, bear_ema)
    assert is_def_100 is True
    assert pytest.approx(sum(eff_100.values()), abs=1e-9) == 1.0
    assert eff_100["USDT"] == 1.0

    bt_100 = run_backtest(cfg_100, regime="bear")
    assert bt_100["summary"]["primary"]["final_equity"] == cfg_100.initial_capital
    assert bt_100["summary"]["primary"]["total_trades"] == 0

    # 95% USDT / 5% BTC portfolio -> Defensive Shield must keep USDT at 95% (never lower to 90%)
    cfg_95 = RebalancerConfig(
        target_allocations={"BTC": 5.0, "ETH": 0.0, "SOL": 0.0, "USDT": 95.0},
        ema200_filter_enabled=True,
        defensive_usdt_pct=65.0,
    )
    eff_95, is_def_95 = compute_effective_targets(cfg_95, bear_prices, bear_ema)
    assert is_def_95 is True
    assert pytest.approx(sum(eff_95.values()), abs=1e-9) == 1.0
    assert pytest.approx(eff_95["USDT"], abs=1e-9) == 0.95
    assert pytest.approx(eff_95["BTC"], abs=1e-9) == 0.05


def test_config_defaults_and_zero_fee_slippage_accounting():
    """Canonical trailing_stop_pct default is 8.0 and 0% fee/slippage preserves exact accounting."""
    cfg = RebalancerConfig(
        initial_capital=10000.0,
        trading_fee_pct=0.0,
        slippage_pct=0.0,
    )
    assert cfg.trailing_stop_pct == 8.0
    res = run_backtest(cfg, regime="sideways")
    p = res["summary"]["primary"]
    assert p["total_fees_paid"] == 0.0
    assert abs(sum(p["final_weights_pct"].values()) - 100.0) <= 0.25


def test_backtest_rejects_nan_infinity_and_empty_dataframe(tmp_path: Path):
    """NaN/Infinity JSON payloads must return clean 422 (never 500); empty df raises ValueError."""
    import pandas as pd

    with pytest.raises(ValueError):
        run_backtest(RebalancerConfig(), custom_df=pd.DataFrame())

    # Single-bar custom_df must still succeed without division by zero or NaN
    one_bar = get_market_dataframe().iloc[:1].copy()
    single_res = run_backtest(RebalancerConfig(), custom_df=one_bar)
    assert single_res["total_bars"] == 1
    assert single_res["summary"]["primary"]["final_equity"] == 10000.0

    app = create_app(db_path=tmp_path / "nan_test.db", env_path=tmp_path / ".env")
    with TestClient(app) as client:
        for raw_body in [
            '{"initial_capital": NaN}',
            '{"initial_capital": Infinity}',
            '{"initial_capital": -Infinity}',
            '{"rebalance_threshold_pct": NaN}',
            "{malformed json",
        ]:
            resp = client.post(
                "/api/backtest",
                content=raw_body,
                headers={"Content-Type": "application/json"},
            )
            assert resp.status_code == 422, f"Expected 422 for {raw_body}, got {resp.status_code}"


def test_secret_masking_env_isolation_and_error_scrubbing(tmp_path: Path):
    """API keys & webhook tokens must be masked (with '****'), never echoed, and scrubbed from errors."""
    from app.database import mask_secret

    for short_or_long in ["abc", "1234567", "12345678", "1234567890", "super_secret_token_987654321"]:
        masked = mask_secret(short_or_long)
        assert "****" in masked
        assert short_or_long not in masked

    env_file = tmp_path / ".env"
    app = create_app(db_path=tmp_path / "sec_test.db", env_path=env_file)
    secret_bk = "BITKUB_SUPER_SECRET_KEY_XYZ999"
    secret_tg = "123456789:AAH_SUPER_SECRET_TELEGRAM_TOKEN"
    secret_dc = "https://discord.com/api/webhooks/999999/SUPER_SECRET_WEBHOOK_TOKEN"

    with TestClient(app) as client:
        r_put = client.put(
            "/api/settings",
            json={
                "exchange_mode": "bitkub_dry_run",
                "dry_run_lock": True,
                "bitkub_api_key": secret_bk,
                "telegram_enabled": True,
                "telegram_bot_token": secret_tg,
                "telegram_chat_id": "555123",
                "discord_enabled": True,
                "discord_webhook_url": secret_dc,
            },
        )
        assert r_put.status_code == 200
        body_text = r_put.text
        assert secret_bk not in body_text
        assert secret_tg not in body_text
        assert secret_dc not in body_text
        sec = r_put.json()["settings"]["secrets_status"]
        assert sec["bitkub_api_key_set"] is True
        assert sec["telegram_bot_token_set"] is True
        assert sec["discord_webhook_set"] is True
        assert "****" in sec["bitkub_api_key_masked"]
        assert "****" in sec["telegram_bot_token_masked"]

    # Notifier error sanitizer must never echo secret URLs or tokens
    sanitized = AsyncNotifier._sanitize_error(
        RuntimeError(f"Connection failed to https://api.telegram.org/bot{secret_tg}/sendMessage"),
        [secret_tg, secret_dc],
    )
    assert secret_tg not in sanitized
    assert "[REDACTED]" in sanitized


def test_bot_reset_accounting_invariants(tmp_path: Path):
    """After reset, portfolio accounting invariants hold and warmup produces realistic history."""
    app = create_app(db_path=tmp_path / "reset_test.db", env_path=tmp_path / ".env")
    with TestClient(app) as client:
        res = client.post("/api/bot/reset", json={"initial_capital": 25000.0})
        assert res.status_code == 200
        st = res.json()["status"]
        eq = st["portfolio"]["equity_usd"]
        sum_val = sum(p["value_usd"] for p in st["positions"])
        sum_wt = sum(p["current_weight_pct"] for p in st["positions"])
        assert abs(sum_val - eq) <= 0.15
        assert abs(sum_wt - 100.0) <= 0.25
        assert st["portfolio"]["peak_equity_usd"] >= eq - 0.05
        assert st["portfolio"]["current_drawdown_pct"] <= 0.0
        assert len(st["recent_equity"]) >= 40


def test_partial_tp_no_whipsaw_rebuy_and_cooldown_prevents_churn():
    """Partial Take-Profit must not trigger same-bar or next-bar buy-back whipsaw."""
    cfg = RebalancerConfig(
        initial_capital=10000.0,
        target_allocations={"BTC": 40.0, "ETH": 25.0, "SOL": 15.0, "USDT": 20.0},
        rebalance_threshold_pct=3.0,
        ema200_filter_enabled=False,
        trailing_stop_enabled=False,
        partial_tp_enabled=True,
        partial_tp_pct=15.0,
    )
    p0 = {"BTC": 50000.0, "ETH": 3000.0, "SOL": 100.0, "USDT": 1.0}
    state = create_initial_portfolio(cfg, p0)

    # BTC surges +20% -> Partial TP trims BTC; Smart Rebalance must NOT buy BTC back on same bar
    p_surge = {"BTC": 60000.0, "ETH": 3000.0, "SOL": 100.0, "USDT": 1.0}
    orders = evaluate_and_rebalance(state, cfg, "2026-01-01T01:00:00Z", p_surge)
    assert any(o.symbol == "BTC" and o.side == "SELL" and "Partial Take-Profit" in o.reason for o in orders)
    assert not any(o.symbol == "BTC" and o.side == "BUY" for o in orders)
    assert state.buy_cooldown_bars.get("BTC", 0) > 0

    # Next bar at flat prices during cooldown -> must NOT immediately rebuy BTC or churn ETH/SOL
    orders_next = evaluate_and_rebalance(state, cfg, "2026-01-01T02:00:00Z", p_surge)
    assert orders_next == []


def test_ema200_defensive_flip_preserved_with_multi_hour_check_interval():
    """EMA200 regime shift occurring on an off-interval bar must execute on the next rebalance bar."""
    cfg = RebalancerConfig(
        initial_capital=10000.0,
        rebalance_threshold_pct=20.0,  # high drift threshold so only defensive_flipped triggers
        check_interval_hours=4,
        ema200_filter_enabled=True,
        defensive_usdt_pct=65.0,
        trailing_stop_enabled=False,
        partial_tp_enabled=False,
    )
    bull_p = {"BTC": 65000.0, "ETH": 3000.0, "SOL": 150.0, "USDT": 1.0}
    ema = {"BTC": 60000.0, "ETH": 2900.0, "SOL": 140.0}
    state = create_initial_portfolio(cfg, bull_p, ema)
    assert state.defensive_mode is False

    # Drop below EMA200 on bar where allow_rebalance=False -> must defer flip cleanly
    bear_p = {"BTC": 57000.0, "ETH": 2850.0, "SOL": 135.0, "USDT": 1.0}
    o_wait = evaluate_and_rebalance(state, cfg, "2026-01-01T01:00:00Z", bear_p, ema, allow_rebalance=False)
    assert o_wait == []
    assert state.defensive_mode is False

    # On next rebalance-eligible bar -> flip triggers defensive shift to USDT
    o_exec = evaluate_and_rebalance(state, cfg, "2026-01-01T04:00:00Z", bear_p, ema, allow_rebalance=True)
    assert state.defensive_mode is True
    assert len(o_exec) >= 1
    assert all(o.side == "SELL" for o in o_exec)


def test_speed_endpoint_exact_trade_summary_clear_chat_id_and_offline_assets(tmp_path: Path):
    """Verify /api/bot/speed, untruncated trade summary, chat_id clearing, emoji-free alerts, and local assets."""
    import re

    env_file = tmp_path / ".env"
    app = create_app(db_path=tmp_path / "polish_test.db", env_path=env_file)
    with TestClient(app) as client:
        # Local bundled Prompt font & ECharts served with 200 OK
        assert client.get("/static/fonts/Prompt-Regular.ttf").status_code == 200
        assert client.get("/static/fonts/Prompt-Bold.ttf").status_code == 200
        assert client.get("/static/vendor/echarts.min.js").status_code == 200

        # Persist speed while paused
        r_spd = client.post("/api/bot/speed", json={"speed_multiplier": 60})
        assert r_spd.status_code == 200
        assert r_spd.json()["status"]["is_running"] is False
        assert r_spd.json()["status"]["speed_multiplier"] == 60
        assert client.get("/api/status").json()["speed_multiplier"] == 60

        # Generate trades and verify summary is NOT truncated by limit=1
        client.post("/api/bot/tick", json={"steps": 48})
        all_tr = client.get("/api/trades?limit=200").json()
        paged_tr = client.get("/api/trades?limit=1").json()
        assert paged_tr["count"] == all_tr["count"]
        assert paged_tr["summary"]["total_volume_usd"] == all_tr["summary"]["total_volume_usd"]
        assert paged_tr["summary"]["total_fees_usd"] == all_tr["summary"]["total_fees_usd"]
        if all_tr["count"] > 1:
            assert len(paged_tr["trades"]) == 1

        # Set and then clear telegram_chat_id cleanly
        r_set = client.put("/api/settings", json={"exchange_mode": "paper", "telegram_chat_id": "123456789"})
        assert r_set.json()["settings"]["secrets_status"]["telegram_chat_id"] == "123456789"
        r_clr = client.put("/api/settings", json={"exchange_mode": "paper", "telegram_chat_id": ""})
        assert r_clr.json()["settings"]["secrets_status"]["telegram_chat_id"] == ""

        # Notify preview must contain zero emojis
        n_res = client.post("/api/notify/test", json={"dry_run": True}).json()
        emoji_re = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")
        assert not emoji_re.search(n_res["title"])
        assert not emoji_re.search(n_res["message"])
