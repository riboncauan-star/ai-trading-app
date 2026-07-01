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
    default_sma_period: int = 20
    default_ema_period: int = 50
    default_rsi_period: int = 14
    default_macd_fast_period: int = 12
    default_macd_slow_period: int = 26
    default_macd_signal_period: int = 9
    min_moving_average_period: int = 2
    max_moving_average_period: int = 200
    database_path: Path = field(
        default_factory=lambda: Path(__file__).resolve().parents[1] / "data" / "market_data.sqlite3"
    )
    backtest_default_initial_capital: float = 10_000.0
    backtest_default_min_candles: int = 1_000
    backtest_default_slippage_bps: float = 2.0
    backtest_default_maker_fee_rate: float = 0.0002
    backtest_default_taker_fee_rate: float = 0.00055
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
