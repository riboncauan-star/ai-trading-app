import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.models import MarketSnapshot
from backend.services.binance import (
    DEFAULT_SYMBOL,
    DEFAULT_TIMEFRAME,
    BinanceMarketDataService,
    MarketDataError,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Crypto Chart Analysis API",
    description=(
        "Phase 1 API for live crypto candles. This service provides market data only "
        "and does not provide investment advice."
    ),
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

market_data = BinanceMarketDataService()


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "phase": "1", "exchange": "binance"}


@app.get("/api/config")
async def config() -> dict[str, object]:
    return {
        "phase": 1,
        "exchange": "binance",
        "default_symbol": DEFAULT_SYMBOL,
        "default_timeframe": DEFAULT_TIMEFRAME,
        "supported_timeframes": ["1m", "5m", "15m", "1h", "4h", "1d"],
        "disclaimer": "本ツールは投資助言ではありません。投資判断は自己責任で行ってください。",
    }


@app.get("/api/candles", response_model=MarketSnapshot)
async def candles(
    symbol: str = Query(DEFAULT_SYMBOL, description="Trading pair, e.g. BTC/USDT"),
    timeframe: str = Query(DEFAULT_TIMEFRAME, description="Candle timeframe"),
    limit: int = Query(240, ge=1, le=1000),
) -> MarketSnapshot:
    try:
        return await market_data.fetch_ohlcv(symbol=symbol, timeframe=timeframe, limit=limit)
    except MarketDataError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.websocket("/ws/candles")
async def candle_stream(websocket: WebSocket) -> None:
    await websocket.accept()
    symbol = websocket.query_params.get("symbol", DEFAULT_SYMBOL)
    timeframe = websocket.query_params.get("timeframe", DEFAULT_TIMEFRAME)

    try:
        async for message in market_data.stream_candles(symbol=symbol, timeframe=timeframe):
            await websocket.send_json(message.model_dump(mode="json"))
    except WebSocketDisconnect:
        logger.info("Candle websocket client disconnected")
    except MarketDataError as exc:
        await websocket.send_json({"type": "error", "message": str(exc), "data": None})
    except Exception as exc:  # noqa: BLE001 - protect the ASGI worker from stream failures.
        logger.exception("Unhandled candle stream error")
        await websocket.send_json({"type": "error", "message": f"Stream failed: {exc}", "data": None})


frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str) -> FileResponse:
    index_file = frontend_dist / "index.html"
    if index_file.exists() and not full_path.startswith("api/"):
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="Frontend build not found. Run npm run build in frontend/.")
