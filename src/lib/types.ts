export interface AppConfig {
  marketDataProxyUrl?: string;
  marketDataProxyPath?: string;
  brokerApiBaseUrl?: string;
  brokerApiPath?: string;
  mt5BridgeUrl?: string;
  mt5BridgePath?: string;
  economicCalendarUrl?: string;
  economicCalendarPath?: string;
}

export interface Symbol {
  id: string;
  name: string;
  group: string;
  base: number;
  decimals: number;
  currency: string;
  tv: string;
  yahoo?: string;
  binance?: string;
  volatility: number;
  xauEur?: boolean;
}

export interface Timeframe {
  id: string;
  label: string;
  interval: string;
  brokerInterval: string;
  mt5Interval: string;
  yahoo: string;
  range: string;
  style: string;
}

export interface Candle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface MacdValue {
  line: number;
  signal: number;
  histogram: number;
}

export interface BollingerBands {
  upper: number;
  middle: number;
  lower: number;
  width: number;
}

export interface Indicators {
  close: number;
  rsi: number;
  macd: MacdValue;
  sma20: number;
  sma50: number;
  sma200: number;
  adx: number;
  atr: number;
  bb: BollingerBands;
  momentum: number;
  directionScore: number;
  direction: "Buy" | "Sell" | "Wait";
}

export interface ExecutionCosts {
  spread: number;
  slippage: number;
  commission: number;
  source?: string;
}

export interface BacktestResult {
  status: string;
  trades: number;
  winRate: number | null;
  profitFactor: number | null;
  maxDrawdown: number | null;
  maxDrawdownPct: number | null;
  expectancy: number | null;
  grossProfit: number | null;
  grossLoss: number | null;
  avgWin: number | null;
  avgLoss: number | null;
  costs: ExecutionCosts | null;
  confidenceAllowed: boolean;
}

export interface EconomicEvent {
  title: string;
  impact: string;
  time: string;
  windowMinutes: number;
  country?: string;
}

export interface OhlcvResult {
  candles: Candle[];
  real: boolean;
  source: string;
  detail: string;
  lastUpdatedAt: string;
  lastCandleAt: number | null;
  requestedSymbol: string;
  requestedTimeframe: string;
  attempts?: FetchAttempt[];
  fallbackReason?: string;
}

export interface FetchAttempt {
  name: string;
  status: string;
  message: string;
  endpoint?: string;
  records?: number;
  lastCandleAt?: number | null;
  durationMs?: number;
}

export interface ExecLog {
  id: number;
  spread: number;
  slippage: number;
  executionMs: number;
  createdAt: string;
}

export interface BidAsk {
  bid: number;
  ask: number;
  spread: number;
  slippage: number;
  source?: string;
}

export type Decision = "Buy" | "Sell" | "Wait";
