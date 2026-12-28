"""
Clean Exchange Adapter Interface for StupidBot Studio V2.

Adapters:
  - PaperExchangeAdapter (default): 100% safe free paper trading simulation.
  - BitkubAdapter: Real Bitkub V3 HMAC-SHA256 authenticated REST signing structure,
    strictly locked to dry_run=True by default so users can never accidentally risk funds.
  - BinanceAdapter: Real Binance V3 HMAC-SHA256 authenticated REST signing structure
    targeting /api/v3/order/test when dry_run=True (strict default).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

ALLOWED_ORDER_SYMBOLS = frozenset({"BTC", "ETH", "SOL"})
ALLOWED_ORDER_SIDES = frozenset({"BUY", "SELL"})


def _validate_order_params(symbol: str, side: str) -> tuple[str, str]:
    sym_up = str(symbol or "").strip().upper()
    side_up = str(side or "").strip().upper()
    if sym_up not in ALLOWED_ORDER_SYMBOLS:
        raise ValueError(f"Unsupported symbol '{symbol}'. Allowed: {sorted(ALLOWED_ORDER_SYMBOLS)}")
    if side_up not in ALLOWED_ORDER_SIDES:
        raise ValueError(f"Unsupported side '{side}'. Allowed: {sorted(ALLOWED_ORDER_SIDES)}")
    return sym_up, side_up


class ExchangeAdapter(ABC):
    """Abstract base interface for spot rebalancing exchange adapters."""

    name: str = "abstract"

    def __init__(self, dry_run: bool = True) -> None:
        self.dry_run = dry_run

    @abstractmethod
    async def fetch_balances(self) -> Dict[str, float]:
        """Return spot asset balances keyed by symbol (BTC, ETH, SOL, USDT)."""

    @abstractmethod
    async def place_market_order(
        self,
        symbol: str,
        side: str,
        quote_amount_usd: float,
        reference_price: float,
    ) -> Dict[str, Any]:
        """Submit or dry-run a spot market rebalance order."""

    def info(self) -> Dict[str, Any]:
        return {"exchange": self.name, "dry_run": self.dry_run}


class PaperExchangeAdapter(ExchangeAdapter):
    """Zero-risk local paper trading simulator (default mode)."""

    name = "paper"

    def __init__(self, balances: Optional[Dict[str, float]] = None) -> None:
        super().__init__(dry_run=True)
        self._balances = dict(
            balances or {"BTC": 0.0, "ETH": 0.0, "SOL": 0.0, "USDT": 10000.0}
        )

    async def fetch_balances(self) -> Dict[str, float]:
        return dict(self._balances)

    async def place_market_order(
        self,
        symbol: str,
        side: str,
        quote_amount_usd: float,
        reference_price: float,
    ) -> Dict[str, Any]:
        sym_up, side_up = _validate_order_params(symbol, side)
        qty = quote_amount_usd / reference_price if reference_price > 0 else 0.0
        return {
            "ok": True,
            "exchange": self.name,
            "dry_run": True,
            "symbol": sym_up,
            "side": side_up,
            "filled_qty": round(qty, 8),
            "avg_price": round(reference_price, 4),
            "quote_amount": round(quote_amount_usd, 2),
            "order_id": f"PAPER-{int(time.time() * 1000)}",
        }


class BitkubAdapter(ExchangeAdapter):
    """
    Bitkub V3 Authenticated REST Adapter (THB spot pairs: THB_BTC, THB_ETH, THB_SOL).
    Enforces dry_run=True safety lock by default.
    """

    name = "bitkub"
    BASE_URL = "https://api.bitkub.com"

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        dry_run: bool = True,
        usd_thb_rate: float = 34.50,
    ) -> None:
        super().__init__(dry_run=dry_run)
        self.api_key = api_key
        self.api_secret = api_secret
        self.usd_thb_rate = usd_thb_rate

    def _sign_v3(self, ts_ms: str, method: str, path: str, body_str: str = "") -> str:
        payload = f"{ts_ms}{method.upper()}{path}{body_str}"
        return hmac.new(
            self.api_secret.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    def _headers(self, method: str, path: str, body_str: str = "") -> Dict[str, str]:
        ts_ms = str(int(time.time() * 1000))
        sig = self._sign_v3(ts_ms, method, path, body_str) if self.api_secret else ""
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-BTK-APIKEY": self.api_key,
            "X-BTK-TIMESTAMP": ts_ms,
            "X-BTK-SIGN": sig,
        }

    async def fetch_balances(self) -> Dict[str, float]:
        if self.dry_run or not (self.api_key and self.api_secret):
            return {"BTC": 0.0, "ETH": 0.0, "SOL": 0.0, "USDT": 0.0}
        path = "/api/v3/market/balances"
        body = "{}"
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{self.BASE_URL}{path}",
                headers=self._headers("POST", path, body),
                content=body,
            )
            resp.raise_for_status()
            raw = resp.json().get("result", {})
            return {
                sym: float(raw.get(sym, {}).get("available", 0.0))
                for sym in ("BTC", "ETH", "SOL", "USDT")
            }

    async def place_market_order(
        self,
        symbol: str,
        side: str,
        quote_amount_usd: float,
        reference_price: float,
    ) -> Dict[str, Any]:
        sym_up, side_up = _validate_order_params(symbol, side)
        path = "/api/v3/market/place-bid" if side_up == "BUY" else "/api/v3/market/place-ask"
        amount_thb = round(quote_amount_usd * self.usd_thb_rate, 2)
        payload = {
            "sym": f"THB_{sym_up}",
            "amt": amount_thb if side_up == "BUY" else round(quote_amount_usd / max(reference_price, 1e-9), 8),
            "rat": 0,
            "typ": "market",
        }
        if self.dry_run or not (self.api_key and self.api_secret):
            return {
                "ok": True,
                "exchange": self.name,
                "dry_run": True,
                "endpoint": f"{self.BASE_URL}{path}",
                "signed_ready": bool(self.api_key and self.api_secret),
                "payload_preview": payload,
            }

        body = json.dumps(payload, separators=(",", ":"))
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{self.BASE_URL}{path}",
                headers=self._headers("POST", path, body),
                content=body,
            )
            return {
                "ok": resp.is_success,
                "exchange": self.name,
                "dry_run": False,
                "http_status": resp.status_code,
                "response": resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text,
            }


class BinanceAdapter(ExchangeAdapter):
    """
    Binance Spot V3 Authenticated REST Adapter (BTCUSDT, ETHUSDT, SOLUSDT).
    Targets /api/v3/order/test whenever dry_run=True (strict safety default).
    """

    name = "binance"
    BASE_URL = "https://api.binance.com"

    def __init__(
        self,
        api_key: str = "",
        api_secret: str = "",
        dry_run: bool = True,
    ) -> None:
        super().__init__(dry_run=dry_run)
        self.api_key = api_key
        self.api_secret = api_secret

    def _sign_query(self, params: Dict[str, Any]) -> str:
        query = urlencode(params)
        sig = hmac.new(
            self.api_secret.encode("utf-8"),
            query.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return f"{query}&signature={sig}"

    async def fetch_balances(self) -> Dict[str, float]:
        if self.dry_run or not (self.api_key and self.api_secret):
            return {"BTC": 0.0, "ETH": 0.0, "SOL": 0.0, "USDT": 0.0}
        signed = self._sign_query({"timestamp": int(time.time() * 1000)})
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(
                f"{self.BASE_URL}/api/v3/account?{signed}",
                headers={"X-MBX-APIKEY": self.api_key},
            )
            resp.raise_for_status()
            balances = {b["asset"]: float(b["free"]) for b in resp.json().get("balances", [])}
            return {sym: balances.get(sym, 0.0) for sym in ("BTC", "ETH", "SOL", "USDT")}

    async def place_market_order(
        self,
        symbol: str,
        side: str,
        quote_amount_usd: float,
        reference_price: float,
    ) -> Dict[str, Any]:
        sym_up, side_up = _validate_order_params(symbol, side)
        endpoint = "/api/v3/order/test" if self.dry_run else "/api/v3/order"
        params: Dict[str, Any] = {
            "symbol": f"{sym_up}USDT",
            "side": side_up,
            "type": "MARKET",
            "quoteOrderQty": round(quote_amount_usd, 2),
            "timestamp": int(time.time() * 1000),
        }
        if self.dry_run or not (self.api_key and self.api_secret):
            return {
                "ok": True,
                "exchange": self.name,
                "dry_run": True,
                "endpoint": f"{self.BASE_URL}{endpoint}",
                "signed_ready": bool(self.api_key and self.api_secret),
                "payload_preview": params,
            }

        signed = self._sign_query(params)
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{self.BASE_URL}{endpoint}?{signed}",
                headers={"X-MBX-APIKEY": self.api_key},
            )
            return {
                "ok": resp.is_success,
                "exchange": self.name,
                "dry_run": False,
                "http_status": resp.status_code,
                "response": resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text,
            }
