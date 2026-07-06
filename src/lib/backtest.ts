import { calculateIndicators } from "./indicators";
import type { Candle, ExecutionCosts, Symbol, Timeframe, BacktestResult } from "./types";
import { numberOr } from "./utils";

function defaultExecutionCosts(symbol: Symbol): ExecutionCosts {
  const spread = symbol.base * symbol.volatility * 0.35;
  const slippage = spread * 0.3;
  const commission = symbol.group === "暗号通貨" ? symbol.base * 0.0004 : symbol.base * 0.00002;
  return { spread, slippage, commission };
}

export function resolveExecutionCosts(
  symbol: Symbol,
  execLogs: Array<{ spread: number; slippage: number }> | null | undefined,
): ExecutionCosts {
  const defaults = defaultExecutionCosts(symbol);
  if (!execLogs?.length) {
    return { ...defaults, source: "銘柄別デフォルト" };
  }
  let spreadSum = 0;
  let slipSum = 0;
  for (const log of execLogs) {
    spreadSum += numberOr(log.spread, 0);
    slipSum += numberOr(log.slippage, 0);
  }
  const avgSpread = spreadSum / execLogs.length;
  const avgSlip = slipSum / execLogs.length;
  return {
    spread: avgSpread > 0 ? avgSpread : defaults.spread,
    slippage: avgSlip > 0 ? avgSlip : defaults.slippage,
    commission: defaults.commission,
    source: "執行品質ログ平均",
  };
}

export function computeTpMultiplier(ind: ReturnType<typeof calculateIndicators>, timeframe: Timeframe): number {
  const adxValue = numberOr(ind.adx, 0);
  const trendMultiplier =
    adxValue >= 34 ? 1.85 : adxValue >= 24 ? 1.35 : adxValue >= 16 ? 0.95 : 0.65;
  const timeMultiplier =
    timeframe.id === "1M"
      ? 2.2
      : timeframe.id === "1W"
        ? 1.8
        : timeframe.id === "1D"
          ? 1.35
          : timeframe.id === "4H"
            ? 1.1
            : timeframe.id === "1H"
              ? 0.92
              : 0.72;
  const momentumMultiplier = Math.min(1.45, Math.max(0.75, 1 + Math.abs(ind.momentum) * 0.45));
  return Math.min(3.6, Math.max(0.55, trendMultiplier * timeMultiplier * momentumMultiplier));
}

function applyEntryFill(direction: string, rawPrice: number, costs: ExecutionCosts): number {
  const halfSpread = costs.spread / 2;
  if (direction === "Buy") return rawPrice + halfSpread + costs.slippage;
  return rawPrice - halfSpread - costs.slippage;
}

function applyExitFill(direction: string, rawPrice: number, costs: ExecutionCosts, isStop: boolean): number {
  const halfSpread = costs.spread / 2;
  const slip = isStop ? costs.slippage * 1.35 : costs.slippage;
  if (direction === "Buy") return rawPrice - halfSpread - slip;
  return rawPrice + halfSpread + slip;
}

function legPnl(direction: string, entryFill: number, exitFill: number, size: number): number {
  if (direction === "Buy") return size * (exitFill - entryFill);
  return size * (entryFill - exitFill);
}

