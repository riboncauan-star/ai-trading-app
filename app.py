"""ASGI entrypoint for the crypto chart analysis app.

Phase 1 intentionally exposes only live market data and candles. It does not
produce trading advice, signals, TP, or SL calculations.
"""

from backend.main import app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)