import { calculateBacktest, computeTpMultiplier, resolveExecutionCosts } from "./backtest";
import { calculateIndicators, trendStrengthLabel } from "./indicators";
import type {
  BidAsk,
  Candle,
  Decision,
  ExecLog,
  Indicators,
  OhlcvResult,
  Symbol,
  Timeframe,
} from "./types";
import { clamp, normalizePrice, numberOr, seededRandom } from "./utils";

export interface EconomicFilterState {
  active: boolean;
  source?: string;
  apiConnected?: boolean;
  fallbackReason?: string;
  endpoint?: string;
  lastUpdatedAt?: string | null;
  event?: { title: string; windowMinutes?: number };
  minutesToEvent?: number;
  phase?: string;
  windowMinutes?: number;
  reason?: string;
}

export interface MarketBundle {
  primary: OhlcvResult;
  higher: OhlcvResult;
  lower: OhlcvResult;
}

export interface AnalysisResult {
  symbol: Symbol;
  timeframe: Timeframe;
  basePrice: number;
  seedKey: string;
  imageHash: string;
  decision: Decision;
  reason: string;
  indicators: Indicators;
  higherIndicators: Indicators;
  lowerIndicators: Indicators;
  trendStrength: string;
  buyScore: number;
  sellScore: number;
  diff: number;
  hysteresis: number;
  economic: EconomicFilterState;
  market: MarketBundle;
  entryMin: number | null;
  entryMax: number | null;
  tp1: number | null;
  tp2: number | null;
  sl: number | null;
  rr: number | null;
  atrValue: number;
  tpMultiplier: number;
  momentumMultiplier: number;
  backtest: ReturnType<typeof calculateBacktest>;
  confidence: number | null;
  realValidated: boolean;
  strategy: string;
  bidAsk: BidAsk;
}

export function computeBidAsk(midPrice: number, symbol: Symbol, execLogs: ExecLog[] | null | undefined): BidAsk {
  const costs = resolveExecutionCosts(symbol, execLogs);
  const halfSpread = costs.spread / 2;
  return {
    bid: midPrice - halfSpread,
    ask: midPrice + halfSpread,
    spread: costs.spread,
    slippage: costs.slippage,
    source: costs.source,
  };
}

export function recommendedStrategy(timeframe: Timeframe, decision: Decision, indicators: Indicators): string {
  const base = timeframe.style;
  if (decision === "Wait") {
    if (timeframe.id === "1D" && indicators.direction === "Buy") return `${base} / 様子見から買い`;
    return `${base} / 様子見`;
  }
  if (timeframe.id === "1D" && decision === "Buy") return `${base} / 様子見から買い`;
  return `${base} / ${decision === "Buy" ? "買い優先" : "売り優先"}`;
}

