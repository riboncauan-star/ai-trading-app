export type Candle = {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  closed: boolean;
};

export type MarketSnapshot = {
  exchange: "binance";
  symbol: string;
  timeframe: Timeframe;
  source: string;
  last_update: string;
  candles: Candle[];
};

export type StreamStatus = {
  status: "connecting" | "connected" | "reconnecting";
  exchange: "binance";
  symbol: string;
  timeframe: Timeframe;
  source: string;
  last_update: string;
};

export type StreamMessage =
  | { type: "snapshot"; data: MarketSnapshot; message?: string | null }
  | { type: "candle"; data: Candle; message?: string | null }
  | { type: "status"; data: StreamStatus; message?: string | null }
  | { type: "error"; data: null; message: string };

export type Timeframe = "1m" | "5m" | "15m" | "1h" | "4h" | "1d";

export const TIMEFRAMES: Timeframe[] = ["1m", "5m", "15m", "1h", "4h", "1d"];
