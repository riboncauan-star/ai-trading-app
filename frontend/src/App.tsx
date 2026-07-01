import { useEffect, useMemo, useRef, useState } from 'react'
import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineSeries,
  createChart,
  type CandlestickData,
  type HistogramData,
  type IChartApi,
  type ISeriesApi,
  type LineData,
  type UTCTimestamp,
} from 'lightweight-charts'
import './App.css'

type IntervalValue = '1' | '5' | '15' | '60'

type LinePoint = {
  time: number
  value: number
}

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

type IndicatorStatusPayload = {
  status: 'ready' | 'insufficient_history'
  message: string
  value: number | null
  time: number | null
  requiredCandles: number
  availableCandles: number
}

type MacdStatusPayload = {
  status: 'ready' | 'insufficient_history'
  message: string
  macdLine: number | null
  signalLine: number | null
  histogram: number | null
  time: number | null
  requiredCandles: number
  availableCandles: number
}

type TechnicalIndicatorsPayload = {
  computedAt: string
  source: string
  candleCount: number
  config: {
    smaPeriod: number
    emaPeriod: number
    rsiPeriod: number
    macdFastPeriod: number
    macdSlowPeriod: number
    macdSignalPeriod: number
  }
  series: {
    sma: LinePoint[]
    ema: LinePoint[]
    rsi: LinePoint[]
    macdLine: LinePoint[]
    macdSignal: LinePoint[]
    macdHistogram: LinePoint[]
  }
  latest: {
    sma: IndicatorStatusPayload
    ema: IndicatorStatusPayload
    rsi: IndicatorStatusPayload
    macd: MacdStatusPayload
  }
}

