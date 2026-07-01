from typing import Literal

from pydantic import BaseModel, Field


class Candle(BaseModel):
    time: int = Field(description="Unix timestamp in seconds")
    open: float
    high: float
    low: float
    close: float
    volume: float
    is_closed: bool = Field(description="Whether the exchange has closed the candle")
    source: str = Field(default="Binance.US Spot")
    received_at: str = Field(description="Server-side ISO-8601 timestamp")


class StreamMessage(BaseModel):
    type: Literal["snapshot", "candle", "status", "error"]
    exchange: str = "binanceus"
    market_type: str = "spot"
    symbol: str
    timeframe: str
    data: Candle | list[Candle] | dict[str, str]

