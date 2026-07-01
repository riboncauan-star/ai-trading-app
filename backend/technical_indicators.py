from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from .config import settings


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class IndicatorConfig:
    sma_period: int = settings.default_sma_period
    ema_period: int = settings.default_ema_period
    rsi_period: int = settings.default_rsi_period
    macd_fast_period: int = settings.default_macd_fast_period
    macd_slow_period: int = settings.default_macd_slow_period
    macd_signal_period: int = settings.default_macd_signal_period

    @classmethod
    def from_periods(cls, sma_period: int | None, ema_period: int | None) -> "IndicatorConfig":
        sma = settings.default_sma_period if sma_period is None else sma_period
        ema = settings.default_ema_period if ema_period is None else ema_period

        for name, value in {"smaPeriod": sma, "emaPeriod": ema}.items():
            if not settings.min_moving_average_period <= value <= settings.max_moving_average_period:
                raise ValueError(
                    f"{name} must be between "
                    f"{settings.min_moving_average_period} and {settings.max_moving_average_period}"
                )

        return cls(sma_period=sma, ema_period=ema)

    def to_dict(self) -> dict[str, int]:
        return {
            "smaPeriod": self.sma_period,
            "emaPeriod": self.ema_period,
            "rsiPeriod": self.rsi_period,
            "macdFastPeriod": self.macd_fast_period,
            "macdSlowPeriod": self.macd_slow_period,
            "macdSignalPeriod": self.macd_signal_period,
        }


def _series_points(times: pd.Series, values: pd.Series, latest_only: bool) -> list[dict[str, float | int]]:
    points = [
        {
            "time": int(time_value),
            "value": float(value),
        }
        for time_value, value in zip(times, values, strict=False)
        if pd.notna(value)
    ]

    if latest_only:
        return points[-1:] if points else []
    return points


def _status_payload(
    points: list[dict[str, float | int]],
    required_candles: int,
    available_candles: int,
    label: str,
) -> dict[str, Any]:
    if not points:
        return {
            "status": "insufficient_history",
            "message": (
                f"{label} の計算には少なくとも {required_candles} 本のローソク足が必要です。"
                f"現在は {available_candles} 本です。"
            ),
            "value": None,
            "time": None,
            "requiredCandles": required_candles,
            "availableCandles": available_candles,
        }

    latest = points[-1]
    return {
        "status": "ready",
        "message": f"{label} をバックエンドで計算済みです。",
        "value": latest["value"],
        "time": latest["time"],
        "requiredCandles": required_candles,
        "availableCandles": available_candles,
    }


def _macd_status_payload(
    macd_points: list[dict[str, float | int]],
    signal_points: list[dict[str, float | int]],
    histogram_points: list[dict[str, float | int]],
    required_candles: int,
    available_candles: int,
) -> dict[str, Any]:
    if not macd_points or not signal_points or not histogram_points:
        return {
            "status": "insufficient_history",
            "message": (
                f"MACD の計算には少なくとも {required_candles} 本のローソク足が必要です。"
                f"現在は {available_candles} 本です。"
            ),
            "macdLine": None,
            "signalLine": None,
            "histogram": None,
            "time": None,
            "requiredCandles": required_candles,
            "availableCandles": available_candles,
        }

    latest_macd = macd_points[-1]
    latest_signal = signal_points[-1]
    latest_histogram = histogram_points[-1]
    return {
        "status": "ready",
        "message": "MACD をバックエンドで計算済みです。",
        "macdLine": latest_macd["value"],
        "signalLine": latest_signal["value"],
        "histogram": latest_histogram["value"],
        "time": latest_macd["time"],
        "requiredCandles": required_candles,
        "availableCandles": available_candles,
    }


def _build_dataframe(candles: list[dict[str, Any]]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "time": candle["time"],
                "close": float(candle["close"]),
            }
            for candle in candles
        ]
    )


