from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


ExchangeName = Literal["binance"]
Timeframe = Literal["1m", "5m", "15m", "1h", "4h", "1d"]


class Candle(BaseModel):
    time: int = Field(description="Unix timestamp in seconds, suitable for chart rendering")
    open: float
    high: float
    low: float
    close: float
    volume: float
    closed: bool = Field(description="Whether the candle is final on the exchange")


class MarketSnapshot(BaseModel):
    exchange: ExchangeName
    symbol: str
    timeframe: Timeframe
    source: str
    last_update: datetime
    candles: list[Candle]


class StreamStatus(BaseModel):
    status: Literal["connecting", "connected", "reconnecting"]
    exchange: ExchangeName
    symbol: str
    timeframe: Timeframe
    source: str
    last_update: datetime


class StreamMessage(BaseModel):
    type: Literal["snapshot", "candle", "status", "error"]
    data: MarketSnapshot | Candle | StreamStatus | None = None
    message: str | None = None
