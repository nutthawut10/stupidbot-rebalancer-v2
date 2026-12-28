"""Pydantic v2 Request & Response Models for StupidBot Studio v2.1.0."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ALLOWED_SYMBOLS = ("BTC", "ETH", "SOL", "USDT")
ALLOWED_RISK_SYMBOLS = ("BTC", "ETH", "SOL")
ALLOWED_REGIMES = ("all", "bull", "sideways", "bear", "live_binance")
ALLOWED_TIMEFRAMES = ("1h",)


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


class BotStartRequest(_StrictBaseModel):
    speed_multiplier: Literal[1, 10, 60] = 10


class BotTickRequest(_StrictBaseModel):
    steps: int = Field(1, ge=1, le=240)


class BotResetRequest(_StrictBaseModel):
    initial_capital: Optional[float] = Field(None, ge=100.0, le=10000000.0)


class BacktestRequest(_StrictBaseModel):
    regime: Literal["all", "bull", "sideways", "bear", "live_binance"] = "all"
    timeframe: Literal["1h"] = "1h"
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


class SettingsUpdateRequest(_StrictBaseModel):
    exchange_mode: Literal["paper", "bitkub_dry_run", "binance_dry_run"] = "paper"
    dry_run_lock: bool = True
    bitkub_api_key: Optional[str] = Field(None, max_length=512)
    bitkub_api_secret: Optional[str] = Field(None, max_length=512)
    binance_api_key: Optional[str] = Field(None, max_length=512)
    binance_api_secret: Optional[str] = Field(None, max_length=512)
    telegram_enabled: bool = False
    telegram_bot_token: Optional[str] = Field(None, max_length=512)
    telegram_chat_id: Optional[str] = Field(None, max_length=128)
    discord_enabled: bool = False
    discord_webhook_url: Optional[str] = Field(None, max_length=1024)
    webhook_enabled: bool = False
    generic_webhook_url: Optional[str] = Field(None, max_length=1024)
    notify_on_trade: bool = True

    @field_validator("discord_webhook_url", "generic_webhook_url")
    @classmethod
    def validate_webhook_url(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned or "****" in cleaned:
            return cleaned
        if not (cleaned.startswith("https://") or cleaned.startswith("http://")):
            raise ValueError("Webhook URL must start with https:// or http://")
        return cleaned


class NotifyTestRequest(_StrictBaseModel):
    dry_run: bool = True
    channels: Optional[List[Literal["telegram", "discord", "webhook"]]] = None
    custom_message: Optional[str] = Field(None, max_length=2000)
