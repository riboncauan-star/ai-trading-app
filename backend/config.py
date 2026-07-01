from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    exchange_name: str = "Bybit"
    market_type: str = "USDT Perpetual"
    display_symbol: str = "BTC/USDT"
    ws_symbol: str = "BTCUSDT"
    ccxt_symbol: str = "BTC/USDT:USDT"
    ws_url: str = "wss://stream.bybit.com/v5/public/linear"
    default_interval: str = "1"
    history_limit: int = 200
    allowed_intervals: dict[str, str] = field(
        default_factory=lambda: {
            "1": "1m",
            "5": "5m",
            "15": "15m",
            "60": "1h",
        }
    )
    frontend_dist: Path = field(
        default_factory=lambda: Path(__file__).resolve().parents[1] / "frontend" / "dist"
    )


settings = Settings()
