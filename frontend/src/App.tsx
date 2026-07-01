import { useEffect, useMemo, useRef, useState } from 'react'
import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  createChart,
  type CandlestickData,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import './App.css'

type IntervalValue = '1' | '5' | '15' | '60'

type CandlePayload = {
  time: number
  open: number
  high: number
  low: number
  close: number
  volume: number
  confirmed: boolean
  lastUpdatedAt?: string
}

type SnapshotPayload = {
  market: {
    exchange: string
    marketType: string
    symbol: string
    instrument: string
    interval: string
    intervalValue: IntervalValue
  }
  dataSource: {
    bootstrap: string
    live: string
  }
  lastUpdatedAt: string
  price: number | null
  candles: CandlePayload[]
}

type StatusPayload = {
  state: 'bootstrapping' | 'connecting' | 'connected' | 'reconnecting' | 'disconnected' | 'error'
  message: string
  source: string
  lastUpdatedAt: string
}

type TickerPayload = {
  price: number
  lastUpdatedAt: string
  source: string
}

type StreamMessage =
  | { type: 'snapshot'; payload: SnapshotPayload }
  | { type: 'candle'; payload: CandlePayload }
  | { type: 'ticker'; payload: TickerPayload }
  | { type: 'status'; payload: StatusPayload }
  | { type: 'error'; payload: { message: string } }

const intervalOptions: Array<{ value: IntervalValue; label: string }> = [
  { value: '1', label: '1分足' },
  { value: '5', label: '5分足' },
  { value: '15', label: '15分足' },
  { value: '60', label: '1時間足' },
]

const browserApiBaseUrl =
  window.location.port === '5173'
    ? 'http://localhost:8000'
    : `${window.location.protocol}//${window.location.host}`

const apiBaseUrl =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '') ??
  browserApiBaseUrl

function toWsUrl(interval: IntervalValue): string {
  const wsBase = apiBaseUrl.replace(/^http/, 'ws')
  return `${wsBase}/ws/market?interval=${interval}`
}

function toChartCandle(candle: CandlePayload): CandlestickData {
  return {
    time: Math.floor(candle.time / 1000) as UTCTimestamp,
    open: candle.open,
    high: candle.high,
    low: candle.low,
    close: candle.close,
  }
}