export function buildAnalysis(
  symbol: Symbol,
  timeframe: Timeframe,
  market: MarketBundle,
  imageHash: string,
  economic: EconomicFilterState,
  execLogs: ExecLog[] | null | undefined,
): AnalysisResult {
  const candles = market.primary.candles;
  const latest = candles[candles.length - 1] ?? { close: symbol.base };
  const indicators = calculateIndicators(candles);
  const higherIndicators = calculateIndicators(market.higher.candles);
  const lowerIndicators = calculateIndicators(market.lower.candles);
  const basePrice = numberOr(latest.close, symbol.base);
  const seedKey = `${imageHash}|${symbol.id}|${normalizePrice(basePrice, symbol)}|${timeframe.id}`;
  const rng = seededRandom(seedKey);
  const buyFromTrend = clamp(50 + indicators.directionScore * 46, 0, 100);
  const sellFromTrend = clamp(50 - indicators.directionScore * 46, 0, 100);
  const rsiBias = Number.isFinite(indicators.rsi) ? clamp((50 - indicators.rsi) / 50, -0.22, 0.22) : 0;
  const indicatorBuy = clamp(buyFromTrend + rsiBias * 100, 0, 100);
  const indicatorSell = clamp(sellFromTrend - rsiBias * 100, 0, 100);
  const fundamentalTilt = economic.active ? 0 : (rng() - 0.5) * 10;
  const sentimentTilt = (rng() - 0.5) * 12;
  const buyScore =
    buyFromTrend * 0.35 + indicatorBuy * 0.25 + (50 + fundamentalTilt) * 0.3 + (50 + sentimentTilt) * 0.1;
  const sellScore =
    sellFromTrend * 0.35 + indicatorSell * 0.25 + (50 - fundamentalTilt) * 0.3 + (50 - sentimentTilt) * 0.1;
  const diff = buyScore - sellScore;
  const adxValue = numberOr(indicators.adx, 0);
  const hysteresis = 6 + Math.max(0, 28 - adxValue) * 0.55;
  const higherAligned =
    higherIndicators.direction === "Wait" ||
    indicators.direction === "Wait" ||
    higherIndicators.direction === indicators.direction;
  const lowerAligned =
    lowerIndicators.direction === "Wait" ||
    indicators.direction === "Wait" ||
    lowerIndicators.direction === indicators.direction;
  let decision: Decision =
    Math.abs(diff) <= hysteresis || adxValue < 16 ? "Wait" : diff > 0 ? "Buy" : "Sell";
  let reason = "Buy/Sellスコア差がヒステリシス幅を明確に超えました。";
  if (economic.active) {
    decision = "Wait";
    reason = economic.reason ?? `${economic.event?.title ?? "経済指標"} の接近により経済指標フィルターが発動しています。`;
  } else if (!higherAligned || !lowerAligned) {
    decision = "Wait";
    reason = "上位足と下位足の方向が一致していないためWaitへ寄せました。";
  } else if (Math.abs(diff) <= hysteresis) {
    reason = "Buy/Sellスコアが僅差のため、ヒステリシスによりWaitへ寄せました。";
  } else if (adxValue < 16) {
    reason = "ADX相当トレンド強度が低く、レンジ相場としてWaitへ寄せました。";
  }
  const atrValue = Number.isFinite(indicators.atr) ? indicators.atr : basePrice * symbol.volatility * 4;
  const tpMultiplier = computeTpMultiplier(indicators, timeframe);
  const directionSign = decision === "Sell" ? -1 : 1;
  const entryMin = decision === "Wait" ? null : basePrice - directionSign * atrValue * 0.18;
  const entryMax = decision === "Wait" ? null : basePrice + directionSign * atrValue * 0.12;
  const tp1 = decision === "Wait" ? null : basePrice + directionSign * atrValue * tpMultiplier;
  const tp2 = decision === "Wait" ? null : basePrice + directionSign * atrValue * tpMultiplier * 1.75;
  const sl = decision === "Wait" ? null : basePrice - directionSign * atrValue * (adxValue >= 24 ? 1.05 : 0.82);
  const risk = sl === null ? null : Math.abs(basePrice - sl);
  const rr = risk ? Math.abs((tp1! + tp2!) / 2 - basePrice) / risk : null;
  const backtest = calculateBacktest(candles, market.primary.real, symbol, timeframe, execLogs);
  const confidence = backtest.confidenceAllowed
    ? clamp(
        48 + Math.abs(diff) * 0.35 + Math.min(adxValue, 45) * 0.45 + Math.min(backtest.profitFactor || 0, 2.8) * 6,
        45,
        88,
      )
    : null;
  return {
    symbol,
    timeframe,
    basePrice,
    seedKey,
    imageHash,
    decision,
    reason,
    indicators,
    higherIndicators,
    lowerIndicators,
    trendStrength: trendStrengthLabel(indicators.adx),
    buyScore,
    sellScore,
    diff,
    hysteresis,
    economic,
    market,
    entryMin,
    entryMax,
    tp1,
    tp2,
    sl,
    rr,
    atrValue,
    tpMultiplier,
    momentumMultiplier: clamp(1 + Math.abs(indicators.momentum) * 0.45, 0.75, 1.45),
    backtest,
    confidence,
    realValidated: market.primary.real && backtest.confidenceAllowed,
    strategy: recommendedStrategy(timeframe, decision, indicators),
    bidAsk: computeBidAsk(basePrice, symbol, execLogs),
  };
}

export function generateDemoCandles(symbol: Symbol, timeframe: Timeframe, limit = 320): Candle[] {
  const rng = seededRandom(`demo|${symbol.id}|${timeframe.id}`);
  let price = symbol.base;
  const frameMs =
    timeframe.id === "15M"
      ? 900000
      : timeframe.id === "1H"
        ? 3600000
        : timeframe.id === "4H"
          ? 14400000
          : timeframe.id === "1D"
            ? 86400000
            : timeframe.id === "1W"
              ? 604800000
              : 2592000000;
  const start = Date.now() - frameMs * limit;
  const candles: Candle[] = [];
  for (let i = 0; i < limit; i += 1) {
    const cycle = Math.sin(i / 18) * symbol.volatility * 0.8;
    const drift = (rng() - 0.49) * symbol.volatility + cycle;
    const open = price;
    const close = Math.max(0.00001, open * (1 + drift));
    const spread = Math.max(Math.abs(close - open), open * symbol.volatility * (0.35 + rng()));
    const high = Math.max(open, close) + spread * (0.35 + rng());
    const low = Math.min(open, close) - spread * (0.35 + rng());
    candles.push({ time: start + frameMs * i, open, high, low, close, volume: Math.round(1000 + rng() * 5000) });
    price = close;
  }
  return candles;
}
