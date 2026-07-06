import type { Candle, Indicators, MacdValue, BollingerBands } from "./types";
import { clamp } from "./utils";

export function emaSeries(values: number[], period: number): number[] {
  const out: number[] = [];
  const multiplier = 2 / (period + 1);
  let ema = values[0];
  for (let i = 0; i < values.length; i += 1) {
    ema = i === 0 ? values[i] : values[i] * multiplier + ema * (1 - multiplier);
    out.push(ema);
  }
  return out;
}

export function sma(values: number[], period: number, index = values.length - 1): number {
  if (index + 1 < period) return NaN;
  let total = 0;
  for (let i = index - period + 1; i <= index; i += 1) total += values[i];
  return total / period;
}

export function rsi(values: number[], period = 14): number {
  if (values.length <= period) return NaN;
  let gains = 0;
  let losses = 0;
  for (let i = 1; i <= period; i += 1) {
    const delta = values[i] - values[i - 1];
    gains += Math.max(delta, 0);
    losses += Math.max(-delta, 0);
  }
  let avgGain = gains / period;
  let avgLoss = losses / period;
  for (let i = period + 1; i < values.length; i += 1) {
    const delta = values[i] - values[i - 1];
    avgGain = (avgGain * (period - 1) + Math.max(delta, 0)) / period;
    avgLoss = (avgLoss * (period - 1) + Math.max(-delta, 0)) / period;
  }
  if (avgLoss === 0) return 100;
  const rs = avgGain / avgLoss;
  return 100 - 100 / (1 + rs);
}

export function atr(candles: Candle[], period = 14): number {
  if (candles.length <= period) return NaN;
  const trs: number[] = [];
  for (let i = 1; i < candles.length; i += 1) {
    const prev = candles[i - 1].close;
    trs.push(
      Math.max(
        candles[i].high - candles[i].low,
        Math.abs(candles[i].high - prev),
        Math.abs(candles[i].low - prev),
      ),
    );
  }
  let value = trs.slice(0, period).reduce((sum, item) => sum + item, 0) / period;
  for (let i = period; i < trs.length; i += 1) value = (value * (period - 1) + trs[i]) / period;
  return value;
}

export function adx(candles: Candle[], period = 14): number {
  if (candles.length <= period * 2) return NaN;
  const trs: number[] = [];
  const plusDm: number[] = [];
  const minusDm: number[] = [];
  for (let i = 1; i < candles.length; i += 1) {
    const upMove = candles[i].high - candles[i - 1].high;
    const downMove = candles[i - 1].low - candles[i].low;
    plusDm.push(upMove > downMove && upMove > 0 ? upMove : 0);
    minusDm.push(downMove > upMove && downMove > 0 ? downMove : 0);
    trs.push(
      Math.max(
        candles[i].high - candles[i].low,
        Math.abs(candles[i].high - candles[i - 1].close),
        Math.abs(candles[i].low - candles[i - 1].close),
      ),
    );
  }
  let tr14 = trs.slice(0, period).reduce((sum, item) => sum + item, 0);
  let plus14 = plusDm.slice(0, period).reduce((sum, item) => sum + item, 0);
  let minus14 = minusDm.slice(0, period).reduce((sum, item) => sum + item, 0);
  const dxs: number[] = [];
  for (let i = period; i < trs.length; i += 1) {
    tr14 = tr14 - tr14 / period + trs[i];
    plus14 = plus14 - plus14 / period + plusDm[i];
    minus14 = minus14 - minus14 / period + minusDm[i];
    const plusDi = tr14 === 0 ? 0 : (100 * plus14) / tr14;
    const minusDi = tr14 === 0 ? 0 : (100 * minus14) / tr14;
    const dx = plusDi + minusDi === 0 ? 0 : (100 * Math.abs(plusDi - minusDi)) / (plusDi + minusDi);
    dxs.push(dx);
  }
  if (dxs.length < period) return NaN;
  let value = dxs.slice(0, period).reduce((sum, item) => sum + item, 0) / period;
  for (let i = period; i < dxs.length; i += 1) value = (value * (period - 1) + dxs[i]) / period;
  return value;
}

export function bollinger(values: number[], period = 20, deviation = 2): BollingerBands {
  const middle = sma(values, period);
  if (!Number.isFinite(middle)) return { upper: NaN, middle: NaN, lower: NaN, width: NaN };
  const slice = values.slice(values.length - period);
  const variance = slice.reduce((sum, item) => sum + (item - middle) ** 2, 0) / period;
  const sd = Math.sqrt(variance);
  return {
    upper: middle + deviation * sd,
    middle,
    lower: middle - deviation * sd,
    width: middle === 0 ? NaN : (deviation * sd * 2) / middle,
  };
}

export function macd(values: number[]): MacdValue {
  if (values.length < 35) return { line: NaN, signal: NaN, histogram: NaN };
  const fast = emaSeries(values, 12);
  const slow = emaSeries(values, 26);
  const lineSeries = values.map((_, index) => fast[index] - slow[index]);
  const signalSeries = emaSeries(lineSeries.slice(25), 9);
  const line = lineSeries[lineSeries.length - 1];
  const signal = signalSeries[signalSeries.length - 1];
  return { line, signal, histogram: line - signal };
}

export function calculateIndicators(candles: Candle[]): Indicators {
  const closes = candles.map((item) => item.close);
  const last = candles[candles.length - 1] ?? { close: NaN, high: NaN, low: NaN, open: NaN, time: 0, volume: 0 };
  const prev10 = closes[Math.max(0, closes.length - 11)] ?? last.close;
  const atr14 = atr(candles, 14);
  const bb = bollinger(closes, 20, 2);
  const macdValue = macd(closes);
  const sma20 = sma(closes, 20);
  const sma50 = sma(closes, 50);
  const sma200 = sma(closes, 200);
  const adx14 = adx(candles, 14);
  const maSlope = Number.isFinite(sma50)
    ? (sma50 - sma(closes, 50, closes.length - 8)) / Math.max(atr14 || 1, 0.000001)
    : 0;
  const momentum =
    Number.isFinite(atr14) && atr14 > 0 ? clamp((last.close - prev10) / (atr14 * 4), -1, 1) : 0;
  const trendBias =
    (Number.isFinite(sma20) && last.close > sma20 ? 0.24 : -0.24) +
    (Number.isFinite(sma50) && last.close > sma50 ? 0.24 : -0.24) +
    (Number.isFinite(sma200) && last.close > sma200 ? 0.18 : -0.18) +
    (Number.isFinite(macdValue.histogram)
      ? clamp(macdValue.histogram / Math.max(atr14 || 1, 0.000001), -0.2, 0.2)
      : 0) +
    clamp(maSlope, -0.14, 0.14) +
    momentum * 0.2;
  return {
    close: last.close,
    rsi: rsi(closes, 14),
    macd: macdValue,
    sma20,
    sma50,
    sma200,
    adx: adx14,
    atr: atr14,
    bb,
    momentum,
    directionScore: clamp(trendBias, -1, 1),
    direction: trendBias > 0.16 ? "Buy" : trendBias < -0.16 ? "Sell" : "Wait",
  };
}

export function trendStrengthLabel(value: number): string {
  if (!Number.isFinite(value)) return "未計算";
  if (value < 16) return "低い/レンジ";
  if (value < 24) return "弱い";
  if (value < 34) return "十分";
  return "強い";
}