function formatPrice(value: number | null): string {
  if (value === null) {
    return '--'
  }

  return new Intl.NumberFormat('ja-JP', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(value)
}

function formatDateTime(value: string | null): string {
  if (!value) {
    return '--'
  }

  return new Intl.DateTimeFormat('ja-JP', {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour12: false,
  }).format(new Date(value))
}

function App() {
  const chartContainerRef = useRef<HTMLDivElement | null>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const seriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null)

  const [selectedInterval, setSelectedInterval] = useState<IntervalValue>('1')
  const [currentPrice, setCurrentPrice] = useState<number | null>(null)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null)
  const [connectionState, setConnectionState] = useState<StatusPayload['state']>('bootstrapping')
  const [statusMessage, setStatusMessage] = useState('ライブ接続を初期化しています。')
  const [marketLabel, setMarketLabel] = useState('BTC/USDT | Bybit USDT Perpetual')
  const [dataSourceLabel, setDataSourceLabel] = useState('Bybit REST via CCXT / Bybit Public WebSocket')
  const [snapshotLoaded, setSnapshotLoaded] = useState(false)

  const selectedIntervalLabel = useMemo(
    () => intervalOptions.find((option) => option.value === selectedInterval)?.label ?? '1分足',
    [selectedInterval],
  )

  useEffect(() => {
    if (!chartContainerRef.current) {
      return
    }

    const chart = createChart(chartContainerRef.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: '#101826' },
        textColor: '#d7e3f4',
      },
      grid: {
        vertLines: { color: 'rgba(124, 142, 168, 0.14)' },
        horzLines: { color: 'rgba(124, 142, 168, 0.14)' },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
      },
      rightPriceScale: {
        borderColor: 'rgba(124, 142, 168, 0.3)',
      },
      timeScale: {
        borderColor: 'rgba(124, 142, 168, 0.3)',
        timeVisible: true,
        secondsVisible: false,
      },
    })

    const series = chart.addSeries(CandlestickSeries, {
      upColor: '#16c784',
      downColor: '#ef5350',
      wickUpColor: '#16c784',
      wickDownColor: '#ef5350',
      borderVisible: false,
    })

    chartRef.current = chart
    seriesRef.current = series

    const resizeObserver = new ResizeObserver(() => {
      chart.timeScale().fitContent()
    })
    resizeObserver.observe(chartContainerRef.current)

    return () => {
      resizeObserver.disconnect()
      seriesRef.current = null
      chartRef.current = null
      chart.remove()
    }
  }, [])

  useEffect(() => {
    let manualClose = false

    setSnapshotLoaded(false)
    setCurrentPrice(null)
    setLastUpdatedAt(null)
    setConnectionState('bootstrapping')
    setStatusMessage('初期ローソク足を取得しています。')

    const socket = new WebSocket(toWsUrl(selectedInterval))

    socket.onmessage = (event) => {
      const message = JSON.parse(event.data) as StreamMessage

      switch (message.type) {
        case 'snapshot': {
          const candles = message.payload.candles.map(toChartCandle)
          seriesRef.current?.setData(candles)
          chartRef.current?.timeScale().fitContent()
          setCurrentPrice(message.payload.price)
          setLastUpdatedAt(message.payload.lastUpdatedAt)
          setMarketLabel(
            `${message.payload.market.symbol} | ${message.payload.market.exchange} ${message.payload.market.marketType}`,
          )
          setDataSourceLabel(
            `${message.payload.dataSource.bootstrap} / ${message.payload.dataSource.live}`,
          )
          setSnapshotLoaded(true)
          break
        }
        case 'candle':
          seriesRef.current?.update(toChartCandle(message.payload))
          setLastUpdatedAt(message.payload.lastUpdatedAt ?? new Date().toISOString())
          setCurrentPrice((previousPrice) => previousPrice ?? message.payload.close)
          break
        case 'ticker':
          setCurrentPrice(message.payload.price)
          setLastUpdatedAt(message.payload.lastUpdatedAt)
          break
        case 'status':
          setConnectionState(message.payload.state)
          setStatusMessage(message.payload.message)
          setLastUpdatedAt(message.payload.lastUpdatedAt)
          break
        case 'error':
          setConnectionState('error')
          setStatusMessage(message.payload.message)
          break
      }
    }

    socket.onerror = () => {
      setConnectionState('error')
      setStatusMessage('バックエンドとの通信でエラーが発生しました。')
    }

    socket.onclose = () => {
      if (!manualClose) {
        setConnectionState('disconnected')
        setStatusMessage('ライブ接続が切断されました。再接続を待っています。')
      }
    }

    return () => {
      manualClose = true
      socket.close()
    }
  }, [selectedInterval])

  const statusToneClass =
    connectionState === 'connected'
      ? 'status-pill status-pill--good'
      : connectionState === 'error' || connectionState === 'disconnected'
        ? 'status-pill status-pill--danger'
        : 'status-pill status-pill--warn'

  return (
    <div className="app-shell">
      <header className="hero-panel">
        <div className="hero-copy">
          <span className="hero-tag">Phase 1 / Bybit 実データ表示</span>
          <h1>BTC/USDT Perpetual ライブチャート監視</h1>
          <p>
            Bybit の実価格とローソク足を表示する意思決定支援用ダッシュボードです。将来価格の断定や投資助言は行わず、
            データの鮮度と取得元を常時可視化します。
          </p>
        </div>

        <aside className="warning-banner">
          <strong>重要:</strong> 本ツールは投資助言ではありません。投資判断と実資金投入は自己責任で行い、
          実運用前に十分なペーパートレード検証を行ってください。
        </aside>
      </header>

      <main className="dashboard">
        <section className="metric-grid">
          <article className="metric-card">
            <span className="metric-label">現在価格</span>
            <strong className="metric-value">${formatPrice(currentPrice)}</strong>
            <span className="metric-subtext">価格配信: Bybit Public WebSocket</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">接続状態</span>
            <strong className={statusToneClass}>{connectionState}</strong>
            <span className="metric-subtext">{statusMessage}</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">監視対象</span>
            <strong className="metric-value metric-value--compact">{marketLabel}</strong>
            <span className="metric-subtext">時間足: {selectedIntervalLabel}</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">最終更新</span>
            <strong className="metric-value metric-value--compact">{formatDateTime(lastUpdatedAt)}</strong>
            <span className="metric-subtext">取得元: {dataSourceLabel}</span>
          </article>
        </section>

        <section className="chart-card">
          <div className="chart-toolbar">
            <div>
              <h2>リアルタイム ローソク足</h2>
              <p>
                実データの表示に限定しています。価格や足の欠損が発生した場合はバックエンドが再接続し、
                初期足を再取得して補完します。
              </p>
            </div>

            <label className="interval-select">
              時間足
              <select
                value={selectedInterval}
                onChange={(event) => {
                  setSelectedInterval(event.target.value as IntervalValue)
                }}
              >
                {intervalOptions.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div ref={chartContainerRef} className="chart-container" />
          {!snapshotLoaded && <div className="chart-overlay">Bybit から初期データを取得しています...</div>}
        </section>

        <section className="notice-grid">
          <article className="notice-card">
            <h3>免責</h3>
            <p>本アプリの表示は意思決定支援用であり、売買の推奨や利益の保証を行うものではありません。</p>
          </article>
          <article className="notice-card">
            <h3>リスク</h3>
            <p>暗号資産と無期限先物は高ボラティリティです。レバレッジ利用時は清算リスクが高まります。</p>
          </article>
          <article className="notice-card">
            <h3>検証方針</h3>
            <p>実資金投入前に、今後実装するペーパートレード機能で十分な期間の検証を行ってください。</p>
          </article>
        </section>
      </main>
    </div>
  )
}

export default App
