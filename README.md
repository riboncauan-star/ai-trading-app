# Crypto Chart Analysis App

Phase 1 implementation for a cryptocurrency chart decision-support app.

## Scope

Implemented:

- Binance.US Spot only
- Real OHLCV backfill via CCXT REST
- Real-time candle updates via Binance.US WebSocket kline stream
- FastAPI REST/WebSocket backend
- React + TypeScript frontend
- TradingView Lightweight Charts candlestick rendering
- Data source, freshness, and connection status display
- Risk and non-advice notices in the UI

Not implemented yet:

- Technical indicators
- Fundamental/sentiment indicators
- AI integrated judgment
- Entry zone, TP, SL, position sizing
- Backtesting and paper trading
- Futures/perpetual and multi-exchange support

Phase 1 must be verified before later phases are added.

## Run locally

Backend:

```bash
pip install -r requirements.txt
uvicorn app:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL, usually `http://localhost:5173`.

## Production-style build

```bash
cd frontend
npm install
npm run build
cd ..
uvicorn app:app
```

FastAPI will serve the built frontend from `frontend/dist`.

## Safety notes

- This tool is not investment advice.
- It does not guarantee price direction, profit, or loss prevention.
- No dummy or fabricated prices are used in production UI.
- If an exchange API fails, the app reports the error instead of generating substitute prices.
- Paper-trade validation is required before any real-money workflow is added.

