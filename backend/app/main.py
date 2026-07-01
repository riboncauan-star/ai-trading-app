from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.app.models import StreamMessage
from backend.app.services.binance import (
    DEFAULT_SYMBOLS,
    EXCHANGE_NAME,
    SUPPORTED_TIMEFRAMES,
    BinanceSpotClient,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.binance = BinanceSpotClient()
    try:
        yield
    finally:
        await app.state.binance.close()


app = FastAPI(
    title="Crypto Chart Decision Support API",
    description=(
        "Phase 1 API: streams real Binance.US Spot candles only. "
        "This service is not investment advice."
    ),
    version="0.1.0",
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
        "exchange": "binanceus",
        "exchangeLabel": EXCHANGE_NAME,
        "marketType": "spot",
        "defaultSymbol": DEFAULT_SYMBOLS[0],
        "symbols": DEFAULT_SYMBOLS,
        "defaultTimeframe": "1m",
        "timeframes": SUPPORTED_TIMEFRAMES,
        "phase": "Phase 1 - real-time price and candlestick chart",
        "disclaimer": "本ツールは投資助言ではありません。投資判断は自己責任で行ってください。",
    }


@app.get("/api/candles")
async def candles(
    symbol: str = Query(default=DEFAULT_SYMBOLS[0]),
    timeframe: str = Query(default="1m"),
    limit: int = Query(default=200, ge=20, le=1000),
) -> dict[str, object]:
    client: BinanceSpotClient = app.state.binance
    data = await client.fetch_candles(symbol=symbol, timeframe=timeframe, limit=limit)
    return {
        "exchange": "binanceus",
        "exchangeLabel": EXCHANGE_NAME,
        "marketType": "spot",
        "symbol": symbol,
        "timeframe": timeframe,
        "candles": jsonable_encoder(data),
    }


@app.websocket("/ws/klines")
async def websocket_klines(
    websocket: WebSocket,
    symbol: str = DEFAULT_SYMBOLS[0],
    timeframe: str = "1m",
) -> None:
    await websocket.accept()
    client: BinanceSpotClient = app.state.binance

    try:
        client.websocket_url(symbol, timeframe)
    except ValueError as exc:
        await websocket.send_json(
            {
                "type": "error",
                "exchange": "binanceus",
                "market_type": "spot",
                "symbol": symbol,
                "timeframe": timeframe,
                "data": {"message": str(exc)},
            }
        )
        await websocket.close(code=1008)
        return

    await websocket.send_json(
        {
            "type": "status",
            "exchange": "binanceus",
            "market_type": "spot",
            "symbol": symbol,
            "timeframe": timeframe,
            "data": {"message": "Connected to Binance.US Spot kline stream"},
        }
    )

    try:
        async for candle in client.stream_candles(symbol=symbol, timeframe=timeframe):
            message = StreamMessage(
                type="candle",
                symbol=symbol,
                timeframe=timeframe,
                data=candle,
            )
            await websocket.send_json(jsonable_encoder(message))
    except WebSocketDisconnect:
        return


frontend_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str) -> FileResponse:
    index_html = frontend_dist / "index.html"
    if index_html.exists():
        return FileResponse(index_html)
    return FileResponse(Path(__file__).resolve().parents[2] / "frontend" / "public" / "dev.html")

