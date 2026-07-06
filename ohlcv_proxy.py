"""Server-side OHLCV proxy for Yahoo Finance and Binance.

Deploy separately and set MARKET_DATA_PROXY_URL to this service base URL.
API keys stay on the server; the React app only receives candle JSON.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

SYMBOL_MAP = {
    "USDJPY": "USDJPY=X",
    "EURUSD": "EURUSD=X",
    "GBPUSD": "GBPUSD=X",
    "GOLD": "GC=F",
    "XAUEUR": "XAUEUR=X",
    "WTI": "CL=F",
    "NIKKEI225": "^N225",
    "BTCUSDT": "BTCUSDT",
    "ETHUSDT": "ETHUSDT",
    "SOLUSDT": "SOLUSDT",
}

TIMEFRAME_YAHOO = {
    "1M": ("1mo", "10y"),
    "1W": ("1wk", "5y"),
    "1D": ("1d", "2y"),
    "4H": ("1h", "90d"),
    "1H": ("1h", "60d"),
    "15M": ("15m", "30d"),
}

TIMEFRAME_BINANCE = {
    "1M": "1M",
    "1W": "1w",
    "1D": "1d",
    "4H": "4h",
    "1H": "1h",
    "15M": "15m",
}


def _fetch_json(url: str, timeout: int = 12) -> Any:
    request = urllib.request.Request(url, headers={"User-Agent": "ai-multi-analysis-proxy/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_yahoo(symbol_id: str, timeframe_id: str, limit: int = 320) -> list[dict[str, Any]]:
    ticker = SYMBOL_MAP.get(symbol_id)
    if not ticker or symbol_id.endswith("USDT"):
        raise ValueError(f"Yahoo ticker not configured for {symbol_id}")
    interval, range_ = TIMEFRAME_YAHOO.get(timeframe_id, ("1h", "60d"))
    encoded = urllib.parse.quote(ticker, safe="")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{encoded}?interval={interval}&range={range_}"
    payload = _fetch_json(url)
    result = payload.get("chart", {}).get("result", [None])[0]
    if not result:
        raise ValueError("empty yahoo response")
    quote = result["indicators"]["quote"][0]
    candles = []
    for index, timestamp in enumerate(result.get("timestamp", [])):
        o = quote["open"][index]
        h = quote["high"][index]
        l = quote["low"][index]
        c = quote["close"][index]
        if None in (o, h, l, c):
            continue
        candles.append(
            {
                "time": int(timestamp) * 1000,
                "open": float(o),
                "high": float(h),
                "low": float(l),
                "close": float(c),
                "volume": float(quote.get("volume", [0] * len(result["timestamp"]))[index] or 0),
            }
        )
    return candles[-limit:]


def fetch_binance(symbol_id: str, timeframe_id: str, limit: int = 320) -> list[dict[str, Any]]:
    pair = SYMBOL_MAP.get(symbol_id)
    if not pair or not symbol_id.endswith("USDT"):
        raise ValueError(f"Binance pair not configured for {symbol_id}")
    interval = TIMEFRAME_BINANCE.get(timeframe_id, "1h")
    url = f"https://api.binance.com/api/v3/klines?symbol={pair}&interval={interval}&limit={min(limit, 1000)}"
    payload = _fetch_json(url)
    return [
        {
            "time": int(row[0]),
            "open": float(row[1]),
            "high": float(row[2]),
            "low": float(row[3]),
            "close": float(row[4]),
            "volume": float(row[5]),
        }
        for row in payload
    ]


def fetch_ohlcv(symbol_id: str, timeframe_id: str, limit: int = 320) -> list[dict[str, Any]]:
    if symbol_id.endswith("USDT"):
        return fetch_binance(symbol_id, timeframe_id, limit)
    return fetch_yahoo(symbol_id, timeframe_id, limit)


class ProxyHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Accept")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path not in ("/ohlcv", "/health"):
            self._send_json(404, {"error": "not found"})
            return
        if parsed.path == "/health":
            self._send_json(200, {"status": "ok"})
            return
        params = urllib.parse.parse_qs(parsed.query)
        symbol = (params.get("symbol") or params.get("ticker") or ["XAUEUR"])[0]
        timeframe = (params.get("timeframe") or params.get("tf") or ["1H"])[0]
        limit = int((params.get("limit") or params.get("count") or ["320"])[0])
        try:
            candles = fetch_ohlcv(symbol, timeframe, limit)
            self._send_json(
                200,
                {
                    "candles": candles,
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "count": len(candles),
                    "source": "ohlcv_proxy",
                },
            )
        except (urllib.error.URLError, ValueError, KeyError, json.JSONDecodeError) as error:
            self._send_json(502, {"error": str(error), "symbol": symbol, "timeframe": timeframe})

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    import os

    port = int(os.getenv("OHLCV_PROXY_PORT", "8787"))
    server = HTTPServer(("0.0.0.0", port), ProxyHandler)
    print(f"OHLCV proxy listening on http://0.0.0.0:{port}/ohlcv")
    server.serve_forever()


if __name__ == "__main__":
    main()
