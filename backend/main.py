import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .backtest import BacktestRequest, backtest_status, run_backtest
from .collector import BybitBackgroundCollector
from .config import settings
from .market_stream import BybitMarketStream
from .storage import MarketDataRepository
from .technical_indicators import IndicatorConfig

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    repository = MarketDataRepository(settings.database_path)
    collector = BybitBackgroundCollector(repository)
    collector_task = asyncio.create_task(collector.run_forever())

    app.state.repository = repository
    app.state.collector = collector
    app.state.collector_task = collector_task

    try:
        yield
    finally:
        await collector.stop()
        collector_task.cancel()
        with suppress(asyncio.CancelledError):
            await collector_task
        repository.close()


app = FastAPI(
    title="Crypto Chart Analysis App",
    description="Phase 3 Step B: Bybit live stream, technical indicators, persistent accumulation, and backtest engine.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/config")
async def config() -> dict[str, object]:
    return {
        "exchange": settings.exchange_name,
        "marketType": settings.market_type,
        "symbol": settings.display_symbol,
        "instrument": settings.ws_symbol,
        "defaultInterval": settings.default_interval,
        "allowedIntervals": settings.allowed_intervals,
        "indicatorDefaults": {
            "smaPeriod": settings.default_sma_period,
            "emaPeriod": settings.default_ema_period,
            "rsiPeriod": settings.default_rsi_period,
            "macdFastPeriod": settings.default_macd_fast_period,
            "macdSlowPeriod": settings.default_macd_slow_period,
            "macdSignalPeriod": settings.default_macd_signal_period,
        },
        "indicatorBounds": {
            "movingAverageMin": settings.min_moving_average_period,
            "movingAverageMax": settings.max_moving_average_period,
        },
        "storage": {
            "databasePath": str(settings.database_path),
            "confirmedCandleInterval": "1m",
            "higherTimeframesGeneratedFrom": "1m resampling",
            "gapDetection": {
                "supportedIntervals": ["1"],
                "api": ["/api/storage/status", "/api/storage/gaps?interval=1"],
            },
        },
        "backtestDefaults": {
            "initialCapital": settings.backtest_default_initial_capital,
            "minCandles": settings.backtest_default_min_candles,
            "slippageBps": settings.backtest_default_slippage_bps,
            "makerFeeRate": settings.backtest_default_maker_fee_rate,
            "takerFeeRate": settings.backtest_default_taker_fee_rate,
            "failOnGaps": False,
        },
        "phase": "phase-3-step-b",
    }


@app.websocket("/ws/market")
async def market_stream(websocket: WebSocket) -> None:
    interval = websocket.query_params.get("interval", settings.default_interval)
    sma_period = websocket.query_params.get("smaPeriod")
    ema_period = websocket.query_params.get("emaPeriod")

    if interval not in settings.allowed_intervals:
        await websocket.accept()
        await websocket.send_json(
            {
                "type": "error",
                "payload": {
                    "message": f"Unsupported interval: {interval}",
                    "allowedIntervals": settings.allowed_intervals,
                },
            }
        )
        await websocket.close(code=1008)
        return

    try:
        indicator_config = IndicatorConfig.from_periods(
            int(sma_period) if sma_period else None,
            int(ema_period) if ema_period else None,
        )
    except ValueError as exc:
        await websocket.accept()
        await websocket.send_json(
            {
                "type": "error",
                "payload": {
                    "message": str(exc),
                },
            }
        )
        await websocket.close(code=1008)
        return

    await websocket.accept()
    streamer = BybitMarketStream(interval=interval, indicator_config=indicator_config)
    try:
        await streamer.run(websocket)
    finally:
        await streamer.close()


@app.get("/api/storage/status")
async def storage_status(request: Request) -> dict[str, object]:
    repository: MarketDataRepository = request.app.state.repository
    collector: BybitBackgroundCollector = request.app.state.collector
    return {
        "storage": repository.get_storage_status(),
        "collector": collector.runtime_state.to_payload(),
    }


@app.get("/api/storage/gaps")
async def storage_gaps(request: Request, interval: str = "1") -> dict[str, object]:
    if interval != "1":
        return {
            "status": "error",
            "message": "Currently only persisted 1-minute gaps are supported.",
            "supportedIntervals": ["1"],
        }

    repository: MarketDataRepository = request.app.state.repository
    candle_gaps = repository.fetch_candle_gaps()
    metric_gaps = repository.fetch_derivatives_metric_gaps()
    return {
        "status": "ok",
        "interval": "1m",
        "confirmedCandleGaps": candle_gaps,
        "derivativesMetricGaps": metric_gaps,
    }


@app.get("/api/backtest/status")
async def backtest_readiness(
    request: Request,
    interval: str = settings.default_interval,
    minCandles: int = settings.backtest_default_min_candles,
) -> dict[str, object]:
    if interval not in settings.allowed_intervals:
        return {
            "status": "error",
            "message": f"Unsupported interval: {interval}",
            "allowedIntervals": settings.allowed_intervals,
        }

    repository: MarketDataRepository = request.app.state.repository
    return backtest_status(repository, interval=interval, min_candles=minCandles)


@app.post("/api/backtest/run")
async def run_backtest_endpoint(request: Request, payload: BacktestRequest) -> dict[str, object]:
    repository: MarketDataRepository = request.app.state.repository
    return run_backtest(repository, payload)


def _frontend_dist_path(relative_path: str) -> Path:
    relative = relative_path or "index.html"
    return settings.frontend_dist / relative


@app.get("/")
async def serve_frontend_root():
    index_file = _frontend_dist_path("index.html")
    if index_file.exists():
        return FileResponse(index_file)
    return JSONResponse(
        {
            "message": "Frontend build not found. Run `npm --prefix frontend run build` or use the Vite dev server.",
        },
        status_code=404,
    )


@app.get("/{full_path:path}")
async def serve_frontend_assets(full_path: str):
    if full_path.startswith("api/") or full_path.startswith("ws/"):
        return JSONResponse({"message": "Not found"}, status_code=404)

    asset_file = _frontend_dist_path(full_path)
    if asset_file.exists() and asset_file.is_file():
        return FileResponse(asset_file)

    index_file = _frontend_dist_path("index.html")
    if index_file.exists():
        return FileResponse(index_file)

    return JSONResponse(
        {
            "message": "Frontend build not found. Run `npm --prefix frontend run build` or use the Vite dev server.",
        },
        status_code=404,
    )
