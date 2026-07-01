import type { AppConfig, Candle } from "./types";

const apiBase = import.meta.env.VITE_API_BASE_URL ?? "";

export async function fetchConfig(): Promise<AppConfig> {
  const response = await fetch(`${apiBase}/api/config`);
  if (!response.ok) {
    throw new Error(`設定の取得に失敗しました: ${response.status}`);
  }
  return response.json();
}

export async function fetchCandles(symbol: string, timeframe: string): Promise<Candle[]> {
  const params = new URLSearchParams({ symbol, timeframe, limit: "240" });
  const response = await fetch(`${apiBase}/api/candles?${params.toString()}`);
  if (!response.ok) {
    throw new Error(`ローソク足の取得に失敗しました: ${response.status}`);
  }
  const payload = await response.json();
  return payload.candles;
}

export function buildKlineWebSocketUrl(symbol: string, timeframe: string): string {
  const params = new URLSearchParams({ symbol, timeframe });

  if (apiBase.startsWith("http://") || apiBase.startsWith("https://")) {
    const url = new URL(apiBase);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    url.pathname = "/ws/klines";
    url.search = params.toString();
    return url.toString();
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/ws/klines?${params.toString()}`;
}

