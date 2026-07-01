import {
  CandlestickSeries,
  ColorType,
  createChart,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp
} from "lightweight-charts";
import { FormEvent, useEffect, useMemo, useRef, useState } from "react";

import { Candle, MarketSnapshot, StreamMessage, TIMEFRAMES, Timeframe } from "./types";

const DEFAULT_SYMBOL = "BTC/USDT";
const DEFAULT_TIMEFRAME: Timeframe = "1m";
const MAX_VISIBLE_CANDLES = 500;

type ConnectionState = "idle" | "connecting" | "connected" | "reconnecting" | "error";

function toChartData(candle: Candle): CandlestickData {
  return {
    time: candle.time as UTCTimestamp,
    open: candle.open,
    high: candle.high,
    low: candle.low,
    close: candle.close
  };
}

function upsertCandle(candles: Candle[], next: Candle): Candle[] {
  const existingIndex = candles.findIndex((candle) => candle.time === next.time);
  if (existingIndex >= 0) {
    const copy = candles.slice();
    copy[existingIndex] = next;
    return copy.slice(-MAX_VISIBLE_CANDLES);
  }
  return [...candles, next].sort((a, b) => a.time - b.time).slice(-MAX_VISIBLE_CANDLES);
}

function formatDateTime(value: string | null): string {
  if (!value) {
    return "--";
  }
  return new Intl.DateTimeFormat("ja-JP", {
    dateStyle: "medium",
    timeStyle: "medium"
  }).format(new Date(value));
}

function buildWebSocketUrl(symbol: string, timeframe: Timeframe): string {
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const params = new URLSearchParams({ symbol, timeframe });
  return `${protocol}://${window.location.host}/ws/candles?${params.toString()}`;
}

