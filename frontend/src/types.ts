export type Candle = {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  is_closed: boolean;
  source: string;
  received_at: string;
};

export type AppConfig = {
  exchange: string;
  exchangeLabel: string;
  marketType: string;
  defaultSymbol: string;
  symbols: string[];
  defaultTimeframe: string;
  timeframes: string[];
  phase: string;
  disclaimer: string;
};

export type StreamMessage =
  | {
      type: "candle";
      exchange: string;
      market_type: string;
      symbol: string;
      timeframe: string;
      data: Candle;
    }
  | {
      type: "status" | "error";
      exchange: string;
      market_type: string;
      symbol: string;
      timeframe: string;
      data: { message: string };
    };

