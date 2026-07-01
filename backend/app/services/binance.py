import asyncio
import json
from datetime import UTC, datetime
from typing import AsyncIterator

import ccxt.async_support as ccxt
import websockets

from backend.app.models import Candle


SUPPORTED_TIMEFRAMES = ["1m", "5m", "15m", "1h", "4h", "1d"]
DEFAULT_SYMBOLS = ["BTC/USDT", "ETH/USDT", "BNB/USDT", "SOL/USDT", "XRP/USDT"]
EXCHANGE_NAME = "Binance.US Spot"


class BinanceSpotClient:
    def __init__(self) -> None:
        self._exchange = ccxt.binanceus(
            {
                "enableRateLimit": True,
                "options": {"defaultType": "spot"},
            }
        )

    async def close(self) -> None:
        await self._exchange.close()

    async def fetch_candles(
        self,
        symbol: str,
        timeframe: str,
        limit: int = 200,
    ) -> list[Candle]:
        self._validate_symbol(symbol)
        self._validate_timeframe(timeframe)

        rows = await self._exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        received_at = _utc_now()
        return [
            Candle(
                time=int(row[0] / 1000),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
                is_closed=True,
                source=EXCHANGE_NAME,
                received_at=received_at,
            )
            for row in rows
        ]

    def websocket_url(self, symbol: str, timeframe: str) -> str:
        self._validate_symbol(symbol)
        self._validate_timeframe(timeframe)
        stream_symbol = symbol.replace("/", "").lower()
        return f"wss://stream.binance.us:9443/ws/{stream_symbol}@kline_{timeframe}"

    async def stream_candles(self, symbol: str, timeframe: str) -> AsyncIterator[Candle]:
        url = self.websocket_url(symbol, timeframe)
        backoff_seconds = 1.0

        while True:
            try:
                async with websockets.connect(
                    url,
                    ping_interval=20,
                    ping_timeout=20,
                    close_timeout=5,
                    max_queue=32,
                ) as websocket:
                    backoff_seconds = 1.0
                    async for raw_message in websocket:
                        parsed = json.loads(raw_message)
                        candle = parsed.get("k", {})
                        if not candle:
                            continue
                        yield _parse_kline(candle)
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(backoff_seconds)
                backoff_seconds = min(backoff_seconds * 2, 30.0)

    @staticmethod
    def _validate_symbol(symbol: str) -> None:
        if symbol not in DEFAULT_SYMBOLS:
            allowed = ", ".join(DEFAULT_SYMBOLS)
            raise ValueError(f"Unsupported symbol: {symbol}. Allowed symbols: {allowed}")

    @staticmethod
    def _validate_timeframe(timeframe: str) -> None:
        if timeframe not in SUPPORTED_TIMEFRAMES:
            allowed = ", ".join(SUPPORTED_TIMEFRAMES)
            raise ValueError(f"Unsupported timeframe: {timeframe}. Allowed timeframes: {allowed}")


def _parse_kline(kline: dict[str, object]) -> Candle:
    return Candle(
        time=int(kline["t"]) // 1000,
        open=float(kline["o"]),
        high=float(kline["h"]),
        low=float(kline["l"]),
        close=float(kline["c"]),
        volume=float(kline["v"]),
        is_closed=bool(kline["x"]),
        source=EXCHANGE_NAME,
        received_at=_utc_now(),
    )


def _utc_now() -> str:
    return datetime.now(UTC).isoformat()

