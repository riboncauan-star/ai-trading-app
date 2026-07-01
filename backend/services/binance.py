import asyncio
import json
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

import ccxt
import websockets

from backend.models import Candle, MarketSnapshot, StreamMessage, StreamStatus, Timeframe

logger = logging.getLogger(__name__)

SUPPORTED_TIMEFRAMES: set[str] = {"1m", "5m", "15m", "1h", "4h", "1d"}
DEFAULT_SYMBOL = "BTC/USDT"
DEFAULT_TIMEFRAME: Timeframe = "1m"
DEFAULT_LIMIT = 240


class MarketDataError(RuntimeError):
    """Raised when live exchange data cannot be fetched."""


class BinanceMarketDataService:
    exchange_name = "binance"
    source_label = "Binance Spot market-data API / WebSocket"

    def __init__(self) -> None:
        self._exchange = ccxt.binance(
            {
                "enableRateLimit": True,
                "options": {
                    "defaultType": "spot",
                    "fetchMarkets": ["spot"],
                },
            }
        )
        self._exchange.urls["api"]["public"] = "https://data-api.binance.vision/api/v3"

    def validate(self, symbol: str, timeframe: str) -> tuple[str, Timeframe]:
        normalized_symbol = symbol.strip().upper().replace("-", "/")
        if "/" not in normalized_symbol and normalized_symbol.endswith("USDT"):
            normalized_symbol = f"{normalized_symbol[:-4]}/USDT"

        if timeframe not in SUPPORTED_TIMEFRAMES:
            raise MarketDataError(
                f"Unsupported timeframe '{timeframe}'. Supported values: {', '.join(sorted(SUPPORTED_TIMEFRAMES))}."
            )

        return normalized_symbol, timeframe  # type: ignore[return-value]

    async def fetch_ohlcv(
        self,
        symbol: str = DEFAULT_SYMBOL,
        timeframe: Timeframe = DEFAULT_TIMEFRAME,
        limit: int = DEFAULT_LIMIT,
    ) -> MarketSnapshot:
        symbol, timeframe = self.validate(symbol, timeframe)
        candles = await asyncio.to_thread(self._fetch_ohlcv_sync, symbol, timeframe, limit)
        if not candles:
            raise MarketDataError(f"No candle data returned for {symbol} {timeframe}.")

        return MarketSnapshot(
            exchange=self.exchange_name,
            symbol=symbol,
            timeframe=timeframe,
            source=self.source_label,
            last_update=datetime.now(UTC),
            candles=candles,
        )

    def _fetch_ohlcv_sync(self, symbol: str, timeframe: Timeframe, limit: int) -> list[Candle]:
        try:
            raw_candles = self._exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        except Exception as exc:  # noqa: BLE001 - ccxt wraps exchange failures in several exception types.
            logger.exception("Failed to fetch OHLCV from Binance")
            raise MarketDataError(f"Failed to fetch Binance candles: {exc}") from exc

        return [
            Candle(
                time=int(item[0] / 1000),
                open=float(item[1]),
                high=float(item[2]),
                low=float(item[3]),
                close=float(item[4]),
                volume=float(item[5]),
                closed=True,
            )
            for item in raw_candles
        ]

    async def stream_candles(
        self,
        symbol: str = DEFAULT_SYMBOL,
        timeframe: Timeframe = DEFAULT_TIMEFRAME,
    ) -> AsyncIterator[StreamMessage]:
        symbol, timeframe = self.validate(symbol, timeframe)
        backoff_seconds = 1

        while True:
            yield StreamMessage(
                type="status",
                data=StreamStatus(
                    status="connecting",
                    exchange=self.exchange_name,
                    symbol=symbol,
                    timeframe=timeframe,
                    source=self.source_label,
                    last_update=datetime.now(UTC),
                ),
            )

            try:
                snapshot = await self.fetch_ohlcv(symbol=symbol, timeframe=timeframe, limit=DEFAULT_LIMIT)
                yield StreamMessage(type="snapshot", data=snapshot)

                stream_name = self._stream_name(symbol, timeframe)
                async with websockets.connect(
                    f"wss://data-stream.binance.vision/ws/{stream_name}",
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                ) as websocket:
                    backoff_seconds = 1
                    yield StreamMessage(
                        type="status",
                        data=StreamStatus(
                            status="connected",
                            exchange=self.exchange_name,
                            symbol=symbol,
                            timeframe=timeframe,
                            source=self.source_label,
                            last_update=datetime.now(UTC),
                        ),
                    )

                    async for raw_message in websocket:
                        candle = self._parse_kline(raw_message)
                        yield StreamMessage(type="candle", data=candle)

            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - keep the client alive while the exchange recovers.
                logger.warning("Binance stream interrupted; reconnecting", exc_info=exc)
                yield StreamMessage(type="error", message=f"Binance connection error: {exc}")
                yield StreamMessage(
                    type="status",
                    data=StreamStatus(
                        status="reconnecting",
                        exchange=self.exchange_name,
                        symbol=symbol,
                        timeframe=timeframe,
                        source=self.source_label,
                        last_update=datetime.now(UTC),
                    ),
                )
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30)

    def _parse_kline(self, raw_message: str) -> Candle:
        try:
            payload: dict[str, Any] = json.loads(raw_message)
            kline = payload["k"]
            return Candle(
                time=int(kline["t"] / 1000),
                open=float(kline["o"]),
                high=float(kline["h"]),
                low=float(kline["l"]),
                close=float(kline["c"]),
                volume=float(kline["v"]),
                closed=bool(kline["x"]),
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise MarketDataError(f"Unexpected Binance kline payload: {raw_message}") from exc

    def _stream_name(self, symbol: str, timeframe: Timeframe) -> str:
        base, quote = symbol.split("/")
        return f"{base.lower()}{quote.lower()}@kline_{timeframe}"
