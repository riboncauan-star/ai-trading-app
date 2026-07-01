import asyncio
import json
import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import ccxt.async_support as ccxt
import websockets
from fastapi import WebSocket
from starlette.websockets import WebSocketDisconnect

from .config import settings

logger = logging.getLogger(__name__)


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def interval_to_milliseconds(interval: str) -> int:
    mapping = {
        "1": 60_000,
        "5": 5 * 60_000,
        "15": 15 * 60_000,
        "60": 60 * 60_000,
    }
    return mapping[interval]


@dataclass
class ConnectionStatus:
    state: str
    message: str
    source: str = "Bybit Public WebSocket"
    last_updated_at: str = field(default_factory=now_iso)


class ClientDisconnected(Exception):
    """Raised when the frontend websocket disconnects."""


class BybitMarketStream:
    def __init__(self, interval: str):
        if interval not in settings.allowed_intervals:
            raise ValueError(f"Unsupported interval: {interval}")

        self.interval = interval
        self.exchange = ccxt.bybit(
            {
                "enableRateLimit": True,
                "options": {
                    "defaultType": "swap",
                },
            }
        )
        self._markets_loaded = False
        self._bootstrap_unavailable = False
        self._bootstrap_source_label = "Bybit REST via CCXT"

    async def close(self) -> None:
        await self.exchange.close()

    async def run(self, websocket: WebSocket) -> None:
        try:
            await self._send_status(
                websocket,
                ConnectionStatus(
                    state="bootstrapping",
                    message="Bybit REST で初期ローソク足を取得しています。",
                ),
            )
            await self._send_snapshot(websocket)

            reconnect_delay_seconds = 1
            while True:
                try:
                    await self._stream_live_updates(websocket)
                    reconnect_delay_seconds = 1
                except Exception as exc:  # pragma: no cover - exercised in runtime
                    logger.exception("Bybit stream error: %s", exc)
                    await self._send_status(
                        websocket,
                        ConnectionStatus(
                            state="reconnecting",
                            message="取引所接続が切断されたため、再接続して不足データを補完しています。",
                            last_updated_at=now_iso(),
                        ),
                    )
                    await asyncio.sleep(reconnect_delay_seconds)
                    reconnect_delay_seconds = min(reconnect_delay_seconds * 2, 30)
                    await self._send_snapshot(websocket)
        except ClientDisconnected:
            logger.info("Frontend websocket disconnected.")

    async def _stream_live_updates(self, websocket: WebSocket) -> None:
        await self._send_status(
            websocket,
            ConnectionStatus(
                state="connecting",
                message="Bybit Public WebSocket に接続しています。",
            ),
        )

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
                            f"kline.{self.interval}.{settings.ws_symbol}",
                        ],
                    }
                )
            )
            await self._send_status(
                websocket,
                ConnectionStatus(
                    state="connected",
                    message="Bybit Public WebSocket からリアルタイム価格を受信中です。",
                ),
            )

            async for raw_message in upstream:
                payload = json.loads(raw_message)
                topic = payload.get("topic", "")
                if topic.startswith("tickers."):
                    ticker = self._parse_ticker_message(payload)
                    if ticker:
                        await self._safe_send_json(
                            websocket,
                            {
                                "type": "ticker",
                                "payload": ticker,
                            },
                        )
                elif topic.startswith("kline."):
                    candles = self._parse_kline_message(payload)
                    for candle in candles:
                        await self._safe_send_json(
                            websocket,
                            {
                                "type": "candle",
                                "payload": candle,
                            },
                        )

    async def _send_snapshot(self, websocket: WebSocket) -> None:
        candles = await self._fetch_initial_candles()
        latest_close = candles[-1]["close"] if candles else None
        await self._safe_send_json(
            websocket,
            {
                "type": "snapshot",
                "payload": {
                    "market": {
                        "exchange": settings.exchange_name,
                        "marketType": settings.market_type,
                        "symbol": settings.display_symbol,
                        "instrument": settings.ws_symbol,
                        "interval": settings.allowed_intervals[self.interval],
                        "intervalValue": self.interval,
                    },
                    "dataSource": {
                        "bootstrap": self._bootstrap_source_label,
                        "live": "Bybit Public WebSocket",
                    },
                    "lastUpdatedAt": now_iso(),
                    "price": latest_close,
                    "candles": candles,
                },
            },
        )

    async def _fetch_initial_candles(self) -> list[dict[str, Any]]:
        if self._bootstrap_unavailable:
            return []

        if not self._markets_loaded:
            try:
                await self.exchange.load_markets()
                self._markets_loaded = True
            except Exception as exc:  # pragma: no cover - environment dependent
                logger.warning("Unable to load Bybit markets for bootstrap candles: %s", exc)
                self._bootstrap_unavailable = True
                self._bootstrap_source_label = (
                    "Bybit REST via CCXT unavailable in this runtime region; live candles are streamed from WebSocket only"
                )
                return []

        try:
            ohlcv = await self.exchange.fetch_ohlcv(
                settings.ccxt_symbol,
                timeframe=settings.allowed_intervals[self.interval],
                limit=settings.history_limit,
                params={"category": "linear"},
            )
        except Exception as exc:  # pragma: no cover - environment dependent
            logger.warning("Unable to fetch Bybit bootstrap candles: %s", exc)
            self._bootstrap_unavailable = True
            self._bootstrap_source_label = (
                "Bybit REST via CCXT unavailable in this runtime region; live candles are streamed from WebSocket only"
            )
            return []

        candles = [
            {
                "time": candle[0],
                "open": float(candle[1]),
                "high": float(candle[2]),
                "low": float(candle[3]),
                "close": float(candle[4]),
                "volume": float(candle[5]),
                "confirmed": True,
            }
            for candle in ohlcv
        ]
        return sorted(candles, key=lambda candle: candle["time"])

    def _parse_ticker_message(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        data = payload.get("data") or {}
        last_price = data.get("lastPrice")
        if last_price is None:
            return None

        return {
            "price": float(last_price),
            "lastUpdatedAt": datetime.fromtimestamp(payload.get("ts", 0) / 1000, tz=UTC).isoformat()
            if payload.get("ts")
            else now_iso(),
            "source": "Bybit Public WebSocket",
        }

    def _parse_kline_message(self, payload: dict[str, Any]) -> list[dict[str, Any]]:
        parsed_candles: list[dict[str, Any]] = []
        raw_candles = payload.get("data") or []

        for candle in raw_candles:
            candle_start = int(candle["start"])
            candle_close_timestamp = int(candle.get("timestamp") or candle["end"])
            confirmed = bool(candle.get("confirm", False))

            parsed_candles.append(
                {
                    "time": candle_start,
                    "open": float(candle["open"]),
                    "high": float(candle["high"]),
                    "low": float(candle["low"]),
                    "close": float(candle["close"]),
                    "volume": float(candle["volume"]),
                    "confirmed": confirmed,
                    "lastUpdatedAt": datetime.fromtimestamp(
                        candle_close_timestamp / 1000,
                        tz=UTC,
                    ).isoformat(),
                    "source": "Bybit Public WebSocket",
                    "intervalMs": interval_to_milliseconds(self.interval),
                }
            )

        return parsed_candles

    async def _send_status(self, websocket: WebSocket, status: ConnectionStatus) -> None:
        await self._safe_send_json(
            websocket,
            {
                "type": "status",
                "payload": {
                    "state": status.state,
                    "message": status.message,
                    "source": status.source,
                    "lastUpdatedAt": status.last_updated_at,
                },
            },
        )

    async def _safe_send_json(self, websocket: WebSocket, payload: dict[str, Any]) -> None:
        try:
            await websocket.send_json(payload)
        except (WebSocketDisconnect, RuntimeError):
            raise ClientDisconnected() from None
