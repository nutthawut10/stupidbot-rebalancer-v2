"""
Async Webhook Notifier for StupidBot Studio V2.

Supports:
  - Telegram Bot API (sendMessage)
  - Discord Webhook (rich embedded card)
  - Generic JSON Webhook (Line Notify relay / n8n / Zapier / custom endpoint)
  - Dry-run preview mode so users can verify formatting safely before entering tokens.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx


@dataclass
class NotifierConfig:
    telegram_enabled: bool = False
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    discord_enabled: bool = False
    discord_webhook_url: str = ""
    webhook_enabled: bool = False
    generic_webhook_url: str = ""


class AsyncNotifier:
    """Async multi-channel notification dispatcher."""

    def __init__(self, timeout_sec: float = 5.0) -> None:
        self.timeout_sec = timeout_sec

    @staticmethod
    def _sanitize_text(text: str, secrets: List[str]) -> str:
        """Scrub secret tokens/webhook URLs before returning response or error text."""
        msg = str(text)
        for secret in secrets:
            if secret and len(secret) >= 4:
                msg = msg.replace(secret, "[REDACTED]")
        return msg[:220]

    @classmethod
    def _sanitize_error(cls, exc: Exception, secrets: List[str]) -> str:
        """Scrub secret tokens/webhook URLs before returning error text."""
        return cls._sanitize_text(str(exc), secrets)

    @staticmethod
    def build_trade_message(
        symbol: str,
        side: str,
        quote_amount: float,
        price: float,
        fee: float,
        reason: str,
        portfolio_value: float,
        mode: str = "PAPER",
    ) -> str:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        return (
            f"StupidBot Studio v2.1.0 [{mode}]\n"
            f"{side.upper()} {symbol} | ${quote_amount:,.2f} @ ${price:,.2f}\n"
            f"Reason: {reason}\n"
            f"Fee: ${fee:,.4f} | Portfolio: ${portfolio_value:,.2f}\n"
            f"Time: {ts}"
        )

    async def send(
        self,
        cfg: NotifierConfig,
        title: str,
        message: str,
        dry_run: bool = False,
        channels: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Dispatch message to all enabled channels or return dry-run preview payloads."""
        results: List[Dict[str, Any]] = []
        wanted = set(channels) if channels else {"telegram", "discord", "webhook"}
        secrets_to_scrub = [
            cfg.telegram_bot_token,
            cfg.discord_webhook_url,
            cfg.generic_webhook_url,
        ]

        async with httpx.AsyncClient(timeout=self.timeout_sec) as client:
            # 1. Telegram
            if "telegram" in wanted and (cfg.telegram_enabled or dry_run):
                tg_payload = {
                    "chat_id": cfg.telegram_chat_id or "<YOUR_CHAT_ID>",
                    "text": f"*{title}*\n\n{message}",
                    "parse_mode": "Markdown",
                }
                if dry_run or not (cfg.telegram_bot_token and cfg.telegram_chat_id):
                    results.append(
                        {
                            "channel": "telegram",
                            "status": "dry_run_preview" if dry_run else "skipped_unconfigured",
                            "payload_preview": tg_payload,
                        }
                    )
                else:
                    url = f"https://api.telegram.org/bot{cfg.telegram_bot_token}/sendMessage"
                    try:
                        resp = await client.post(url, json=tg_payload)
                        results.append(
                            {
                                "channel": "telegram",
                                "status": "sent" if resp.is_success else "error",
                                "http_status": resp.status_code,
                                "detail": self._sanitize_text(resp.text, secrets_to_scrub),
                            }
                        )
                    except Exception as exc:
                        results.append(
                            {
                                "channel": "telegram",
                                "status": "error",
                                "detail": self._sanitize_error(exc, secrets_to_scrub),
                            }
                        )

            # 2. Discord
            if "discord" in wanted and (cfg.discord_enabled or dry_run):
                discord_payload = {
                    "username": "StupidBot Studio V2",
                    "embeds": [
                        {
                            "title": title,
                            "description": message,
                            "color": 0x1E40AF,  # Deep Cobalt
                            "footer": {"text": "Stupid Bot (@nutthawut10) · Smart Rebalancing v2.1.0"},
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    ],
                }
                if dry_run or not cfg.discord_webhook_url:
                    results.append(
                        {
                            "channel": "discord",
                            "status": "dry_run_preview" if dry_run else "skipped_unconfigured",
                            "payload_preview": discord_payload,
                        }
                    )
                else:
                    try:
                        resp = await client.post(cfg.discord_webhook_url, json=discord_payload)
                        results.append(
                            {
                                "channel": "discord",
                                "status": "sent" if resp.is_success else "error",
                                "http_status": resp.status_code,
                                "detail": self._sanitize_text(resp.text, secrets_to_scrub) or "OK",
                            }
                        )
                    except Exception as exc:
                        results.append(
                            {
                                "channel": "discord",
                                "status": "error",
                                "detail": self._sanitize_error(exc, secrets_to_scrub),
                            }
                        )

            # 3. Generic JSON Webhook
            if "webhook" in wanted and (cfg.webhook_enabled or dry_run):
                generic_payload = {
                    "source": "stupidbot-studio-v2",
                    "title": title,
                    "message": message,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                if dry_run or not cfg.generic_webhook_url:
                    results.append(
                        {
                            "channel": "webhook",
                            "status": "dry_run_preview" if dry_run else "skipped_unconfigured",
                            "payload_preview": generic_payload,
                        }
                    )
                else:
                    try:
                        resp = await client.post(cfg.generic_webhook_url, json=generic_payload)
                        results.append(
                            {
                                "channel": "webhook",
                                "status": "sent" if resp.is_success else "error",
                                "http_status": resp.status_code,
                                "detail": self._sanitize_text(resp.text, secrets_to_scrub) or "OK",
                            }
                        )
                    except Exception as exc:
                        results.append(
                            {
                                "channel": "webhook",
                                "status": "error",
                                "detail": self._sanitize_error(exc, secrets_to_scrub),
                            }
                        )

        return {
            "ok": True,
            "dry_run": dry_run,
            "title": title,
            "message": message,
            "results": results,
        }