export default function App() {
  const chartContainerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const seriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);

  const [symbol, setSymbol] = useState(DEFAULT_SYMBOL);
  const [draftSymbol, setDraftSymbol] = useState(DEFAULT_SYMBOL);
  const [timeframe, setTimeframe] = useState<Timeframe>(DEFAULT_TIMEFRAME);
  const [candles, setCandles] = useState<Candle[]>([]);
  const [connectionState, setConnectionState] = useState<ConnectionState>("idle");
  const [source, setSource] = useState("Binance Spot market-data API / WebSocket");
  const [lastUpdate, setLastUpdate] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const latestCandle = candles.at(-1);
  const latestPrice = latestCandle?.close;
  const chartData = useMemo(() => candles.map(toChartData), [candles]);

  useEffect(() => {
    if (!chartContainerRef.current) {
      return;
    }

    const chart = createChart(chartContainerRef.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#0b1120" },
        textColor: "#cbd5e1"
      },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" }
      },
      rightPriceScale: {
        borderColor: "#334155"
      },
      timeScale: {
        borderColor: "#334155",
        timeVisible: true,
        secondsVisible: false
      },
      crosshair: {
        mode: 1
      }
    });

    const series = chart.addSeries(CandlestickSeries, {
      upColor: "#22c55e",
      borderUpColor: "#22c55e",
      wickUpColor: "#22c55e",
      downColor: "#ef4444",
      borderDownColor: "#ef4444",
      wickDownColor: "#ef4444"
    });

    chartRef.current = chart;
    seriesRef.current = series;

    return () => {
      chart.remove();
      chartRef.current = null;
      seriesRef.current = null;
    };
  }, []);

  useEffect(() => {
    seriesRef.current?.setData(chartData);
    chartRef.current?.timeScale().fitContent();
  }, [chartData]);

  useEffect(() => {
    let active = true;
    let websocket: WebSocket | null = null;
    let reconnectTimer: number | undefined;

    async function loadSnapshot() {
      setConnectionState("connecting");
      setError(null);

      try {
        const params = new URLSearchParams({ symbol, timeframe, limit: "240" });
        const response = await fetch(`/api/candles?${params.toString()}`);
        if (!response.ok) {
          const body = await response.json().catch(() => null);
          throw new Error(body?.detail ?? `HTTP ${response.status}`);
        }
        const snapshot = (await response.json()) as MarketSnapshot;
        if (!active) {
          return;
        }
        setCandles(snapshot.candles);
        setSource(snapshot.source);
        setLastUpdate(snapshot.last_update);
      } catch (fetchError) {
        if (!active) {
          return;
        }
        setError(fetchError instanceof Error ? fetchError.message : "初期ローソク足の取得に失敗しました。");
        setConnectionState("error");
      }
    }

    function connect() {
      websocket = new WebSocket(buildWebSocketUrl(symbol, timeframe));

      websocket.onopen = () => {
        if (active) {
          setConnectionState("connecting");
        }
      };

      websocket.onmessage = (event) => {
        const message = JSON.parse(event.data) as StreamMessage;
        if (!active) {
          return;
        }

        if (message.type === "snapshot") {
          setCandles(message.data.candles);
          setSource(message.data.source);
          setLastUpdate(message.data.last_update);
          setError(null);
          return;
        }

        if (message.type === "candle") {
          setCandles((current) => upsertCandle(current, message.data));
          setLastUpdate(new Date().toISOString());
          setError(null);
          return;
        }

        if (message.type === "status") {
          setConnectionState(message.data.status);
          setSource(message.data.source);
          setLastUpdate(message.data.last_update);
          return;
        }

        if (message.type === "error") {
          setError(message.message);
          setConnectionState("error");
        }
      };

      websocket.onerror = () => {
        if (active) {
          setConnectionState("error");
          setError("WebSocket接続でエラーが発生しました。取引所またはネットワーク状態を確認してください。");
        }
      };

      websocket.onclose = () => {
        if (!active) {
          return;
        }
        setConnectionState("reconnecting");
        reconnectTimer = window.setTimeout(connect, 3000);
      };
    }

    void loadSnapshot();
    connect();

    return () => {
      active = false;
      if (reconnectTimer) {
        window.clearTimeout(reconnectTimer);
      }
      websocket?.close();
    };
  }, [symbol, timeframe]);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSymbol(draftSymbol.trim() || DEFAULT_SYMBOL);
    setCandles([]);
  }

  return (
    <main className="app-shell">
      <section className="risk-banner">
        <strong>重要:</strong> 本ツールは投資助言ではありません。表示する価格は取引所API由来の実データのみを使用し、投資判断は自己責任で行ってください。
        実資金投入前にペーパートレード検証を行う前提のアプリです。
      </section>

      <header className="hero">
        <div>
          <p className="eyebrow">Phase 1 / Real-time Market Data</p>
          <h1>仮想通貨リアルタイムチャート</h1>
          <p>
            Binance Spotのmarket-data APIとWebSocketから取得したローソク足を表示します。
            Buy/Sellシグナル、TP/SL、AI判断はPhase 1では無効です。
          </p>
        </div>
        <div className={`status-pill ${connectionState}`}>
          <span />
          {connectionState === "connected"
            ? "接続中"
            : connectionState === "connecting"
              ? "接続準備中"
              : connectionState === "reconnecting"
                ? "再接続中"
                : connectionState === "error"
                  ? "エラー"
                  : "待機中"}
        </div>
      </header>

      <section className="controls-panel">
        <form className="controls" onSubmit={handleSubmit}>
          <label>
            銘柄
            <input
              value={draftSymbol}
              onChange={(event) => setDraftSymbol(event.target.value)}
              placeholder="BTC/USDT"
              spellCheck={false}
            />
          </label>
          <label>
            時間足
            <select value={timeframe} onChange={(event) => setTimeframe(event.target.value as Timeframe)}>
              {TIMEFRAMES.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">表示を更新</button>
        </form>
      </section>

      <section className="metrics-grid">
        <article className="metric-card">
          <span>現在価格</span>
          <strong>{latestPrice ? latestPrice.toLocaleString(undefined, { maximumFractionDigits: 8 }) : "--"}</strong>
          <small>{symbol}</small>
        </article>
        <article className="metric-card">
          <span>取得元</span>
          <strong>{source}</strong>
          <small>ダミーデータは使用しません</small>
        </article>
        <article className="metric-card">
          <span>最終更新</span>
          <strong>{formatDateTime(lastUpdate)}</strong>
          <small>{latestCandle?.closed ? "確定足" : "未確定足を更新中"}</small>
        </article>
      </section>

      {error ? <div className="error-box">{error}</div> : null}

      <section className="chart-card">
        <div className="chart-header">
          <div>
            <h2>{symbol} ローソク足</h2>
            <p>{timeframe} / Binance Spot</p>
          </div>
          <span>{candles.length} candles</span>
        </div>
        <div ref={chartContainerRef} className="chart-container" />
      </section>

      <section className="phase-note">
        <h2>Phase 1の範囲</h2>
        <ul>
          <li>1取引所（Binance Spot）・1銘柄ずつの実価格とローソク足を表示します。</li>
          <li>接続断時はバックエンドとブラウザ側で再接続を試み、再接続後に直近ローソク足を再取得します。</li>
          <li>売買判断、確信度、エントリー、TP/SLはPhase 4以降まで表示しません。</li>
          <li>検証フェーズ（バックテスト・ペーパートレード）を経ない実運用を推奨するUIは作りません。</li>
        </ul>
      </section>
    </main>
  );
}
