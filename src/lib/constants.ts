import type { Symbol, Timeframe } from "./types";

export const TIMEFRAMES: Timeframe[] = [
  { id: "1M", label: "月足", interval: "1M", brokerInterval: "1mo", mt5Interval: "MN1", yahoo: "1mo", range: "10y", style: "長期投資" },
  { id: "1W", label: "週足", interval: "1w", brokerInterval: "1w", mt5Interval: "W1", yahoo: "1wk", range: "5y", style: "スイング投資" },
  { id: "1D", label: "日足", interval: "1d", brokerInterval: "1d", mt5Interval: "D1", yahoo: "1d", range: "2y", style: "ポジショントレード" },
  { id: "4H", label: "4時間足", interval: "4h", brokerInterval: "4h", mt5Interval: "H4", yahoo: "1h", range: "90d", style: "短期スイング" },
  { id: "1H", label: "1時間足", interval: "1h", brokerInterval: "1h", mt5Interval: "H1", yahoo: "1h", range: "60d", style: "デイトレード" },
  { id: "15M", label: "15分足", interval: "15m", brokerInterval: "15m", mt5Interval: "M15", yahoo: "15m", range: "30d", style: "スキャルピング" },
];

export const SYMBOLS: Symbol[] = [
  { id: "USDJPY", name: "USD/JPY", group: "FX", base: 157.2, decimals: 3, currency: "¥", tv: "FX:USDJPY", yahoo: "USDJPY=X", volatility: 0.0012 },
  { id: "EURUSD", name: "EUR/USD", group: "FX", base: 1.083, decimals: 5, currency: "$", tv: "FX:EURUSD", yahoo: "EURUSD=X", volatility: 0.0009 },
  { id: "GBPUSD", name: "GBP/USD", group: "FX", base: 1.271, decimals: 5, currency: "$", tv: "FX:GBPUSD", yahoo: "GBPUSD=X", volatility: 0.0011 },
  { id: "GOLD", name: "GOLD", group: "先物", base: 2380, decimals: 2, currency: "$", tv: "OANDA:XAUUSD", yahoo: "GC=F", volatility: 0.0021 },
  { id: "XAUEUR", name: "XAUEUR", group: "先物", base: 3500, decimals: 2, currency: "€", tv: "OANDA:XAUEUR", yahoo: "XAUEUR=X", volatility: 0.002, xauEur: true },
  { id: "WTI", name: "原油 WTI", group: "先物", base: 82.4, decimals: 2, currency: "$", tv: "NYMEX:CL1!", yahoo: "CL=F", volatility: 0.003 },
  { id: "NIKKEI225", name: "日経225", group: "先物", base: 40120, decimals: 0, currency: "¥", tv: "TVC:NI225", yahoo: "^N225", volatility: 0.002 },
  { id: "BTCUSDT", name: "BTC/USDT", group: "暗号通貨", base: 64000, decimals: 2, currency: "$", tv: "BINANCE:BTCUSDT", binance: "BTCUSDT", volatility: 0.006 },
  { id: "ETHUSDT", name: "ETH/USDT", group: "暗号通貨", base: 3300, decimals: 2, currency: "$", tv: "BINANCE:ETHUSDT", binance: "ETHUSDT", volatility: 0.007 },
  { id: "SOLUSDT", name: "SOL/USDT", group: "暗号通貨", base: 150, decimals: 2, currency: "$", tv: "BINANCE:SOLUSDT", binance: "SOLUSDT", volatility: 0.009 },
];

export function timeframeById(id: string): Timeframe {
  return TIMEFRAMES.find((item) => item.id === id) ?? TIMEFRAMES[4];
}

export function symbolById(id: string): Symbol {
  return SYMBOLS.find((item) => item.id === id) ?? SYMBOLS.find((item) => item.id === "XAUEUR")!;
}