def compute_technical_indicators(
    candles: list[dict[str, Any]],
    config: IndicatorConfig,
    *,
    latest_only: bool = False,
) -> dict[str, Any]:
    candle_count = len(candles)
    if candle_count == 0:
        return {
            "computedAt": _now_iso(),
            "source": "FastAPI backend / Bybit candle stream",
            "candleCount": 0,
            "config": config.to_dict(),
            "series": {
                "sma": [],
                "ema": [],
                "rsi": [],
                "macdLine": [],
                "macdSignal": [],
                "macdHistogram": [],
            },
            "latest": {
                "sma": _status_payload([], config.sma_period, 0, f"SMA({config.sma_period})"),
                "ema": _status_payload([], config.ema_period, 0, f"EMA({config.ema_period})"),
                "rsi": _status_payload([], config.rsi_period, 0, f"RSI({config.rsi_period})"),
                "macd": _macd_status_payload(
                    [],
                    [],
                    [],
                    config.macd_slow_period + config.macd_signal_period - 1,
                    0,
                ),
            },
        }

    frame = _build_dataframe(candles)
    closes = frame["close"]
    times = frame["time"]

    sma_values = closes.rolling(window=config.sma_period, min_periods=config.sma_period).mean()
    ema_values = closes.ewm(span=config.ema_period, adjust=False, min_periods=config.ema_period).mean()

    delta = closes.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / config.rsi_period, adjust=False, min_periods=config.rsi_period).mean()
    avg_loss = loss.ewm(alpha=1 / config.rsi_period, adjust=False, min_periods=config.rsi_period).mean()
    rs = avg_gain.divide(avg_loss.replace(0, pd.NA))
    rsi_values = 100 - (100 / (1 + rs))
    rsi_values = rsi_values.mask((avg_loss == 0) & (avg_gain > 0), 100.0)
    rsi_values = rsi_values.mask((avg_gain == 0) & (avg_loss > 0), 0.0)
    rsi_values = rsi_values.mask((avg_gain == 0) & (avg_loss == 0), 50.0)

    ema_fast = closes.ewm(
        span=config.macd_fast_period,
        adjust=False,
        min_periods=config.macd_fast_period,
    ).mean()
    ema_slow = closes.ewm(
        span=config.macd_slow_period,
        adjust=False,
        min_periods=config.macd_slow_period,
    ).mean()
    macd_line = ema_fast - ema_slow
    macd_signal = macd_line.ewm(
        span=config.macd_signal_period,
        adjust=False,
        min_periods=config.macd_signal_period,
    ).mean()
    macd_histogram = macd_line - macd_signal

    sma_points = _series_points(times, sma_values, latest_only)
    ema_points = _series_points(times, ema_values, latest_only)
    rsi_points = _series_points(times, rsi_values, latest_only)
    macd_line_points = _series_points(times, macd_line, latest_only)
    macd_signal_points = _series_points(times, macd_signal, latest_only)
    macd_histogram_points = _series_points(times, macd_histogram, latest_only)

    return {
        "computedAt": _now_iso(),
        "source": "FastAPI backend / Bybit candle stream",
        "candleCount": candle_count,
        "config": config.to_dict(),
        "series": {
            "sma": sma_points,
            "ema": ema_points,
            "rsi": rsi_points,
            "macdLine": macd_line_points,
            "macdSignal": macd_signal_points,
            "macdHistogram": macd_histogram_points,
        },
        "latest": {
            "sma": _status_payload(sma_points, config.sma_period, candle_count, f"SMA({config.sma_period})"),
            "ema": _status_payload(ema_points, config.ema_period, candle_count, f"EMA({config.ema_period})"),
            "rsi": _status_payload(rsi_points, config.rsi_period, candle_count, f"RSI({config.rsi_period})"),
            "macd": _macd_status_payload(
                macd_line_points,
                macd_signal_points,
                macd_histogram_points,
                config.macd_slow_period + config.macd_signal_period - 1,
                candle_count,
            ),
        },
    }