type DerivativesMetricsPayload = {
  fundingRate: number | null
  openInterest: number | null
  nextFundingTime: string | null
  source: string
  lastUpdatedAt: string | null
  status: 'ready' | 'waiting_for_stream'
  message: string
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
  technicalIndicators: TechnicalIndicatorsPayload
  derivativesMetrics: DerivativesMetricsPayload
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

type CandleMessagePayload = {
  candle: CandlePayload
  technicalIndicators: TechnicalIndicatorsPayload
}

type StreamMessage =
  | { type: 'snapshot'; payload: SnapshotPayload }
  | { type: 'candle'; payload: CandleMessagePayload }
  | { type: 'ticker'; payload: TickerPayload }
  | { type: 'derivativesMetrics'; payload: DerivativesMetricsPayload }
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

function toWsUrl(interval: IntervalValue, smaPeriod: number, emaPeriod: number): string {
  const wsBase = apiBaseUrl.replace(/^http/, 'ws')
  return `${wsBase}/ws/market?interval=${interval}&smaPeriod=${smaPeriod}&emaPeriod=${emaPeriod}`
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

function toLineSeriesData(points: LinePoint[]): LineData[] {
  return points.map((point) => ({
    time: Math.floor(point.time / 1000) as UTCTimestamp,
    value: point.value,
  }))
}

function toHistogramSeriesData(points: LinePoint[]): HistogramData[] {
  return points.map((point) => ({
    time: Math.floor(point.time / 1000) as UTCTimestamp,
    value: point.value,
    color: point.value >= 0 ? 'rgba(34, 197, 94, 0.85)' : 'rgba(239, 83, 80, 0.85)',
  }))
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

function formatNumber(value: number | null, maximumFractionDigits = 2): string {
  if (value === null) {
    return '--'
  }

  return new Intl.NumberFormat('ja-JP', {
    minimumFractionDigits: 0,
    maximumFractionDigits,
  }).format(value)
}

function formatFundingRate(value: number | null): string {
  if (value === null) {
    return '--'
  }

  return `${(value * 100).toFixed(4)}%`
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

function createStyledChart(container: HTMLDivElement, height: number): IChartApi {
  return createChart(container, {
    autoSize: true,
    height,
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
}

function App() {
  const chartContainerRef = useRef<HTMLDivElement | null>(null)
  const rsiChartContainerRef = useRef<HTMLDivElement | null>(null)
  const macdChartContainerRef = useRef<HTMLDivElement | null>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const rsiChartRef = useRef<IChartApi | null>(null)
  const macdChartRef = useRef<IChartApi | null>(null)
  const candleSeriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const smaSeriesRef = useRef<ISeriesApi<'Line'> | null>(null)
  const emaSeriesRef = useRef<ISeriesApi<'Line'> | null>(null)
  const rsiSeriesRef = useRef<ISeriesApi<'Line'> | null>(null)
  const macdLineSeriesRef = useRef<ISeriesApi<'Line'> | null>(null)
  const macdSignalSeriesRef = useRef<ISeriesApi<'Line'> | null>(null)
  const macdHistogramSeriesRef = useRef<ISeriesApi<'Histogram'> | null>(null)

  const [selectedInterval, setSelectedInterval] = useState<IntervalValue>('1')
  const [appliedSmaPeriod, setAppliedSmaPeriod] = useState(20)
  const [appliedEmaPeriod, setAppliedEmaPeriod] = useState(50)
  const [draftSmaPeriod, setDraftSmaPeriod] = useState('20')
  const [draftEmaPeriod, setDraftEmaPeriod] = useState('50')
  const [movingAverageBounds, setMovingAverageBounds] = useState({ min: 2, max: 200 })
  const [currentPrice, setCurrentPrice] = useState<number | null>(null)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null)
  const [connectionState, setConnectionState] = useState<StatusPayload['state']>('bootstrapping')
  const [statusMessage, setStatusMessage] = useState('ライブ接続を初期化しています。')
  const [marketLabel, setMarketLabel] = useState('BTC/USDT | Bybit USDT Perpetual')
  const [dataSourceLabel, setDataSourceLabel] = useState('Bybit REST via CCXT / Bybit Public WebSocket')
  const [snapshotLoaded, setSnapshotLoaded] = useState(false)
  const [technicalIndicators, setTechnicalIndicators] = useState<TechnicalIndicatorsPayload | null>(null)
  const [derivativesMetrics, setDerivativesMetrics] = useState<DerivativesMetricsPayload | null>(null)
  const [phaseLabel, setPhaseLabel] = useState('Phase 2')

  const selectedIntervalLabel = useMemo(
    () => intervalOptions.find((option) => option.value === selectedInterval)?.label ?? '1分足',
    [selectedInterval],
  )

  const controlsError = useMemo(() => {
    const smaValue = Number(draftSmaPeriod)
    const emaValue = Number(draftEmaPeriod)

    if (!Number.isInteger(smaValue) || !Number.isInteger(emaValue)) {
      return 'SMA / EMA の期間は整数で入力してください。'
    }

    if (smaValue < movingAverageBounds.min || smaValue > movingAverageBounds.max) {
      return `SMA は ${movingAverageBounds.min}〜${movingAverageBounds.max} の範囲で設定してください。`
    }

    if (emaValue < movingAverageBounds.min || emaValue > movingAverageBounds.max) {
      return `EMA は ${movingAverageBounds.min}〜${movingAverageBounds.max} の範囲で設定してください。`
    }

    return null
  }, [draftEmaPeriod, draftSmaPeriod, movingAverageBounds.max, movingAverageBounds.min])

  useEffect(() => {
    const chartContainer = chartContainerRef.current
    const rsiContainer = rsiChartContainerRef.current
    const macdContainer = macdChartContainerRef.current

    if (!chartContainer || !rsiContainer || !macdContainer) {
      return
    }

    const chart = createStyledChart(chartContainer, 520)
    const rsiChart = createStyledChart(rsiContainer, 220)
    const macdChart = createStyledChart(macdContainer, 260)

    const candleSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#16c784',
      downColor: '#ef5350',
      wickUpColor: '#16c784',
      wickDownColor: '#ef5350',
      borderVisible: false,
    })
    const smaSeries = chart.addSeries(LineSeries, {
      color: '#f5a623',
      lineWidth: 2,
      title: 'SMA',
    })
    const emaSeries = chart.addSeries(LineSeries, {
      color: '#5eead4',
      lineWidth: 2,
      title: 'EMA',
    })
    const rsiSeries = rsiChart.addSeries(LineSeries, {
      color: '#c084fc',
      lineWidth: 2,
      title: 'RSI',
    })
    const macdLineSeries = macdChart.addSeries(LineSeries, {
      color: '#60a5fa',
      lineWidth: 2,
      title: 'MACD',
    })
    const macdSignalSeries = macdChart.addSeries(LineSeries, {
      color: '#f59e0b',
      lineWidth: 2,
      title: 'Signal',
    })
    const macdHistogramSeries = macdChart.addSeries(HistogramSeries, {
      priceFormat: {
        type: 'price',
        precision: 4,
        minMove: 0.0001,
      },
      base: 0,
    })

    chartRef.current = chart
    rsiChartRef.current = rsiChart
    macdChartRef.current = macdChart
    candleSeriesRef.current = candleSeries
    smaSeriesRef.current = smaSeries
    emaSeriesRef.current = emaSeries
    rsiSeriesRef.current = rsiSeries
    macdLineSeriesRef.current = macdLineSeries
    macdSignalSeriesRef.current = macdSignalSeries
    macdHistogramSeriesRef.current = macdHistogramSeries

    return () => {
      candleSeriesRef.current = null
      smaSeriesRef.current = null
      emaSeriesRef.current = null
      rsiSeriesRef.current = null
      macdLineSeriesRef.current = null
      macdSignalSeriesRef.current = null
      macdHistogramSeriesRef.current = null
      chartRef.current = null
      rsiChartRef.current = null
      macdChartRef.current = null
      chart.remove()
      rsiChart.remove()
      macdChart.remove()
    }
  }, [])

  useEffect(() => {
    let isMounted = true

    async function loadConfig(): Promise<void> {
      try {
        const response = await fetch(`${apiBaseUrl}/api/config`)
        if (!response.ok) {
          return
        }

        const payload = (await response.json()) as {
          indicatorDefaults?: { smaPeriod?: number; emaPeriod?: number }
          indicatorBounds?: { movingAverageMin?: number; movingAverageMax?: number }
          phase?: string
        }

        if (!isMounted) {
          return
        }

        if (payload.indicatorDefaults?.smaPeriod && payload.indicatorDefaults?.emaPeriod) {
          setAppliedSmaPeriod(payload.indicatorDefaults.smaPeriod)
          setAppliedEmaPeriod(payload.indicatorDefaults.emaPeriod)
          setDraftSmaPeriod(String(payload.indicatorDefaults.smaPeriod))
          setDraftEmaPeriod(String(payload.indicatorDefaults.emaPeriod))
        }

        if (payload.indicatorBounds?.movingAverageMin && payload.indicatorBounds?.movingAverageMax) {
          setMovingAverageBounds({
            min: payload.indicatorBounds.movingAverageMin,
            max: payload.indicatorBounds.movingAverageMax,
          })
        }

        if (payload.phase) {
          setPhaseLabel(payload.phase.replace('-', ' ').toUpperCase())
        }
      } catch {
        // Fail silently; the websocket stream remains the source of truth.
      }
    }

    void loadConfig()

    return () => {
      isMounted = false
    }
  }, [])

  useEffect(() => {
    let manualClose = false

    setSnapshotLoaded(false)
    setCurrentPrice(null)
    setLastUpdatedAt(null)
    setConnectionState('bootstrapping')
    setStatusMessage('初期ローソク足を取得しています。')
    setTechnicalIndicators(null)
    setDerivativesMetrics(null)

    const socket = new WebSocket(toWsUrl(selectedInterval, appliedSmaPeriod, appliedEmaPeriod))

    socket.onmessage = (event) => {
      const message = JSON.parse(event.data) as StreamMessage

      switch (message.type) {
        case 'snapshot': {
          const candles = message.payload.candles.map(toChartCandle)
          candleSeriesRef.current?.setData(candles)
          smaSeriesRef.current?.setData(toLineSeriesData(message.payload.technicalIndicators.series.sma))
          emaSeriesRef.current?.setData(toLineSeriesData(message.payload.technicalIndicators.series.ema))
          rsiSeriesRef.current?.setData(toLineSeriesData(message.payload.technicalIndicators.series.rsi))
          macdLineSeriesRef.current?.setData(
            toLineSeriesData(message.payload.technicalIndicators.series.macdLine),
          )
          macdSignalSeriesRef.current?.setData(
            toLineSeriesData(message.payload.technicalIndicators.series.macdSignal),
          )
          macdHistogramSeriesRef.current?.setData(
            toHistogramSeriesData(message.payload.technicalIndicators.series.macdHistogram),
          )
          chartRef.current?.timeScale().fitContent()
          rsiChartRef.current?.timeScale().fitContent()
          macdChartRef.current?.timeScale().fitContent()
          setCurrentPrice(message.payload.price)
          setLastUpdatedAt(message.payload.lastUpdatedAt)
          setMarketLabel(
            `${message.payload.market.symbol} | ${message.payload.market.exchange} ${message.payload.market.marketType}`,
          )
          setDataSourceLabel(
            `${message.payload.dataSource.bootstrap} / ${message.payload.dataSource.live}`,
          )
          setTechnicalIndicators(message.payload.technicalIndicators)
          setDerivativesMetrics(message.payload.derivativesMetrics)
          setSnapshotLoaded(true)
          break
        }
        case 'candle':
          candleSeriesRef.current?.update(toChartCandle(message.payload.candle))
          if (message.payload.technicalIndicators.series.sma[0]) {
            smaSeriesRef.current?.update(
              toLineSeriesData(message.payload.technicalIndicators.series.sma)[0]!,
            )
          }
          if (message.payload.technicalIndicators.series.ema[0]) {
            emaSeriesRef.current?.update(
              toLineSeriesData(message.payload.technicalIndicators.series.ema)[0]!,
            )
          }
          if (message.payload.technicalIndicators.series.rsi[0]) {
            rsiSeriesRef.current?.update(
              toLineSeriesData(message.payload.technicalIndicators.series.rsi)[0]!,
            )
          }
          if (message.payload.technicalIndicators.series.macdLine[0]) {
            macdLineSeriesRef.current?.update(
              toLineSeriesData(message.payload.technicalIndicators.series.macdLine)[0]!,
            )
          }
          if (message.payload.technicalIndicators.series.macdSignal[0]) {
            macdSignalSeriesRef.current?.update(
              toLineSeriesData(message.payload.technicalIndicators.series.macdSignal)[0]!,
            )
          }
          if (message.payload.technicalIndicators.series.macdHistogram[0]) {
            macdHistogramSeriesRef.current?.update(
              toHistogramSeriesData(message.payload.technicalIndicators.series.macdHistogram)[0]!,
            )
          }
          setTechnicalIndicators(message.payload.technicalIndicators)
          setLastUpdatedAt(message.payload.candle.lastUpdatedAt ?? new Date().toISOString())
          setCurrentPrice((previousPrice) => previousPrice ?? message.payload.candle.close)
          break
        case 'ticker':
          setCurrentPrice(message.payload.price)
          setLastUpdatedAt(message.payload.lastUpdatedAt)
          break
        case 'derivativesMetrics':
          setDerivativesMetrics(message.payload)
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
  }, [appliedEmaPeriod, appliedSmaPeriod, selectedInterval])

  const statusToneClass =
    connectionState === 'connected'
      ? 'status-pill status-pill--good'
      : connectionState === 'error' || connectionState === 'disconnected'
        ? 'status-pill status-pill--danger'
        : 'status-pill status-pill--warn'

  const applyMovingAverageSettings = () => {
    if (controlsError) {
      return
    }

    setAppliedSmaPeriod(Number(draftSmaPeriod))
    setAppliedEmaPeriod(Number(draftEmaPeriod))
  }

  const applyPreset = (sma: number, ema: number) => {
    setDraftSmaPeriod(String(sma))
    setDraftEmaPeriod(String(ema))
    setAppliedSmaPeriod(sma)
    setAppliedEmaPeriod(ema)
  }

  return (
    <div className="app-shell">
      <header className="hero-panel">
        <div className="hero-copy">
          <span className="hero-tag">{phaseLabel} / Bybit 実データ分析</span>
          <h1>BTC/USDT Perpetual ライブチャート + テクニカル表示</h1>
          <p>
            Bybit の実価格・実ローソク足を基に、SMA / EMA / RSI / MACD をバックエンドで計算して表示します。
            将来価格の断定や投資助言は行わず、取得元と更新時刻を明示します。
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

          <article className="metric-card">
            <span className="metric-label">Funding Rate</span>
            <strong className="metric-value metric-value--compact">
              {formatFundingRate(derivativesMetrics?.fundingRate ?? null)}
            </strong>
            <span className="metric-subtext">
              更新: {formatDateTime(derivativesMetrics?.lastUpdatedAt ?? null)}
            </span>
          </article>

          <article className="metric-card">
            <span className="metric-label">Open Interest</span>
            <strong className="metric-value metric-value--compact">
              {formatNumber(derivativesMetrics?.openInterest ?? null, 3)}
            </strong>
            <span className="metric-subtext">
              取得元: {derivativesMetrics?.source ?? 'Bybit Public WebSocket'}
            </span>
          </article>
        </section>

        <section className="controls-card">
          <div className="controls-copy">
            <h2>移動平均の設定</h2>
            <p>
              SMA / EMA の期間はバックエンドで再計算され、ライブ表示と将来のバックテストで同一ロジックを再利用できる構造にしています。
            </p>
          </div>

          <div className="controls-panel">
            <label className="input-group">
              SMA期間
              <input
                type="number"
                min={movingAverageBounds.min}
                max={movingAverageBounds.max}
                value={draftSmaPeriod}
                onChange={(event) => setDraftSmaPeriod(event.target.value)}
              />
            </label>
            <label className="input-group">
              EMA期間
              <input
                type="number"
                min={movingAverageBounds.min}
                max={movingAverageBounds.max}
                value={draftEmaPeriod}
                onChange={(event) => setDraftEmaPeriod(event.target.value)}
              />
            </label>
            <button
              type="button"
              className="primary-button"
              onClick={applyMovingAverageSettings}
              disabled={Boolean(controlsError)}
            >
              期間を適用
            </button>
          </div>

          <div className="preset-row">
            <button type="button" className="preset-button" onClick={() => applyPreset(9, 21)}>
              9 / 21
            </button>
            <button type="button" className="preset-button" onClick={() => applyPreset(20, 50)}>
              20 / 50
            </button>
            <button type="button" className="preset-button" onClick={() => applyPreset(50, 200)}>
              50 / 200
            </button>
            <span className="preset-summary">
              現在適用中: SMA {appliedSmaPeriod} / EMA {appliedEmaPeriod}
            </span>
          </div>

          {controlsError && <p className="form-error">{controlsError}</p>}
        </section>

        <section className="chart-card">
          <div className="chart-toolbar">
            <div>
              <h2>リアルタイム ローソク足 + 移動平均</h2>
              <p>
                ローソク足・SMA・EMA はすべてバックエンドで算出した実データです。REST が利用できない環境では、
                WebSocket で蓄積された足だけを使って指標を更新します。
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

        <section className="indicator-chart-grid">
          <article className="chart-card chart-card--subpanel">
            <div className="subpanel-header">
              <div>
                <h2>RSI</h2>
                <p>
                  {technicalIndicators?.latest.rsi.message ??
                    '十分なローソク足が揃うまでは RSI を表示できません。'}
                </p>
              </div>
              <span className="subpanel-badge">
                最新値: {formatNumber(technicalIndicators?.latest.rsi.value ?? null, 2)}
              </span>
            </div>
            <div ref={rsiChartContainerRef} className="indicator-chart-container" />
          </article>

          <article className="chart-card chart-card--subpanel">
            <div className="subpanel-header">
              <div>
                <h2>MACD</h2>
                <p>
                  {technicalIndicators?.latest.macd.message ??
                    '十分なローソク足が揃うまでは MACD を表示できません。'}
                </p>
              </div>
              <span className="subpanel-badge">
                Histogram: {formatNumber(technicalIndicators?.latest.macd.histogram ?? null, 4)}
              </span>
            </div>
            <div ref={macdChartContainerRef} className="indicator-chart-container indicator-chart-container--macd" />
          </article>
        </section>

        <section className="indicator-summary-grid">
          <article className="metric-card">
            <span className="metric-label">SMA</span>
            <strong className="metric-value metric-value--compact">
              {formatNumber(technicalIndicators?.latest.sma.value ?? null, 2)}
            </strong>
            <span className="metric-subtext">
              {technicalIndicators?.latest.sma.message ?? 'バックエンド計算待機中'}
            </span>
          </article>

          <article className="metric-card">
            <span className="metric-label">EMA</span>
            <strong className="metric-value metric-value--compact">
              {formatNumber(technicalIndicators?.latest.ema.value ?? null, 2)}
            </strong>
            <span className="metric-subtext">
              {technicalIndicators?.latest.ema.message ?? 'バックエンド計算待機中'}
            </span>
          </article>

          <article className="metric-card">
            <span className="metric-label">RSI</span>
            <strong className="metric-value metric-value--compact">
              {formatNumber(technicalIndicators?.latest.rsi.value ?? null, 2)}
            </strong>
            <span className="metric-subtext">
              計算元: {technicalIndicators?.source ?? 'FastAPI backend'}
            </span>
          </article>

          <article className="metric-card">
            <span className="metric-label">MACD</span>
            <strong className="metric-value metric-value--compact">
              {formatNumber(technicalIndicators?.latest.macd.macdLine ?? null, 4)}
            </strong>
            <span className="metric-subtext">
              Signal: {formatNumber(technicalIndicators?.latest.macd.signalLine ?? null, 4)}
            </span>
          </article>
        </section>

        <section className="metric-grid metric-grid--secondary">
          <article className="metric-card">
            <span className="metric-label">Funding/OI 更新時刻</span>
            <strong className="metric-value metric-value--compact">
              {formatDateTime(derivativesMetrics?.lastUpdatedAt ?? null)}
            </strong>
            <span className="metric-subtext">{derivativesMetrics?.message ?? 'Bybit ticker snapshot待機中'}</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">次回 Funding 時刻 (UTC)</span>
            <strong className="metric-value metric-value--compact">
              {formatDateTime(derivativesMetrics?.nextFundingTime ?? null)}
            </strong>
            <span className="metric-subtext">Bybit は通常 8 時間ごとに Funding を更新します。</span>
          </article>

          <article className="metric-card">
            <span className="metric-label">指標エンジン更新時刻</span>
            <strong className="metric-value metric-value--compact">
              {formatDateTime(technicalIndicators?.computedAt ?? null)}
            </strong>
            <span className="metric-subtext">
              使用足本数: {technicalIndicators?.candleCount ?? 0} / 計算元: {technicalIndicators?.source ?? 'FastAPI backend'}
            </span>
          </article>

          <article className="metric-card">
            <span className="metric-label">固定パラメータ</span>
            <strong className="metric-value metric-value--compact">
              RSI {technicalIndicators?.config.rsiPeriod ?? 14}
            </strong>
            <span className="metric-subtext">
              MACD {technicalIndicators?.config.macdFastPeriod ?? 12}/
              {technicalIndicators?.config.macdSlowPeriod ?? 26}/
              {technicalIndicators?.config.macdSignalPeriod ?? 9}
            </span>
          </article>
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
