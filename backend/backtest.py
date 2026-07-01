from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

import pandas as pd
from pydantic import BaseModel, Field

from .config import settings
from .storage import MarketDataRepository
from .technical_indicators import IndicatorConfig, compute_technical_indicators


class BacktestRequest(BaseModel):
    interval: Literal["1", "5", "15", "60"] = settings.default_interval
    smaPeriod: int | None = Field(default=None, ge=settings.min_moving_average_period, le=settings.max_moving_average_period)
    emaPeriod: int | None = Field(default=None, ge=settings.min_moving_average_period, le=settings.max_moving_average_period)
    minCandles: int = Field(default=settings.backtest_default_min_candles, ge=10)
    initialCapital: float = Field(default=settings.backtest_default_initial_capital, gt=0)
    makerFeeRate: float = Field(default=settings.backtest_default_maker_fee_rate, ge=0)
    takerFeeRate: float = Field(default=settings.backtest_default_taker_fee_rate, ge=0)
    assumedOrderType: Literal["maker", "taker"] = "taker"
    slippageBps: float = Field(default=settings.backtest_default_slippage_bps, ge=0)
    positionSizeFraction: float = Field(default=1.0, gt=0, le=1)


@dataclass
class OpenPosition:
    direction: Literal["long", "short"]
    entry_signal_time: int
    entry_execution_time: int
    entry_price: float
    quantity: float
    notional: float
    entry_fee: float
    signal_reason: str


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _normalize_repository_candles(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "time": row["start_time"],
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]),
            "confirmed": bool(row["confirmed"]),
        }
        for row in rows
    ]