function simulateBacktestTrade(
  candles: Candle[],
  signalIndex: number,
  direction: string,
  ind: ReturnType<typeof calculateIndicators>,
  timeframe: Timeframe,
  costs: ExecutionCosts,
): { pnl: number; exitIndex: number } | null {
  const atrValue = ind.atr;
  const adxValue = numberOr(ind.adx, 0);
  const tpMultiplier = computeTpMultiplier(ind, timeframe);
  const slDistance = atrValue * (adxValue >= 24 ? 1.05 : 0.82);
  const tp1Distance = atrValue * tpMultiplier;
  const tp2Distance = atrValue * tpMultiplier * 1.75;
  const entryBarIndex = signalIndex + 1;
  const entryBar = candles[entryBarIndex];
  if (!entryBar || !Number.isFinite(slDistance) || slDistance <= 0) return null;
  const rawEntry = entryBar.open;
  const entryFill = applyEntryFill(direction, rawEntry, costs);
  const rawStop = direction === "Buy" ? rawEntry - slDistance : rawEntry + slDistance;
  const rawTp1 = direction === "Buy" ? rawEntry + tp1Distance : rawEntry - tp1Distance;
  const rawTp2 = direction === "Buy" ? rawEntry + tp2Distance : rawEntry - tp2Distance;
  const maxBars = 24;
  let remaining = 1;
  let pnl = -costs.commission;
  let tp1Closed = false;
  let exitIndex = entryBarIndex;
  for (let j = entryBarIndex; j < Math.min(candles.length, entryBarIndex + maxBars); j += 1) {
    const bar = candles[j];
    exitIndex = j;
    const stopHit = direction === "Buy" ? bar.low <= rawStop : bar.high >= rawStop;
    const tp1Hit = direction === "Buy" ? bar.high >= rawTp1 : bar.low <= rawTp1;
    const tp2Hit = direction === "Buy" ? bar.high >= rawTp2 : bar.low <= rawTp2;
    if (stopHit && (tp1Hit || tp2Hit)) {
      pnl += legPnl(direction, entryFill, applyExitFill(direction, rawStop, costs, true), remaining);
      remaining = 0;
      break;
    }
    if (stopHit) {
      pnl += legPnl(direction, entryFill, applyExitFill(direction, rawStop, costs, true), remaining);
      remaining = 0;
      break;
    }
    if (!tp1Closed && tp1Hit) {
      pnl += legPnl(direction, entryFill, applyExitFill(direction, rawTp1, costs, false), 0.5);
      pnl -= costs.commission * 0.5;
      remaining = 0.5;
      tp1Closed = true;
    }
    if (tp2Hit && remaining > 0) {
      pnl += legPnl(direction, entryFill, applyExitFill(direction, rawTp2, costs, false), remaining);
      pnl -= costs.commission * remaining;
      remaining = 0;
      break;
    }
  }
  if (remaining > 0) {
    const exitBar = candles[Math.min(candles.length - 1, entryBarIndex + maxBars)];
    pnl += legPnl(direction, entryFill, applyExitFill(direction, exitBar.close, costs, false), remaining);
    pnl -= costs.commission * remaining;
    exitIndex = Math.min(candles.length - 1, entryBarIndex + maxBars);
  }
  return { pnl, exitIndex };
}

function emptyBacktest(status: string, costs: ExecutionCosts | null): BacktestResult {
  return {
    status,
    trades: 0,
    winRate: null,
    profitFactor: null,
    maxDrawdown: null,
    maxDrawdownPct: null,
    expectancy: null,
    grossProfit: null,
    grossLoss: null,
    avgWin: null,
    avgLoss: null,
    costs,
    confidenceAllowed: false,
  };
}

export function calculateBacktest(
  candles: Candle[],
  sourceReal: boolean,
  symbol: Symbol,
  timeframe: Timeframe,
  execLogs: Array<{ spread: number; slippage: number }> | null | undefined,
): BacktestResult {
  const costs = resolveExecutionCosts(symbol, execLogs);
  if (!sourceReal || candles.length < 120) {
    return emptyBacktest("未検証", costs);
  }
  const trades: number[] = [];
  let equity = 0;
  let peak = 0;
  let maxDrawdown = 0;
  let maxDrawdownPct = 0;
  let index = 80;
  while (index < candles.length - 26) {
    const slice = candles.slice(0, index + 1);
    const ind = calculateIndicators(slice);
    if (!Number.isFinite(ind.atr) || !Number.isFinite(ind.adx) || ind.adx < 18 || ind.direction === "Wait") {
      index += 1;
      continue;
    }
    const simulated = simulateBacktestTrade(candles, index, ind.direction, ind, timeframe, costs);
    if (!simulated) {
      index += 1;
      continue;
    }
    trades.push(simulated.pnl);
    equity += simulated.pnl;
    if (equity > peak) peak = equity;
    const drawdown = peak - equity;
    if (drawdown > maxDrawdown) maxDrawdown = drawdown;
    if (peak > 0 && drawdown / peak > maxDrawdownPct) maxDrawdownPct = drawdown / peak;
    index = Math.max(index + 1, simulated.exitIndex + 1);
  }
  if (!trades.length) {
    return emptyBacktest("検証不足", costs);
  }
  const wins = trades.filter((item) => item > 0);
  const losses = trades.filter((item) => item < 0);
  const grossProfit = wins.reduce((sum, item) => sum + item, 0);
  const grossLoss = Math.abs(losses.reduce((sum, item) => sum + item, 0));
  const totalPnl = trades.reduce((sum, item) => sum + item, 0);
  return {
    status: trades.length >= 20 ? "検証済み" : "検証不足",
    trades: trades.length,
    winRate: wins.length / trades.length,
    profitFactor: grossLoss === 0 ? null : grossProfit / grossLoss,
    maxDrawdown,
    maxDrawdownPct: peak > 0 ? maxDrawdownPct : null,
    expectancy: totalPnl / trades.length,
    grossProfit,
    grossLoss,
    avgWin: wins.length ? grossProfit / wins.length : null,
    avgLoss: losses.length ? grossLoss / losses.length : null,
    costs,
    confidenceAllowed: trades.length >= 20,
  };
}
