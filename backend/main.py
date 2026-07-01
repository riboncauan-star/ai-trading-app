import logging
from pathlib import Path

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import settings
from .market_stream import BybitMarketStream
from .technical_indicators import IndicatorConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

app = FastAPI(
    title="Crypto Chart Analysis App",
    description="Phase 1: Bybit BTC/USDT perpetual live price and candlestick stream.",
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
        "phase": "phase-2",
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