def _resample_candles(candles: list[dict[str, Any]], interval: str) -> list[dict[str, Any]]:
    if interval == "1":
        return candles

    frequency_map = {
        "5": ("5min", 5),
        "15": ("15min", 15),
        "60": ("1h", 60),
    }
    frequency, expected_count = frequency_map[interval]

    frame = pd.DataFrame(candles)
    if frame.empty:
        return []

    frame["timestamp"] = pd.to_datetime(frame["time"], unit="ms", utc=True)
    resampled = (
        frame.set_index("timestamp")
        .resample(frequency, label="left", closed="left")
        .agg(
            open=("open", "first"),
            high=("high", "max"),
            low=("low", "min"),
            close=("close", "last"),
            volume=("volume", "sum"),
            sample_count=("close", "count"),
        )
        .dropna(subset=["open", "high", "low", "close"])
    )
    resampled = resampled[resampled["sample_count"] == expected_count]

    return [
        {
            "time": int(index.value // 1_000_000),
            "open": float(row["open"]),
            "high": float(row["high"]),
            "low": float(row["low"]),
            "close": float(row["close"]),
            "volume": float(row["volume"]),
            "confirmed": True,
        }
        for index, row in resampled.iterrows()
    ]


def _build_indicator_lookup(indicators: dict[str, Any]) -> dict[int, dict[str, float]]:
    lookup: dict[int, dict[str, float]] = {}

    for point in indicators["series"]["sma"]:
        lookup.setdefault(int(point["time"]), {})["sma"] = float(point["value"])
    for point in indicators["series"]["ema"]:
        lookup.setdefault(int(point["time"]), {})["ema"] = float(point["value"])
    for point in indicators["series"]["rsi"]:
        lookup.setdefault(int(point["time"]), {})["rsi"] = float(point["value"])
    for point in indicators["series"]["macdLine"]:
        lookup.setdefault(int(point["time"]), {})["macdLine"] = float(point["value"])
    for point in indicators["series"]["macdSignal"]:
        lookup.setdefault(int(point["time"]), {})["macdSignal"] = float(point["value"])
    for point in indicators["series"]["macdHistogram"]:
        lookup.setdefault(int(point["time"]), {})["macdHistogram"] = float(point["value"])

    return lookup


def _signal_for_candle(candle: dict[str, Any], indicator_point: dict[str, float] | None) -> tuple[Literal["long", "short", "flat"], str]:
    if indicator_point is None:
        return "flat", "Indicator values are not available for this candle yet."

    required_keys = {"sma", "ema", "rsi", "macdLine", "macdSignal", "macdHistogram"}
    if not required_keys.issubset(indicator_point):
        return "flat", "Indicator values are incomplete for this candle."

    close_price = float(candle["close"])
    sma_value = indicator_point["sma"]
    ema_value = indicator_point["ema"]
    rsi_value = indicator_point["rsi"]
    macd_histogram = indicator_point["macdHistogram"]
    macd_line = indicator_point["macdLine"]
    macd_signal = indicator_point["macdSignal"]

    if close_price > sma_value and close_price > ema_value and rsi_value >= 55 and macd_histogram > 0 and macd_line > macd_signal:
        return "long", "Close > SMA/EMA, RSI >= 55, MACD histogram positive."
    if close_price < sma_value and close_price < ema_value and rsi_value <= 45 and macd_histogram < 0 and macd_line < macd_signal:
        return "short", "Close < SMA/EMA, RSI <= 45, MACD histogram negative."

    return "flat", "No directional consensus across SMA/EMA, RSI, and MACD."


def _apply_slippage(price: float, direction: Literal["buy", "sell"], slippage_bps: float) -> float:
    multiplier = slippage_bps / 10_000
    if direction == "buy":
        return price * (1 + multiplier)
    return price * (1 - multiplier)


def _mark_equity(
    cash_balance: float,
    position: OpenPosition | None,
    close_price: float,
    fee_rate: float,
) -> float:
    if position is None:
        return cash_balance

    if position.direction == "long":
        unrealized = (close_price - position.entry_price) * position.quantity
        estimated_exit_price = _apply_slippage(close_price, "sell", 0)
    else:
        unrealized = (position.entry_price - close_price) * position.quantity
        estimated_exit_price = _apply_slippage(close_price, "buy", 0)

    estimated_exit_fee = position.quantity * estimated_exit_price * fee_rate
    return cash_balance + unrealized - estimated_exit_fee


def _max_drawdown(equity_curve: list[dict[str, Any]]) -> float:
    peak = None
    max_drawdown = 0.0
    for point in equity_curve:
        equity = float(point["equity"])
        if peak is None or equity > peak:
            peak = equity
        if peak and peak > 0:
            drawdown = (peak - equity) / peak
            max_drawdown = max(max_drawdown, drawdown)
    return max_drawdown


def run_backtest(repository: MarketDataRepository, request: BacktestRequest) -> dict[str, Any]:
    stored_rows = repository.fetch_confirmed_candles()
    stored_candles = _normalize_repository_candles(stored_rows)
    candles = _resample_candles(stored_candles, request.interval)

    indicator_config = IndicatorConfig.from_periods(request.smaPeriod, request.emaPeriod)
    warmup_requirement = max(
        indicator_config.sma_period,
        indicator_config.ema_period,
        indicator_config.rsi_period,
        indicator_config.macd_slow_period + indicator_config.macd_signal_period - 1,
    )
    required_candles = max(request.minCandles, warmup_requirement + 2)

    if len(candles) < required_candles:
        return {
            "status": "insufficient_data",
            "message": (
                "テスト実行に必要な本数へ達していません。"
                f" 現在の利用可能本数は {len(candles)} 本、必要本数は {required_candles} 本です。"
            ),
            "dataAvailability": {
                "stored1mCandles": len(stored_candles),
                "availableCandlesForRequestedInterval": len(candles),
                "requiredCandles": required_candles,
                "interval": settings.allowed_intervals[request.interval],
            },
            "executionModel": {
                "signalDecision": "Confirmed candle N close",
                "orderExecution": "Next candle N+1 open",
                "lookAheadBiasProtection": True,
                "indicatorSource": "backend.technical_indicators.compute_technical_indicators",
            },
        }

    indicators = compute_technical_indicators(candles, indicator_config)
    indicator_lookup = _build_indicator_lookup(indicators)
    fee_rate = request.makerFeeRate if request.assumedOrderType == "maker" else request.takerFeeRate

    cash_balance = request.initialCapital
    position: OpenPosition | None = None
    pending_target: Literal["long", "short", "flat"] = "flat"
    pending_reason = "No signal yet."
    pending_signal_time: int | None = None
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []

    for index, candle in enumerate(candles):
        open_price = float(candle["open"])
        close_price = float(candle["close"])
        candle_time = int(candle["time"])

        if index > 0 and pending_signal_time is not None:
            if position is not None and pending_target != position.direction:
                exit_direction: Literal["buy", "sell"] = "sell" if position.direction == "long" else "buy"
                exit_price = _apply_slippage(open_price, exit_direction, request.slippageBps)
                exit_notional = position.quantity * exit_price
                exit_fee = exit_notional * fee_rate
                gross_pnl = (
                    (exit_price - position.entry_price) * position.quantity
                    if position.direction == "long"
                    else (position.entry_price - exit_price) * position.quantity
                )
                net_pnl = gross_pnl - position.entry_fee - exit_fee
                cash_balance += gross_pnl - exit_fee
                trades.append(
                    {
                        "direction": position.direction,
                        "signalTime": position.entry_signal_time,
                        "entryTime": position.entry_execution_time,
                        "exitTime": candle_time,
                        "entryPrice": position.entry_price,
                        "exitPrice": exit_price,
                        "quantity": position.quantity,
                        "grossPnl": gross_pnl,
                        "netPnl": net_pnl,
                        "entryFee": position.entry_fee,
                        "exitFee": exit_fee,
                        "holdingBars": index - next(
                            (
                                trade_index
                                for trade_index, historic_candle in enumerate(candles)
                                if int(historic_candle["time"]) == position.entry_execution_time
                            ),
                            index,
                        ),
                        "entryReason": position.signal_reason,
                        "exitReason": pending_reason,
                    }
                )
                position = None

            if position is None and pending_target in {"long", "short"}:
                entry_direction: Literal["buy", "sell"] = "buy" if pending_target == "long" else "sell"
                entry_price = _apply_slippage(open_price, entry_direction, request.slippageBps)
                notional = cash_balance * request.positionSizeFraction
                if notional > 0:
                    quantity = notional / entry_price
                    entry_fee = notional * fee_rate
                    cash_balance -= entry_fee
                    position = OpenPosition(
                        direction=pending_target,
                        entry_signal_time=pending_signal_time,
                        entry_execution_time=candle_time,
                        entry_price=entry_price,
                        quantity=quantity,
                        notional=notional,
                        entry_fee=entry_fee,
                        signal_reason=pending_reason,
                    )

        equity_curve.append(
            {
                "time": candle_time,
                "equity": _mark_equity(cash_balance, position, close_price, fee_rate),
            }
        )

        signal, reason = _signal_for_candle(candle, indicator_lookup.get(candle_time))
        pending_target = signal
        pending_reason = reason
        pending_signal_time = candle_time

    if position is not None:
        final_candle = candles[-1]
        final_price_direction: Literal["buy", "sell"] = "sell" if position.direction == "long" else "buy"
        exit_price = _apply_slippage(float(final_candle["close"]), final_price_direction, request.slippageBps)
        exit_notional = position.quantity * exit_price
        exit_fee = exit_notional * fee_rate
        gross_pnl = (
            (exit_price - position.entry_price) * position.quantity
            if position.direction == "long"
            else (position.entry_price - exit_price) * position.quantity
        )
        net_pnl = gross_pnl - position.entry_fee - exit_fee
        cash_balance += gross_pnl - exit_fee
        trades.append(
            {
                "direction": position.direction,
                "signalTime": position.entry_signal_time,
                "entryTime": position.entry_execution_time,
                "exitTime": int(final_candle["time"]),
                "entryPrice": position.entry_price,
                "exitPrice": exit_price,
                "quantity": position.quantity,
                "grossPnl": gross_pnl,
                "netPnl": net_pnl,
                "entryFee": position.entry_fee,
                "exitFee": exit_fee,
                "holdingBars": len(candles) - next(
                    (
                        trade_index
                        for trade_index, historic_candle in enumerate(candles)
                        if int(historic_candle["time"]) == position.entry_execution_time
                    ),
                    len(candles),
                ),
                "entryReason": position.signal_reason,
                "exitReason": "Forced close at the final available confirmed candle.",
            }
        )
        position = None
        equity_curve[-1]["equity"] = cash_balance

    wins = [trade for trade in trades if trade["netPnl"] > 0]
    losses = [trade for trade in trades if trade["netPnl"] < 0]
    gross_profit = sum(float(trade["netPnl"]) for trade in wins)
    gross_loss = sum(float(trade["netPnl"]) for trade in losses)
    profit_factor = None if gross_loss == 0 else gross_profit / abs(gross_loss)

    return {
        "status": "completed",
        "message": "実データのみを用いたバックテストを実行しました。",
        "strategy": {
            "name": "reference-technical-consensus",
            "description": "Close relative to SMA/EMA plus RSI and MACD alignment.",
        },
        "executionModel": {
            "signalDecision": "Confirmed candle N close",
            "orderExecution": "Next candle N+1 open",
            "lookAheadBiasProtection": True,
            "indicatorSource": "backend.technical_indicators.compute_technical_indicators",
            "assumedOrderType": request.assumedOrderType,
            "feeRateUsed": fee_rate,
            "slippageBps": request.slippageBps,
        },
        "dataWindow": {
            "stored1mCandles": len(stored_candles),
            "testedCandles": len(candles),
            "interval": settings.allowed_intervals[request.interval],
            "startTime": candles[0]["time"],
            "endTime": candles[-1]["time"],
            "computedAt": now_iso(),
        },
        "indicatorConfig": indicator_config.to_dict(),
        "summary": {
            "initialCapital": request.initialCapital,
            "finalEquity": cash_balance,
            "netPnl": cash_balance - request.initialCapital,
            "tradeCount": len(trades),
            "winRate": (len(wins) / len(trades) * 100) if trades else 0.0,
            "maxDrawdown": _max_drawdown(equity_curve),
            "profitFactor": profit_factor,
            "profitFactorStatus": "infinite" if gross_loss == 0 and gross_profit > 0 else "finite",
            "grossProfit": gross_profit,
            "grossLoss": gross_loss,
        },
        "trades": trades,
        "equityCurve": equity_curve,
    }


def backtest_status(repository: MarketDataRepository, interval: Literal["1", "5", "15", "60"], min_candles: int) -> dict[str, Any]:
    stored_rows = repository.fetch_confirmed_candles()
    stored_candles = _normalize_repository_candles(stored_rows)
    resampled_candles = _resample_candles(stored_candles, interval)
    default_indicator_config = IndicatorConfig.from_periods(None, None)
    warmup_requirement = max(
        default_indicator_config.sma_period,
        default_indicator_config.ema_period,
        default_indicator_config.rsi_period,
        default_indicator_config.macd_slow_period + default_indicator_config.macd_signal_period - 1,
    )
    required_candles = max(min_candles, warmup_requirement + 2)

    return {
        "status": "ready" if len(resampled_candles) >= required_candles else "insufficient_data",
        "stored1mCandles": len(stored_candles),
        "availableCandlesForInterval": len(resampled_candles),
        "requiredCandles": required_candles,
        "interval": settings.allowed_intervals[interval],
        "earliestAvailableTime": resampled_candles[0]["time"] if resampled_candles else None,
        "latestAvailableTime": resampled_candles[-1]["time"] if resampled_candles else None,
        "message": (
            "バックテスト実行に必要な本数を満たしています。"
            if len(resampled_candles) >= required_candles
            else "テスト実行できる本数に達していません。"
        ),
    }
