import { describe, expect, it } from "vitest";
import { buildAnalysis, generateDemoCandles, recommendedStrategy } from "./analysis";
import { calculateIndicators, rsi, sma } from "./indicators";
import { calculateBacktest } from "./backtest";
import { symbolById, timeframeById } from "./constants";
import { hashString, seededRandom } from "./utils";

describe("indicators", () => {
  it("computes RSI in valid range for trending data", () => {
    const values = Array.from({ length: 30 }, (_, i) => 100 + i);
    const result = rsi(values, 14);
    expect(result).toBeGreaterThan(70);
    expect(result).toBeLessThanOrEqual(100);
  });

  it("computes SMA correctly", () => {
    expect(sma([1, 2, 3, 4, 5], 5)).toBe(3);
  });

  it("returns direction from calculateIndicators", () => {
    const symbol = symbolById("XAUEUR");
    const tf = timeframeById("1H");
    const candles = generateDemoCandles(symbol, tf, 200);
    const ind = calculateIndicators(candles);
    expect(["Buy", "Sell", "Wait"]).toContain(ind.direction);
    expect(Number.isFinite(ind.atr)).toBe(true);
  });
});

describe("analysis determinism", () => {
  it("produces identical decisions for same seed inputs", () => {
    const symbol = symbolById("XAUEUR");
    const tf = timeframeById("1H");
    const candles = generateDemoCandles(symbol, tf, 200);
    const market = {
      primary: {
        candles,
        real: false,
        source: "test",
        detail: "",
        lastUpdatedAt: "",
        lastCandleAt: null,
        requestedSymbol: symbol.id,
        requestedTimeframe: tf.id,
      },
      higher: {
        candles,
        real: false,
        source: "test",
        detail: "",
        lastUpdatedAt: "",
        lastCandleAt: null,
        requestedSymbol: symbol.id,
        requestedTimeframe: "4H",
      },
      lower: {
        candles,
        real: false,
        source: "test",
        detail: "",
        lastUpdatedAt: "",
        lastCandleAt: null,
        requestedSymbol: symbol.id,
        requestedTimeframe: "15M",
      },
    };
    const economic = { active: false, source: "test" };
    const hash = "abc123";
    const a = buildAnalysis(symbol, tf, market, hash, economic, []);
    const b = buildAnalysis(symbol, tf, market, hash, economic, []);
    expect(a.decision).toBe(b.decision);
    expect(a.seedKey).toBe(b.seedKey);
    expect(a.buyScore).toBe(b.buyScore);
  });

  it("does not use live randomness in seeded helper", () => {
    const a = seededRandom("test-seed")();
    const b = seededRandom("test-seed")();
    expect(a).toBe(b);
  });
});

describe("backtest", () => {
  it("returns unverified status for mock data", () => {
    const symbol = symbolById("XAUEUR");
    const tf = timeframeById("1H");
    const candles = generateDemoCandles(symbol, tf, 200);
    const result = calculateBacktest(candles, false, symbol, tf, []);
    expect(result.status).toBe("未検証");
    expect(result.confidenceAllowed).toBe(false);
  });
});

describe("recommendedStrategy", () => {
  it("maps daily buy to 様子見から買い", () => {
    const tf = timeframeById("1D");
    const ind = { direction: "Buy" } as ReturnType<typeof calculateIndicators>;
    expect(recommendedStrategy(tf, "Buy", ind)).toContain("様子見から買い");
  });
});

describe("hashString", () => {
  it("is deterministic", () => {
    expect(hashString("XAUEUR|3500.00")).toBe(hashString("XAUEUR|3500.00"));
  });
});
