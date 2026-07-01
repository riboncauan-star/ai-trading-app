import { useEffect, useMemo, useState } from "react";

import { buildKlineWebSocketUrl, fetchCandles, fetchConfig } from "./api";
import { CandlestickChart } from "./CandlestickChart";
import type { AppConfig, Candle, StreamMessage } from "./types";

const riskNotices = [
  "本アプリの表示は投資助言ではありません。",
  "仮想通貨は高ボラティリティであり、分析は損失防止を保証しません。",
  "実資金投入前に、十分な期間のペーパートレード検証が必要です。"
];

export default function App() {
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [symbol, setSymbol] = useState("BTC/USDT");
  const [timeframe, setTimeframe] = useState("1m");
  const [candles, setCandles] = useState<Candle[]>([]);
  const [latestCandle, setLatestCandle] = useState<Candle | null>(null);
  const [status, setStatus] = useState("初期化中");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let ignore = false;

    fetchConfig()
      .then((nextConfig) => {
        if (ignore) {
          return;
        }
        setConfig(nextConfig);
        setSymbol(nextConfig.defaultSymbol);
        setTimeframe(nextConfig.defaultTimeframe);
      })
      .catch((nextError: Error) => {
        if (!ignore) {
          setError(nextError.message);
          setStatus("設定取得に失敗");
        }
      });

    return () => {
      ignore = true;
    };
  }, []);

  useEffect(() => {
    if (!config) {
      return;
    }

    let websocket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let cancelled = false;
    let reconnectDelay = 1000;

    async function loadAndConnect() {
      setError(null);
      setStatus("実データを取得中");
      setLatestCandle(null);

      try {
        const initialCandles = await fetchCandles(symbol, timeframe);
        if (cancelled) {
          return;
        }
        setCandles(initialCandles);
        setLatestCandle(initialCandles.at(-1) ?? null);
      } catch (nextError) {
        if (!cancelled) {
          setError(nextError instanceof Error ? nextError.message : "ローソク足の取得に失敗しました");
          setStatus("REST取得エラー");
        }
        return;
      }

      connectWebSocket();
    }

    function connectWebSocket() {
      if (cancelled) {
        return;
      }

      setStatus("WebSocket接続中");
      websocket = new WebSocket(buildKlineWebSocketUrl(symbol, timeframe));

      websocket.onopen = () => {
        reconnectDelay = 1000;
        setStatus("WebSocket接続済み");
      };

      websocket.onmessage = (event) => {
        const message = JSON.parse(event.data) as StreamMessage;

        if (message.type === "status") {
          setStatus(message.data.message);
          return;
        }

        if (message.type === "error") {
          setError(message.data.message);
          setStatus("WebSocketエラー");
          return;
        }

        if (message.type === "candle") {
          setLatestCandle(message.data);
          setCandles((current) => mergeCandle(current, message.data));
          setStatus(message.data.is_closed ? "確定足を受信" : "リアルタイム更新中");
        }
      };

      websocket.onerror = () => {
        setStatus("WebSocketエラー");
      };

      websocket.onclose = () => {
        if (cancelled) {
          return;
        }
        setStatus("再接続待機中");
        reconnectTimer = window.setTimeout(() => {
          reconnectDelay = Math.min(reconnectDelay * 2, 30000);
          connectWebSocket();
        }, reconnectDelay);
      };
    }

    loadAndConnect();

    return () => {
      cancelled = true;
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
      }
      websocket?.close();
    };
  }, [config, symbol, timeframe]);

  const lastUpdated = useMemo(() => {
    if (!latestCandle) {
      return "未取得";
    }
    return new Intl.DateTimeFormat("ja-JP", {
      dateStyle: "short",
      timeStyle: "medium"
    }).format(new Date(latestCandle.received_at));
  }, [latestCandle]);

  const latestPrice = latestCandle ? latestCandle.close.toLocaleString("en-US") : "-";

  return (
    <main className="app-shell">
      <section className="hero">
        <div>
          <p className="eyebrow">Phase 1 / Real-time exchange data</p>
          <h1>仮想通貨リアルタイムチャート</h1>
          <p className="lead">
            Binance.US Spotの公開APIから取得した実価格ローソク足をWebSocketで表示します。
            現段階では売買判断、TP/SL、AI分析は提供しません。
          </p>
        </div>
        <div className="phase-card">
          <span>現在の実装範囲</span>
          <strong>{config?.phase ?? "Phase 1"}</strong>
        </div>
      </section>

      <section className="notice">
        {riskNotices.map((notice) => (
          <p key={notice}>{notice}</p>
        ))}
      </section>

      <section className="controls">
        <label>
          取引所
          <select value={config?.exchangeLabel ?? "Binance.US Spot"} disabled>
            <option>{config?.exchangeLabel ?? "Binance.US Spot"}</option>
          </select>
        </label>
        <label>
          銘柄
          <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
            {(config?.symbols ?? [symbol]).map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
        <label>
          時間足
          <select value={timeframe} onChange={(event) => setTimeframe(event.target.value)}>
            {(config?.timeframes ?? [timeframe]).map((item) => (
              <option key={item} value={item}>
                {item}
              </option>
            ))}
          </select>
        </label>
      </section>

      <section className="status-grid">
        <Metric label="最新価格" value={latestPrice} />
        <Metric label="データ取得元" value={latestCandle?.source ?? config?.exchangeLabel ?? "-"} />
        <Metric label="最終更新" value={lastUpdated} />
        <Metric label="接続状態" value={status} />
      </section>

      {error ? <div className="error-banner">{error}</div> : null}

      <section className="chart-card">
        <div className="chart-header">
          <div>
            <h2>
              {symbol} / {timeframe}
            </h2>
            <p>実データのみを表示。欠損時やAPI障害時は価格を補完生成しません。</p>
          </div>
          <span className={latestCandle?.is_closed ? "badge closed" : "badge live"}>
            {latestCandle?.is_closed ? "確定足" : "更新中"}
          </span>
        </div>
        <CandlestickChart candles={candles} latestCandle={latestCandle} />
      </section>

      <section className="locked-phase">
        <h2>以降のフェーズは未実装</h2>
        <p>
          RSI/MACD、Funding/OI、統合判断、TP/SL、バックテスト、ペーパートレードは
          Phase 1完了後に順次追加します。シグナルは参考スコアとして扱い、断定表現は行いません。
        </p>
      </section>
    </main>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function mergeCandle(candles: Candle[], nextCandle: Candle): Candle[] {
  const index = candles.findIndex((candle) => candle.time === nextCandle.time);
  if (index === -1) {
    return [...candles.slice(-239), nextCandle];
  }

  const nextCandles = [...candles];
  nextCandles[index] = nextCandle;
  return nextCandles;
}

