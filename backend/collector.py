from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

import websockets

from .config import settings
from .storage import MarketDataRepository

logger = logging.getLogger(__name__)


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass
class CollectorRuntimeState:
    state: str = "starting"
    started_at: str = field(default_factory=now_iso)
    last_message_at: str | None = None
    last_confirmed_candle_at: str | None = None
    last_confirmed_candle_start_time: int | None = None
    confirmed_candle_upserts: int = 0
    derivatives_metric_upserts: int = 0
    reconnect_count: int = 0
    last_error: str | None = None

    def to_payload(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["retryPolicy"] = {
            "strategy": "exponential_backoff",
            "initialDelaySeconds": 1,
            "maxDelaySeconds": 30,
            "retryLimit": None,
        }
        return payload


class BybitBackgroundCollector:
    def __init__(self, repository: MarketDataRepository):
        self.repository = repository
        self.runtime_state = CollectorRuntimeState()
        self._stop_event = asyncio.Event()
        self._latest_derivatives_metrics: dict[str, Any] = {
            "funding_rate": None,
            "open_interest": None,
            "next_funding_time": None,
        }

    async def stop(self) -> None:
        self._stop_event.set()

    async def run_forever(self) -> None:
        reconnect_delay_seconds = 1
        self.runtime_state.state = "starting"

        while not self._stop_event.is_set():
            try:
                await self._consume_stream()
                reconnect_delay_seconds = 1
            except asyncio.CancelledError:
                self.runtime_state.state = "stopped"
                raise
            except Exception as exc:  # pragma: no cover - exercised in runtime
                self.runtime_state.state = "reconnecting"
                self.runtime_state.last_error = str(exc)
                self.runtime_state.reconnect_count += 1
                logger.exception("Background Bybit collector error: %s", exc)
                try:
                    await asyncio.wait_for(self._stop_event.wait(), timeout=reconnect_delay_seconds)
                except asyncio.TimeoutError:
                    pass
                reconnect_delay_seconds = min(reconnect_delay_seconds * 2, 30)

        self.runtime_state.state = "stopped"

    async def _consume_stream(self) -> None:
        self.runtime_state.state = "connecting"
        self.runtime_state.last_error = None
        logger.info("Starting background Bybit collector for confirmed 1m candles and derivatives metrics.")

        async with websockets.connect(
            settings.ws_url,
            ping_interval=20,
            ping_timeout=20,
            close_timeout=5,
        ) as upstream:
            await upstream.send(
                json.dumps(
                    {
                        "op": "subscribe",
                        "args": [
                            f"tickers.{settings.ws_symbol}",
                            f"kline.1.{settings.ws_symbol}",
                        ],
                    }
                )
            )

            self.runtime_state.state = "connected"
            logger.info("Background Bybit collector connected.")

            async for raw_message in upstream:
                if self._stop_event.is_set():
                    break

                payload = json.loads(raw_message)
                self.runtime_state.last_message_at = now_iso()
                topic = payload.get("topic", "")
                if topic.startswith("tickers."):
                    self._handle_ticker(payload)
                elif topic.startswith("kline.1."):
                    self._handle_kline(payload)

    def _handle_ticker(self, payload: dict[str, Any]) -> None:
        data = payload.get("data") or {}
        if data.get("fundingRate") is None and data.get("openInterest") is None:
            return

        timestamp_ms = int(payload.get("ts") or datetime.now(UTC).timestamp() * 1000)
        minute_bucket = timestamp_ms - (timestamp_ms % 60_000)

        next_funding_time = None
        if data.get("nextFundingTime"):
            next_funding_time = int(data["nextFundingTime"])

        if data.get("fundingRate") is not None:
            self._latest_derivatives_metrics["funding_rate"] = float(data["fundingRate"])
        if data.get("openInterest") is not None:
            self._latest_derivatives_metrics["open_interest"] = float(data["openInterest"])
        if next_funding_time is not None:
            self._latest_derivatives_metrics["next_funding_time"] = next_funding_time

        if (
            self._latest_derivatives_metrics["funding_rate"] is None
            and self._latest_derivatives_metrics["open_interest"] is None
        ):
            return

        snapshot = {
            "minute_bucket": minute_bucket,
            "funding_rate": self._latest_derivatives_metrics["funding_rate"],
            "open_interest": self._latest_derivatives_metrics["open_interest"],
            "next_funding_time": self._latest_derivatives_metrics["next_funding_time"],
            "source": "Bybit Public WebSocket / tickers.BTCUSDT",
            "observed_at": datetime.fromtimestamp(timestamp_ms / 1000, tz=UTC).isoformat(),
        }

        self.repository.upsert_derivatives_metrics(snapshot)
        self.runtime_state.derivatives_metric_upserts += 1

    def _handle_kline(self, payload: dict[str, Any]) -> None:
        raw_candles = payload.get("data") or []
        for raw_candle in raw_candles:
            if not bool(raw_candle.get("confirm", False)):
                continue

            close_time = int(raw_candle["end"])
            candle = {
                "start_time": int(raw_candle["start"]),
                "close_time": close_time,
                "open": float(raw_candle["open"]),
                "high": float(raw_candle["high"]),
                "low": float(raw_candle["low"]),
                "close": float(raw_candle["close"]),
                "volume": float(raw_candle["volume"]),
                "confirmed": True,
                "source": "Bybit Public WebSocket / kline.1.BTCUSDT",
                "exchange": settings.exchange_name,
                "instrument": settings.ws_symbol,
                "last_updated_at": datetime.fromtimestamp(close_time / 1000, tz=UTC).isoformat(),
            }
            self.repository.upsert_confirmed_candle(candle)
            self.runtime_state.confirmed_candle_upserts += 1
            self.runtime_state.last_confirmed_candle_at = candle["last_updated_at"]
            self.runtime_state.last_confirmed_candle_start_time = candle["start_time"]
            logger.info(
                "Stored confirmed 1m candle start=%s close=%s total_upserts=%s",
                candle["start_time"],
                candle["close"],
                self.runtime_state.confirmed_candle_upserts,
            )
