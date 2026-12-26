"""Pydantic v2 Request & Response Models for StupidBot Studio V2."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _StrictBaseModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)


class TargetAllocations(_StrictBaseModel):
    BTC: float = Field(40.0, ge=0.0, le=100.0)
    ETH: float = Field(25.0, ge=0.0, le=100.0)
    SOL: float = Field(15.0, ge=0.0, le=100.0)
    USDT: float = Field(20.0, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def validate_sum_100(self) -> "TargetAllocations":
        total = round(self.BTC + self.ETH + self.SOL + self.USDT, 2)
        if abs(total - 100.0) > 0.5:
            raise ValueError(f"Target allocations must sum to 100% (got {total}%)")
        return self

    def as_dict(self) -> Dict[str, float]:
        return {"BTC": self.BTC, "ETH": self.ETH, "SOL": self.SOL, "USDT": self.USDT}


class BotConfigPayload(_StrictBaseModel):
    initial_capital: float = Field(10000.0, ge=100.0, le=10000000.0)
    target_allocations: TargetAllocations = Field(default_factory=TargetAllocations)
    rebalance_threshold_pct: float = Field(3.0, ge=0.5, le=25.0)
    check_interval_hours: int = Field(1, ge=1, le=24)
    trading_fee_pct: float = Field(0.10, ge=0.0, le=2.0)
    slippage_pct: float = Field(0.05, ge=0.0, le=2.0)
    min_trade_usd: float = Field(15.0, ge=1.0, le=1000.0)
    ema200_filter_enabled: bool = True
    defensive_usdt_pct: float = Field(65.0, ge=25.0, le=90.0)
    trailing_stop_enabled: bool = True
    trailing_stop_pct: float = Field(8.0, ge=2.0, le=35.0)
    partial_tp_enabled: bool = True
    partial_tp_pct: float = Field(15.0, ge=3.0, le=100.0)


class BotStartRequest(BaseModel):
    speed_multiplier: Literal[1, 10, 60] = 10


class BotTickRequest(BaseModel):
    steps: int = Field(1, ge=1, le=240)


class BotResetRequest(_StrictBaseModel):
    initial_capital: Optional[float] = Field(None, ge=100.0, le=10000000.0)


class BacktestRequest(_StrictBaseModel):
    regime: Literal["all", "bull", "sideways", "bear", "live_binance"] = "all"
    initial_capital: float = Field(10000.0, ge=100.0, le=10000000.0)
    target_allocations: TargetAllocations = Field(default_factory=TargetAllocations)
    rebalance_threshold_pct: float = Field(3.0, ge=0.5, le=25.0)
    check_interval_hours: int = Field(1, ge=1, le=24)
    trading_fee_pct: float = Field(0.10, ge=0.0, le=2.0)
    slippage_pct: float = Field(0.05, ge=0.0, le=2.0)
    ema200_filter_enabled: bool = True
    defensive_usdt_pct: float = Field(65.0, ge=25.0, le=90.0)
    trailing_stop_enabled: bool = True
    trailing_stop_pct: float = Field(8.0, ge=2.0, le=35.0)
    partial_tp_enabled: bool = True
    partial_tp_pct: float = Field(15.0, ge=3.0, le=100.0)


class SettingsUpdateRequest(BaseModel):
    exchange_mode: Literal["paper", "bitkub_dry_run", "binance_dry_run"] = "paper"
    dry_run_lock: bool = True
    bitkub_api_key: Optional[str] = None
    bitkub_api_secret: Optional[str] = None
    binance_api_key: Optional[str] = None
    binance_api_secret: Optional[str] = None
    telegram_enabled: bool = False
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    discord_enabled: bool = False
    discord_webhook_url: Optional[str] = None
    webhook_enabled: bool = False
    generic_webhook_url: Optional[str] = None
    notify_on_trade: bool = True


class NotifyTestRequest(BaseModel):
    dry_run: bool = True
    channels: Optional[List[Literal["telegram", "discord", "webhook"]]] = None
    custom_message: Optional[str] = None
