import streamlit as st
import streamlit.components.v1 as components

from streamlit_ui import render_python_analysis_panel


st.set_page_config(page_title="AIマルチ分析", page_icon="📈", layout="wide")

st.markdown(
    """
    <style>
        html, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            background: #000000 !important;
        }
        [data-testid="stToolbar"], [data-testid="stDecoration"], footer {
            display: none !important;
        }
        .block-container {
            padding: 0 14px 34px !important;
            max-width: 100% !important;
        }
        iframe {
            display: block;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

APP_HTML = r"""
<!doctype html>
<html lang="ja">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>AIマルチ分析</title>
  <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
  <script crossorigin src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
  <style>
    :root {
      --bg: #000000;
      --panel: #1a1a1a;
      --panel-soft: #222222;
      --gold: #D4AF37;
      --gold-soft: rgba(212, 175, 55, 0.18);
      --gold-glow: rgba(212, 175, 55, 0.38);
      --text: #fff8df;
      --muted: #9b9482;
      --line: rgba(212, 175, 55, 0.26);
      --green: #51d88a;
      --red: #ff6961;
      --blue: #6ca8ff;
    }

    * {
      box-sizing: border-box;
    }

    html,
    body {
      margin: 0;
      min-height: 100%;
      background: var(--bg);
      color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans JP", sans-serif;
    }

    body {
      overflow-x: hidden;
    }

    button,
    input,
    select {
      font: inherit;
    }

    button {
      cursor: pointer;
    }

    .app {
      min-height: 100vh;
      padding: 76px 16px 96px;
      background:
        radial-gradient(circle at 50% -20%, rgba(212, 175, 55, 0.22), transparent 38%),
        radial-gradient(circle at 120% 15%, rgba(212, 175, 55, 0.12), transparent 34%),
        linear-gradient(180deg, #080808 0%, #000000 48%, #070604 100%);
    }

    .top-nav {
      position: fixed;
      top: 0;
      left: 0;
      right: 0;
      z-index: 10;
      display: grid;
      grid-template-columns: 46px 1fr 46px;
      align-items: center;
      padding: 12px 16px;
      border-bottom: 1px solid var(--line);
      background: rgba(0, 0, 0, 0.82);
      backdrop-filter: blur(18px);
    }

    .nav-icon {
      display: grid;
      place-items: center;
      width: 42px;
      height: 42px;
      border: 1px solid var(--line);
      border-radius: 50%;
      background: linear-gradient(145deg, rgba(212, 175, 55, 0.16), rgba(255, 255, 255, 0.03));
      color: var(--gold);
      box-shadow: 0 0 18px rgba(212, 175, 55, 0.12);
      font-size: 20px;
    }

    .top-title {
      text-align: center;
      color: var(--gold);
      font-weight: 800;
      letter-spacing: 0.12em;
      text-shadow: 0 0 22px var(--gold-glow);
    }

    .content {
      max-width: 1180px;
      margin: 0 auto;
      animation: fadeIn 0.28s ease;
    }

    @keyframes fadeIn {
      from {
        opacity: 0;
        transform: translateY(8px);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }

    .hero {
      display: grid;
      gap: 10px;
      margin-bottom: 16px;
    }

    .eyebrow {
      color: var(--gold);
      font-size: 12px;
      letter-spacing: 0.18em;
      text-transform: uppercase;
    }

    h1,
    h2,
    h3,
    p {
      margin: 0;
    }

    h1 {
      font-size: clamp(28px, 7vw, 54px);
      line-height: 1.05;
      letter-spacing: -0.04em;
    }

    h2 {
      font-size: 22px;
      letter-spacing: -0.02em;
    }

    h3 {
      font-size: 17px;
    }

    .muted {
      color: var(--muted);
      line-height: 1.65;
    }

    .grid {
      display: grid;
      gap: 14px;
    }

    .dashboard-grid {
      grid-template-columns: minmax(0, 1.45fr) minmax(320px, 0.8fr);
      align-items: start;
    }

    .card {
      position: relative;
      overflow: hidden;
      border: 1px solid var(--line);
      border-radius: 24px;
      background:
        linear-gradient(145deg, rgba(212, 175, 55, 0.09), rgba(255, 255, 255, 0.025) 32%, rgba(26, 26, 26, 0.96)),
        var(--panel);
      box-shadow:
        0 14px 40px rgba(0, 0, 0, 0.55),
        inset 0 1px 0 rgba(255, 255, 255, 0.06);
    }

    .card::before {
      content: "";
      position: absolute;
      inset: 0;
      pointer-events: none;
      background: linear-gradient(110deg, rgba(255, 255, 255, 0.08), transparent 28%);
      opacity: 0.55;
    }

    .card-inner {
      position: relative;
      z-index: 1;
      padding: 18px;
    }

    .section-title {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 14px;
    }

    .pill-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .pill {
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 9px 12px;
      background: rgba(255, 255, 255, 0.04);
      color: var(--text);
      transition: 0.18s ease;
    }

    .pill.active,
    .pill:hover {
      border-color: var(--gold);
      background: var(--gold-soft);
      color: #fff4c4;
      box-shadow: 0 0 16px rgba(212, 175, 55, 0.12);
    }

    .select-row {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }

    .field {
      display: grid;
      gap: 6px;
    }

    .field label {
      color: var(--muted);
      font-size: 12px;
    }

    select,
    input[type="number"],
    input[type="text"] {
      width: 100%;
      min-height: 44px;
      border: 1px solid var(--line);
      border-radius: 14px;
      background: #0d0d0d;
      color: var(--text);
      padding: 0 12px;
      outline: none;
    }

    select:focus,
    input:focus {
      border-color: var(--gold);
      box-shadow: 0 0 0 3px rgba(212, 175, 55, 0.13);
    }

    .chart-shell {
      height: 510px;
      border: 1px solid var(--line);
      border-radius: 22px;
      overflow: hidden;
      background: #050505;
    }

    .chart-shell iframe {
      width: 100%;
      height: 100%;
      border: 0;
      filter: saturate(0.98);
    }

    .metric-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 10px;
    }

    .metric {
      border: 1px solid rgba(212, 175, 55, 0.22);
      border-radius: 18px;
      padding: 14px;
      background: rgba(0, 0, 0, 0.28);
    }

    .metric-label {
      color: var(--muted);
      font-size: 12px;
      margin-bottom: 6px;
    }

    .metric-value {
      color: var(--text);
      font-size: 22px;
      font-weight: 800;
      word-break: break-word;
    }

    .up {
      color: var(--green);
    }

    .down {
      color: var(--red);
    }

    .wait {
      color: var(--gold);
    }

    .bottom-nav {
      position: fixed;
      left: 50%;
      bottom: 12px;
      z-index: 10;
      display: grid;
      grid-template-columns: repeat(5, 1fr);
      gap: 5px;
      width: min(620px, calc(100% - 20px));
      transform: translateX(-50%);
      padding: 7px;
      border: 1px solid var(--line);
      border-radius: 26px;
      background: rgba(0, 0, 0, 0.88);
      backdrop-filter: blur(20px);
      box-shadow: 0 16px 44px rgba(0, 0, 0, 0.55);
    }

    .bottom-item {
      display: grid;
      place-items: center;
      gap: 3px;
      min-height: 58px;
      border: 0;
      border-radius: 20px;
      background: transparent;
      color: var(--muted);
      font-size: 11px;
      transition: 0.18s ease;
    }

    .bottom-item span {
      font-size: 19px;
    }

    .bottom-item.active {
      background: linear-gradient(135deg, rgba(212, 175, 55, 0.24), rgba(212, 175, 55, 0.08));
      color: var(--gold);
      box-shadow: inset 0 0 0 1px rgba(212, 175, 55, 0.28);
    }

    .list-grid,
    .service-grid,
    .vault-grid,
    .market-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }

    .list-item,
    .service-card {
      display: grid;
      gap: 8px;
      min-height: 116px;
      border: 1px solid var(--line);
      border-radius: 20px;
      padding: 16px;
      background: rgba(255, 255, 255, 0.035);
    }

    .service-card {
      text-align: left;
    }

    .plan-badge {
      width: fit-content;
      border-radius: 999px;
      padding: 4px 9px;
      background: var(--gold-soft);
      color: var(--gold);
      font-size: 12px;
    }

    .primary-button,
    .ghost-button {
      width: 100%;
      min-height: 46px;
      border-radius: 16px;
      font-weight: 800;
      transition: 0.18s ease;
    }

    .primary-button {
      border: 1px solid #f1ce64;
      background: linear-gradient(135deg, #f7dc7d, var(--gold) 58%, #8d6b18);
      color: #111;
      box-shadow: 0 0 22px rgba(212, 175, 55, 0.22);
    }

    .primary-button:hover {
      transform: translateY(-1px);
      box-shadow: 0 0 28px rgba(212, 175, 55, 0.34);
    }

    .ghost-button {
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.04);
      color: var(--text);
    }

    .upload-zone {
      display: grid;
      place-items: center;
      gap: 12px;
      min-height: 210px;
      padding: 20px;
      border: 1.5px dashed rgba(212, 175, 55, 0.55);
      border-radius: 24px;
      background:
        radial-gradient(circle at center, rgba(212, 175, 55, 0.14), transparent 58%),
        rgba(0, 0, 0, 0.3);
      text-align: center;
      transition: 0.18s ease;
    }

    .upload-zone.drag-over,
    .upload-zone:focus-within,
    .upload-zone:hover {
      border-color: var(--gold);
      box-shadow: 0 0 24px rgba(212, 175, 55, 0.18);
    }

    .upload-zone input {
      display: none;
    }

    .preview {
      max-width: 100%;
      max-height: 260px;
      border: 1px solid var(--line);
      border-radius: 18px;
      object-fit: contain;
      background: #050505;
    }

    .report-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-top: 12px;
    }

    .report-item {
      border: 1px solid rgba(212, 175, 55, 0.2);
      border-radius: 16px;
      padding: 13px;
      background: rgba(0, 0, 0, 0.22);
    }

    .report-item.wide {
      grid-column: 1 / -1;
    }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      z-index: 20;
      display: grid;
      place-items: center;
      padding: 20px;
      background: rgba(0, 0, 0, 0.76);
      backdrop-filter: blur(14px);
    }

    .modal {
      width: min(560px, 100%);
      border: 1px solid var(--line);
      border-radius: 26px;
      background: linear-gradient(145deg, #201b0d, #111);
      box-shadow: 0 26px 80px rgba(0, 0, 0, 0.65);
    }

    .risk-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }

    .notice {
      border: 1px solid rgba(212, 175, 55, 0.24);
      border-radius: 18px;
      padding: 13px;
      background: rgba(212, 175, 55, 0.08);
      color: #f9edc0;
      line-height: 1.6;
    }

    @media (max-width: 920px) {
      .dashboard-grid,
      .list-grid,
      .service-grid,
      .vault-grid,
      .market-grid {
        grid-template-columns: 1fr;
      }

      .select-row,
      .metric-grid,
      .report-grid {
        grid-template-columns: 1fr;
      }

      .chart-shell {
        height: 430px;
      }
    }

    @media (max-width: 620px) {
      .app {
        padding: 72px 10px 92px;
      }

      .top-nav {
        padding: 10px;
      }

      .card-inner {
        padding: 14px;
      }

      .chart-shell {
        height: 360px;
      }

      .bottom-nav {
        bottom: 8px;
        width: calc(100% - 12px);
        border-radius: 22px;
      }

      .bottom-item {
        min-height: 54px;
        font-size: 10px;
      }
    }
  </style>
</head>
<body>
  <div id="root"></div>
  <script type="text/babel">
    const { useEffect, useMemo, useRef, useState } = React;

    const CATEGORY_ORDER = ["fx", "futures", "crypto"];

    const CATEGORIES = {
      fx: {
        label: "為替 FX",
        defaultSymbol: "USD/JPY",
        symbols: ["USD/JPY", "EUR/USD", "GBP/USD"],
        fundamentals: {
          tone: "中立からやや強気",
          reason: "金利差、中央銀行政策、雇用統計、CPIを確認しながら方向感を評価します。",
        },
      },
      futures: {
        label: "先物",
        defaultSymbol: "GOLD",
        symbols: ["GOLD", "XAUEUR", "原油 WTI", "日経225"],
        fundamentals: {
          tone: "強気",
          reason: "金利低下観測、インフレ期待、ドル指数、リスクオン/オフの変化が価格を支えやすい状態です。",
        },
      },
      crypto: {
        label: "暗号通貨",
        defaultSymbol: "BTC/USDT",
        symbols: ["BTC/USDT", "ETH/USDT", "SOL/USDT"],
        fundamentals: {
          tone: "やや強気",
          reason: "ETF資金流入、オンチェーン指標、主要取引所出来高、リスク資産センチメントを統合します。",
        },
      },
    };

    const SYMBOL_SETTINGS = {
      "USD/JPY": {
        category: "fx",
        basePrice: 162.17,
        decimals: 3,
        volatility: 0.00055,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=FX:USDJPY&interval=15&theme=dark",
        currency: "¥",
      },
      "EUR/USD": {
        category: "fx",
        basePrice: 1.1735,
        decimals: 5,
        volatility: 0.0005,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=FX:EURUSD&interval=15&theme=dark",
        currency: "$",
      },
      "GBP/USD": {
        category: "fx",
        basePrice: 1.3682,
        decimals: 5,
        volatility: 0.0007,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=FX:GBPUSD&interval=15&theme=dark",
        currency: "$",
      },
      GOLD: {
        category: "futures",
        basePrice: 3964.66,
        decimals: 2,
        volatility: 0.0012,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=OANDA:XAUUSD&interval=15&theme=dark",
        currency: "$",
      },
      XAUEUR: {
        category: "futures",
        basePrice: 3500.00,
        decimals: 2,
        volatility: 0.00125,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=OANDA:XAUEUR&interval=15&theme=dark",
        currency: "€",
      },
      "原油 WTI": {
        category: "futures",
        basePrice: 82.35,
        decimals: 2,
        volatility: 0.0016,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=TVC:USOIL&interval=15&theme=dark",
        currency: "$",
      },
      "日経225": {
        category: "futures",
        basePrice: 40850,
        decimals: 0,
        volatility: 0.0009,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=TVC:NI225&interval=15&theme=dark",
        currency: "¥",
      },
      "BTC/USDT": {
        category: "crypto",
        basePrice: 59782.9,
        decimals: 2,
        volatility: 0.002,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=BINANCE:BTCUSDT&interval=15&theme=dark",
        currency: "$",
      },
      "ETH/USDT": {
        category: "crypto",
        basePrice: 3384.2,
        decimals: 2,
        volatility: 0.0024,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=BINANCE:ETHUSDT&interval=15&theme=dark",
        currency: "$",
      },
      "SOL/USDT": {
        category: "crypto",
        basePrice: 145.62,
        decimals: 2,
        volatility: 0.003,
        tradingView: "https://s.tradingview.com/widgetembed/?symbol=BINANCE:SOLUSDT&interval=15&theme=dark",
        currency: "$",
      },
    };

    const TIMEFRAMES = {
      "月足": { style: "長期投資", direction: "UP", signal: "買い / UP" },
      "週足": { style: "スイング投資", direction: "UP", signal: "買い / UP" },
      "日足": { style: "ポジショントレード", direction: "UP", signal: "様子見から買い / UP" },
      "4時間足": { style: "短期スイング", direction: "UP", signal: "買い / UP" },
      "1時間足": { style: "デイトレード", direction: "DOWN", signal: "売り / DOWN" },
      "15分足": { style: "スキャルピング", direction: "DOWN", signal: "売り / DOWN" },
    };

    const SERVICES = [
      { name: "AIシグナル通知", plan: "Pro", detail: "主要銘柄の売買シナリオをプッシュ通知するモックアップです。" },
      { name: "投資学習コース", plan: "無料", detail: "時間足、資金管理、エントリー根拠を学ぶコースです。" },
      { name: "マーケットニュース", plan: "Pro", detail: "金利、雇用統計、CPI、暗号資産ニュースを集約します。" },
      { name: "リスク管理ツール", plan: "無料", detail: "口座残高と損切り幅から推奨ロットを計算します。" },
      { name: "バックテスト機能", plan: "Pro", detail: "戦略の過去検証を行う将来拡張のモックアップです。" },
    ];

    const ALL_SYMBOLS = Object.keys(SYMBOL_SETTINGS);

    function formatPrice(symbol, price) {
      const settings = SYMBOL_SETTINGS[symbol] || SYMBOL_SETTINGS["USD/JPY"];
      return `${settings.currency}${Number(price).toLocaleString("ja-JP", {
        minimumFractionDigits: settings.decimals,
        maximumFractionDigits: settings.decimals,
      })}`;
    }

    function sanitizeSymbolName(rawName) {
      return String(rawName || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    }

    function detectSymbolFromFilename(filename) {
      const normalized = sanitizeSymbolName(filename);
      if (normalized.includes("XAUEUR")) return "XAUEUR";
      if (normalized.includes("XAUUSD") || normalized.includes("GOLD")) return "GOLD";
      if (normalized.includes("USDJPY")) return "USD/JPY";
      if (normalized.includes("EURUSD")) return "EUR/USD";
      if (normalized.includes("GBPUSD")) return "GBP/USD";
      if (normalized.includes("BTCUSDT")) return "BTC/USDT";
      if (normalized.includes("ETHUSDT")) return "ETH/USDT";
      if (normalized.includes("SOLUSDT")) return "SOL/USDT";
      return null;
    }

    function getCategoryForSymbol(symbol) {
      return SYMBOL_SETTINGS[symbol]?.category || "fx";
    }

    function calculateTradeLevels(symbol, price, direction) {
      const settings = SYMBOL_SETTINGS[symbol] || SYMBOL_SETTINGS["USD/JPY"];
      const decimals = settings.decimals;
      const round = (value) => Number(value).toFixed(decimals);

      if (direction === "DOWN") {
        return {
          entry: round(price * 1.0006),
          target: round(price * 0.9962),
          stop: round(price * 1.0024),
        };
      }

      return {
        entry: round(price * 0.9994),
        target: round(price * 1.0038),
        stop: round(price * 0.9976),
      };
    }

    function buildMomentumAnalysis(symbol, timeframe, judgment, indicators) {
      const settings = SYMBOL_SETTINGS[symbol] || SYMBOL_SETTINGS["USD/JPY"];
      const timeframeFactor = {
        "月足": 1.28,
        "週足": 1.18,
        "日足": 1.05,
        "4時間足": 0.96,
        "1時間足": 0.86,
        "15分足": 0.74,
      }[timeframe] || 1;
      const score = judgment === "Wait" ? Math.min(62, indicators.score) : indicators.score + (timeframeFactor >= 1 ? 3 : 0);
      const atrPercent = Math.max(settings.volatility * 3.1 * timeframeFactor, settings.volatility + 0.0011);
      const extensionMultiplier = score >= 82 ? 1.24 : score >= 74 ? 1.08 : score >= 64 ? 0.92 : 0.72;
      const strength = score >= 82 ? "強い" : score >= 74 ? "十分" : score >= 64 ? "弱め" : "低い";
      const impulse = judgment === "Sell"
        ? "下降方向へのモメンタムが優勢で、戻り売り後の下方向伸長を優先します。"
        : judgment === "Wait"
          ? "方向感よりもレンジ内の往来が優勢で、利確幅は近めに制限します。"
          : "上昇方向へのモメンタムが優勢で、押し目買い後の上方向伸長を優先します。";
      const exhaustionRisk = score >= 82
        ? "勢いは強い一方、TP2付近では利確圧力が出やすいため分割決済を優先します。"
        : score >= 74
          ? "勢いは十分ですが、TP1到達後は建値移動で利益を守ります。"
          : "勢いが限定的なため、TP1優先で深追いを避けます。";

      return {
        score,
        strength,
        atrPercent,
        atrDisplay: `${(atrPercent * 100).toFixed(2)}%`,
        extensionMultiplier,
        impulse,
        exhaustionRisk,
        targetPolicy: "TP1は直近の反応が出やすい支持/抵抗帯、TP2はATRとモメンタムを加味した伸長ゾーンとして算出します。",
      };
    }

    function calculateAnalysisPlan(symbol, price, judgment, momentum) {
      const decimals = SYMBOL_SETTINGS[symbol]?.decimals ?? 2;
      const round = (value) => Number(value).toFixed(decimals);
      const zone = (a, b) => `${round(Math.min(a, b))} 〜 ${round(Math.max(a, b))}`;
      const atr = price * (momentum?.atrPercent || 0.0038);
      const extension = momentum?.extensionMultiplier || 1;
      const rr = (entryMid, stop, targetMid) => {
        const risk = Math.abs(entryMid - stop);
        const reward = Math.abs(targetMid - entryMid);
        return risk > 0 ? `約1:${Math.max(1, reward / risk).toFixed(1)}` : "算出待ち";
      };
      const isSell = judgment === "Sell";
      const isWait = judgment === "Wait";

      if (isSell) {
        const entryLow = price + atr * 0.12;
        const entryHigh = price + atr * 0.58;
        const target1Low = price - atr * (0.96 + extension * 0.14);
        const target1High = price - atr * (1.18 + extension * 0.16);
        const target2Low = price - atr * (1.72 + extension * 0.34);
        const target2High = price - atr * (2.12 + extension * 0.42);
        const stop = price + atr * (0.98 + extension * 0.20);
        return {
          entryZone: zone(entryLow, entryHigh),
          target1: zone(target1Low, target1High),
          target2: zone(target2Low, target2High),
          stop: round(stop),
          riskReward: rr((entryLow + entryHigh) / 2, stop, (target2Low + target2High) / 2),
          invalidation: `${round(stop)}を明確に上抜け、かつMACDが再度上向きへ反転した場合`,
          strategy: "戻り売り",
          targetRationale: `推定ATR ${momentum.atrDisplay} と勢いスコア ${momentum.score} を使い、TP1は直近サポート反応帯、TP2は下降モメンタム継続時の伸長ゾーンに設定しています。`,
        };
      }

      if (isWait) {
        const range = atr * 0.82;
        return {
          entryZone: zone(price - range * 0.35, price + range * 0.35),
          target1: zone(price - range, price + range),
          target2: zone(price - range * 1.45, price + range * 1.45),
          stop: `${round(price - range * 1.12)} / ${round(price + range * 1.12)}`,
          riskReward: "約1:1.2",
          invalidation: "レンジ上下限のどちらかを明確に抜けるまで見送り",
          strategy: "見送り",
          targetRationale: `勢いスコア ${momentum.score} が低いため、利確はレンジ内の短い反応帯を優先し、ブレイク確定まではTP2を狙いすぎない設計です。`,
        };
      }

      const entryLow = price - atr * 0.58;
      const entryHigh = price - atr * 0.12;
      const target1Low = price + atr * (0.96 + extension * 0.14);
      const target1High = price + atr * (1.18 + extension * 0.16);
      const target2Low = price + atr * (1.72 + extension * 0.34);
      const target2High = price + atr * (2.12 + extension * 0.42);
      const stop = price - atr * (0.98 + extension * 0.20);
      return {
        entryZone: zone(entryLow, entryHigh),
        target1: zone(target1Low, target1High),
        target2: zone(target2Low, target2High),
        stop: round(stop),
        riskReward: rr((entryLow + entryHigh) / 2, stop, (target2Low + target2High) / 2),
        invalidation: `${round(stop)}を明確に下抜け、かつMACDが再度下向きへ反転した場合`,
        strategy: "押し目買い",
        targetRationale: `推定ATR ${momentum.atrDisplay} と勢いスコア ${momentum.score} を使い、TP1は直近レジスタンス反応帯、TP2は上昇モメンタム継続時の伸長ゾーンに設定しています。`,
      };
    }

    function buildIndicatorAnalysis(judgment, timeframe) {
      const isSell = judgment === "Sell";
      const isWait = judgment === "Wait";

      if (isWait) {
        return {
          score: 58,
          bias: "中立",
          summary: "RSI、MACD、移動平均線が明確に同方向へそろっていないため、方向感の確定待ちです。",
          items: [
            { name: "RSI", value: "48〜52", signal: "中立", impact: "中", comment: "50付近で推移しており、買いと売りの勢力が拮抗しています。" },
            { name: "MACD", value: "ゼロライン付近", signal: "中立", impact: "中", comment: "シグナル線との距離が小さく、だましを避けるため確定足を待つ局面です。" },
            { name: "移動平均線", value: "20MAと50MAが接近", signal: "方向待ち", impact: "高", comment: `${timeframe}では短期線と中期線の傾きが弱く、ブレイク方向を確認します。` },
            { name: "ボリンジャーバンド", value: "収縮", signal: "ブレイク待ち", impact: "中", comment: "バンド幅が狭く、次の値幅拡大に備える局面です。" },
          ],
        };
      }

      if (isSell) {
        return {
          score: 76,
          bias: "弱気",
          summary: "RSIの反落、MACDのデッドクロス、移動平均線の下向き配列が重なり、戻り売りの根拠を補強しています。",
          items: [
            { name: "RSI", value: "62 → 48", signal: "買われ過ぎ圏から反落", impact: "高", comment: "上昇の勢いが鈍化し、戻り局面で売り圧力が出やすい状態です。" },
            { name: "MACD", value: "デッドクロス", signal: "売り優勢", impact: "高", comment: "MACD線がシグナル線を下抜け、短期モメンタムの悪化を示します。" },
            { name: "移動平均線", value: "20MA < 50MA", signal: "下降配列", impact: "高", comment: `${timeframe}では短期線が中期線を下回り、戻り売りの優位性が高まっています。` },
            { name: "ADX", value: "24〜28", signal: "下降トレンド確認", impact: "中", comment: "トレンド強度が一定以上あり、逆張り買いよりも順張り売りを優先します。" },
            { name: "ATR", value: "やや拡大", signal: "損切り幅を広めに管理", impact: "中", comment: "ボラティリティ拡大により、浅い損切りはノイズで刈られやすい状態です。" },
            { name: "ボリンジャーバンド", value: "ミドルライン下", signal: "上値抵抗", impact: "中", comment: "価格がミドルラインを回復できず、戻り売りポイントとして意識されます。" },
          ],
        };
      }

      return {
        score: 82,
        bias: "強気",
        summary: "RSIの反転上昇、MACDのゴールデンクロス、移動平均線の上向き配列が重なり、押し目買いの根拠を補強しています。",
        items: [
          { name: "RSI", value: "42 → 58", signal: "売られ過ぎ圏から反転", impact: "高", comment: "過熱しすぎず上向きへ転換しており、買い余地が残っています。" },
          { name: "MACD", value: "ゴールデンクロス", signal: "買い優勢", impact: "高", comment: "MACD線がシグナル線を上抜け、短期モメンタムの改善を示します。" },
          { name: "移動平均線", value: "20MA > 50MA", signal: "上昇配列", impact: "高", comment: `${timeframe}では短期線が中期線を上回り、押し目買いの優位性が高まっています。` },
          { name: "ADX", value: "25〜30", signal: "上昇トレンド確認", impact: "中", comment: "トレンド強度が一定以上あり、レンジ逆張りより順張り買いを優先します。" },
          { name: "ATR", value: "安定から拡大", signal: "値幅拡大余地", impact: "中", comment: "ボラティリティが適度にあり、利確目標までの到達余地を確認できます。" },
          { name: "ボリンジャーバンド", value: "ミドルライン上", signal: "下値支持", impact: "中", comment: "価格がミドルライン上で推移し、押し目のサポートとして機能しやすい状態です。" },
        ],
      };
    }

    function buildAnalysisReport(symbol, price, timeframe, requestedSide) {
      const category = getCategoryForSymbol(symbol);
      const direction = requestedSide === "auto" ? TIMEFRAMES[timeframe].direction : requestedSide;
      const judgment = direction === "DOWN" ? "Sell" : direction === "WAIT" ? "Wait" : "Buy";
      const japanese = judgment === "Sell" ? "売り" : judgment === "Wait" ? "見送り" : "買い";
      const indicators = buildIndicatorAnalysis(judgment, timeframe);
      const momentum = buildMomentumAnalysis(symbol, timeframe, judgment, indicators);
      const confidence = judgment === "Sell"
        ? Math.round(62 + indicators.score * 0.07 + momentum.score * 0.08)
        : judgment === "Wait"
          ? Math.round(50 + indicators.score * 0.08 + momentum.score * 0.08)
          : Math.round(66 + indicators.score * 0.07 + momentum.score * 0.08);
      const plan = calculateAnalysisPlan(symbol, price, judgment, momentum);
      const fund = CATEGORIES[category].fundamentals;
      const isSell = judgment === "Sell";

      return {
        symbol,
        timeframe,
        judgment,
        japanese,
        confidence,
        strategy: plan.strategy,
        technical: isSell
          ? `レジスタンス付近で上値が重く、高値・安値の切り下げを確認。${indicators.summary} ${momentum.impulse}`
          : judgment === "Wait"
            ? `サポート/レジスタンスのどちらも決定打に欠けます。${indicators.summary} ${momentum.impulse}`
            : `サポートラインでの反発、高値・安値の切り上げを確認。${indicators.summary} ${momentum.impulse}`,
        indicators,
        momentum,
        fundamental: `ファンダメンタル評価: ${fund.tone}。理由: ${fund.reason}`,
        psychology: isSell
          ? "市場心理評価: やや弱気。理由: 急騰後の利確圧力と節目価格付近の売り注文が意識されています。"
          : "市場心理評価: やや強気。理由: 下落後の反発局面でショートカバーが入り、買い戻し優勢の心理状態です。",
        ...plan,
      };
    }

    function App() {
      const [activeTab, setActiveTab] = useState("dashboard");
      const [category, setCategory] = useState("fx");
      const [symbol, setSymbol] = useState(CATEGORIES.fx.defaultSymbol);
      const [timeframe, setTimeframe] = useState("15分足");
      const [price, setPrice] = useState(SYMBOL_SETTINGS["USD/JPY"].basePrice);
      const [selectedService, setSelectedService] = useState(null);
      const [imageData, setImageData] = useState("");
      const [imageName, setImageName] = useState("");
      const [analysisSymbol, setAnalysisSymbol] = useState("XAUEUR");
      const [analysisPrice, setAnalysisPrice] = useState(SYMBOL_SETTINGS.XAUEUR.basePrice);
      const [analysisSide, setAnalysisSide] = useState("auto");
      const [isAnalyzing, setIsAnalyzing] = useState(false);
      const [imageReport, setImageReport] = useState(null);
      const [dragOver, setDragOver] = useState(false);
      const fileInputRef = useRef(null);

      const timeframeInfo = TIMEFRAMES[timeframe];
      const symbolSettings = SYMBOL_SETTINGS[symbol];
      const tradeLevels = useMemo(
        () => calculateTradeLevels(symbol, price, timeframeInfo.direction),
        [symbol, price, timeframeInfo.direction]
      );

      useEffect(() => {
        setPrice(SYMBOL_SETTINGS[symbol].basePrice);
      }, [symbol, timeframe]);

      useEffect(() => {
        const interval = window.setInterval(() => {
          setPrice((current) => {
            const settings = SYMBOL_SETTINGS[symbol];
            const directionalBias = timeframeInfo.direction === "UP" ? 0.00016 : -0.00016;
            const randomMove = (Math.random() - 0.5) * settings.volatility;
            const next = current * (1 + directionalBias + randomMove);
            return Number(next.toFixed(settings.decimals + 2));
          });
        }, 2400);

        return () => window.clearInterval(interval);
      }, [symbol, timeframeInfo.direction]);

      useEffect(() => {
        setAnalysisPrice(SYMBOL_SETTINGS[analysisSymbol].basePrice);
      }, [analysisSymbol]);

      useEffect(() => {
        const onPaste = (event) => {
          const items = Array.from(event.clipboardData?.items || []);
          const imageItem = items.find((item) => item.type.startsWith("image/"));
          if (!imageItem) return;

          const file = imageItem.getAsFile();
          if (file) {
            event.preventDefault();
            loadImageFile(file, "クリップボード画像");
          }
        };

        window.addEventListener("paste", onPaste);
        return () => window.removeEventListener("paste", onPaste);
      }, []);

      function handleCategoryChange(nextCategory) {
        setCategory(nextCategory);
        const nextSymbol = CATEGORIES[nextCategory].defaultSymbol;
        setSymbol(nextSymbol);
        setPrice(SYMBOL_SETTINGS[nextSymbol].basePrice);
      }

      function handleSymbolChange(nextSymbol) {
        setSymbol(nextSymbol);
        setCategory(getCategoryForSymbol(nextSymbol));
        setPrice(SYMBOL_SETTINGS[nextSymbol].basePrice);
      }

      function loadImageFile(file, fallbackName) {
        if (!file || !file.type.startsWith("image/")) return;
        const name = file.name || fallbackName || "チャート画像";
        const detected = detectSymbolFromFilename(name);
        const reader = new FileReader();
        reader.onload = () => {
          setImageData(reader.result);
          setImageName(name);
          setImageReport(null);
          if (detected) {
            setAnalysisSymbol(detected);
            setAnalysisPrice(SYMBOL_SETTINGS[detected].basePrice);
          }
        };
        reader.readAsDataURL(file);
      }

      function handleFileInput(event) {
        const file = event.target.files?.[0];
        loadImageFile(file);
        event.target.value = "";
      }

      function handleDrop(event) {
        event.preventDefault();
        setDragOver(false);
        const file = event.dataTransfer.files?.[0];
        loadImageFile(file);
      }

      function startImageAnalysis() {
        if (!imageData) {
          setImageReport({
            error: "先にチャート画像をアップロード、ドラッグ&ドロップ、またはCtrl+V / Cmd+Vで貼り付けてください。",
          });
          return;
        }

        setIsAnalyzing(true);
        setImageReport(null);
        window.setTimeout(() => {
          setImageReport(buildAnalysisReport(analysisSymbol, Number(analysisPrice), timeframe, analysisSide));
          setIsAnalyzing(false);
        }, 1100);
      }

      function renderDashboard() {
        return (
          <div className="content">
            <section className="hero">
              <div className="eyebrow">Premium Trading AI</div>
              <h1>AIマルチ分析</h1>
              <p className="muted">FX・先物・暗号通貨を同一画面で分析。黒とゴールドを基調にしたラグジュアリーAIトレーディング画面です。</p>
            </section>

            <div className="grid dashboard-grid">
              <div className="grid">
                <div className="card">
                  <div className="card-inner">
                    <div className="select-row">
                      <div className="field">
                        <label>資産カテゴリ</label>
                        <select value={category} onChange={(event) => handleCategoryChange(event.target.value)}>
                          {CATEGORY_ORDER.map((key) => (
                            <option key={key} value={key}>{CATEGORIES[key].label}</option>
                          ))}
                        </select>
                      </div>
                      <div className="field">
                        <label>銘柄</label>
                        <select value={symbol} onChange={(event) => handleSymbolChange(event.target.value)}>
                          {CATEGORIES[category].symbols.map((item) => (
                            <option key={item} value={item}>{item}</option>
                          ))}
                        </select>
                      </div>
                      <div className="field">
                        <label>時間足</label>
                        <select value={timeframe} onChange={(event) => setTimeframe(event.target.value)}>
                          {Object.keys(TIMEFRAMES).map((item) => (
                            <option key={item} value={item}>{item}</option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <div className="chart-shell">
                      <iframe title={`${symbol} TradingView chart`} src={symbolSettings.tradingView}></iframe>
                    </div>
                  </div>
                </div>

                <ImageAnalysisPanel
                  analysisSymbol={analysisSymbol}
                  setAnalysisSymbol={setAnalysisSymbol}
                  analysisPrice={analysisPrice}
                  setAnalysisPrice={setAnalysisPrice}
                  analysisSide={analysisSide}
                  setAnalysisSide={setAnalysisSide}
                  imageData={imageData}
                  imageName={imageName}
                  isAnalyzing={isAnalyzing}
                  imageReport={imageReport}
                  startImageAnalysis={startImageAnalysis}
                  fileInputRef={fileInputRef}
                  handleFileInput={handleFileInput}
                  handleDrop={handleDrop}
                  dragOver={dragOver}
                  setDragOver={setDragOver}
                  timeframe={timeframe}
                />
              </div>

              <aside className="grid">
                <div className="card">
                  <div className="card-inner">
                    <div className="section-title">
                      <h2>ライブ価格シミュレーション</h2>
                      <span className={timeframeInfo.direction === "UP" ? "up" : "down"}>{timeframeInfo.signal}</span>
                    </div>
                    <div className="metric-grid">
                      <div className="metric">
                        <div className="metric-label">現在価格</div>
                        <div className="metric-value">{formatPrice(symbol, price)}</div>
                      </div>
                      <div className="metric">
                        <div className="metric-label">売買スタイル</div>
                        <div className="metric-value">{timeframeInfo.style}</div>
                      </div>
                      <div className="metric">
                        <div className="metric-label">方向性</div>
                        <div className={`metric-value ${timeframeInfo.direction === "UP" ? "up" : "down"}`}>{timeframeInfo.direction}</div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="card">
                  <div className="card-inner">
                    <div className="section-title">
                      <h2>AI売買価格</h2>
                    </div>
                    <div className="grid">
                      <div className="metric">
                        <div className="metric-label">エントリー推奨価格</div>
                        <div className="metric-value">{formatPrice(symbol, tradeLevels.entry)}</div>
                      </div>
                      <div className="metric">
                        <div className="metric-label">利確ターゲット</div>
                        <div className="metric-value up">{formatPrice(symbol, tradeLevels.target)}</div>
                      </div>
                      <div className="metric">
                        <div className="metric-label">損切り限定価格</div>
                        <div className="metric-value down">{formatPrice(symbol, tradeLevels.stop)}</div>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="card">
                  <div className="card-inner">
                    <h2>AI判定文</h2>
                    <p className="muted" style={{ marginTop: 10 }}>
                      {symbol}の{timeframe}は{timeframeInfo.style}向けです。現在のAI方向性は
                      {timeframeInfo.direction === "UP" ? " 買い優勢" : " 売り優勢"}で、ライブ価格を基準に
                      エントリー・利確・損切りを自動算出しています。
                    </p>
                  </div>
                </div>
              </aside>
            </div>
          </div>
        );
      }

      function renderSymbols() {
        return (
          <div className="content">
            <section className="hero">
              <div className="eyebrow">Watchlist</div>
              <h1>銘柄一覧</h1>
              <p className="muted">FX、先物、暗号通貨の対象銘柄を一覧表示します。</p>
            </section>
            <div className="grid list-grid">
              {CATEGORY_ORDER.map((key) => (
                <div className="card" key={key}>
                  <div className="card-inner">
                    <h2>{CATEGORIES[key].label}</h2>
                    <div className="grid" style={{ marginTop: 12 }}>
                      {CATEGORIES[key].symbols.map((item) => (
                        <button
                          className="list-item"
                          key={item}
                          onClick={() => {
                            handleSymbolChange(item);
                            setActiveTab("dashboard");
                          }}
                        >
                          <strong>{item}</strong>
                          <span className="muted">基準価格 {formatPrice(item, SYMBOL_SETTINGS[item].basePrice)}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      }

      function renderServices() {
        return (
          <div className="content">
            <section className="hero">
              <div className="eyebrow">AI Services</div>
              <h1>サービス</h1>
              <p className="muted">AIツール、学習、ニュース、リスク管理、バックテストをまとめたサービス画面です。</p>
            </section>
            <div className="grid service-grid">
              {SERVICES.map((service) => (
                <button className="service-card" key={service.name} onClick={() => setSelectedService(service)}>
                  <span className="plan-badge">{service.plan}</span>
                  <h2>{service.name}</h2>
                  <p className="muted">{service.detail}</p>
                </button>
              ))}
            </div>
          </div>
        );
      }

      function renderVault() {
        const items = [
          ["分析履歴", "過去のAI分析レポートを保存する将来拡張エリアです。"],
          ["ウォッチリスト", "重要銘柄と価格帯を管理します。"],
          ["取引ノート", "エントリー根拠、反省、改善点を記録します。"],
        ];

        return (
          <div className="content">
            <section className="hero">
              <div className="eyebrow">Vault</div>
              <h1>保管庫</h1>
              <p className="muted">分析履歴、ウォッチリスト、取引ノートを一元管理する画面です。</p>
            </section>
            <div className="grid vault-grid">
              {items.map(([title, text]) => (
                <div className="card" key={title}>
                  <div className="card-inner">
                    <h2>{title}</h2>
                    <p className="muted" style={{ marginTop: 10 }}>{text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      }

      function renderMarket() {
        const markets = [
          ["ドル指数", "やや弱含み", "米金利低下観測により上値が抑えられています。"],
          ["株価指数", "リスクオン", "主要指数が底堅く推移し、リスク資産に資金が入りやすい状態です。"],
          ["暗号資産", "強弱混在", "ETF資金流入は支援材料ですが、短期の利確圧力も残ります。"],
        ];

        return (
          <div className="content">
            <section className="hero">
              <div className="eyebrow">Market Overview</div>
              <h1>マーケット</h1>
              <p className="muted">市場概況、リスクオン/オフ、主要テーマを確認します。</p>
            </section>
            <div className="grid market-grid">
              {markets.map(([title, status, text]) => (
                <div className="card" key={title}>
                  <div className="card-inner">
                    <div className="section-title">
                      <h2>{title}</h2>
                      <span className="plan-badge">{status}</span>
                    </div>
                    <p className="muted">{text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        );
      }

      return (
        <main className="app">
          <header className="top-nav">
            <div className="nav-icon">👤</div>
            <div className="top-title">AIマルチ分析</div>
            <div className="nav-icon">⌕</div>
          </header>

          {activeTab === "dashboard" && renderDashboard()}
          {activeTab === "symbols" && renderSymbols()}
          {activeTab === "services" && renderServices()}
          {activeTab === "vault" && renderVault()}
          {activeTab === "market" && renderMarket()}

          <nav className="bottom-nav" aria-label="メインナビゲーション">
            {[
              ["dashboard", "⌂", "ダッシュボード"],
              ["symbols", "☷", "銘柄一覧"],
              ["services", "✦", "サービス"],
              ["vault", "▣", "保管庫"],
              ["market", "◌", "マーケット"],
            ].map(([tab, icon, label]) => (
              <button
                key={tab}
                className={`bottom-item ${activeTab === tab ? "active" : ""}`}
                onClick={() => setActiveTab(tab)}
              >
                <span>{icon}</span>
                {label}
              </button>
            ))}
          </nav>

          {selectedService && (
            <ServiceModal service={selectedService} onClose={() => setSelectedService(null)} />
          )}
        </main>
      );
    }

    function ImageAnalysisPanel(props) {
      const {
        analysisSymbol,
        setAnalysisSymbol,
        analysisPrice,
        setAnalysisPrice,
        analysisSide,
        setAnalysisSide,
        imageData,
        imageName,
        isAnalyzing,
        imageReport,
        startImageAnalysis,
        fileInputRef,
        handleFileInput,
        handleDrop,
        dragOver,
        setDragOver,
        timeframe,
      } = props;

      const displaySymbolPrice = formatPrice(analysisSymbol, Number(analysisPrice || 0));

      return (
        <div className="card">
          <div className="card-inner">
            <div className="section-title">
              <div>
                <h2>AI画像チャート分析</h2>
                <p className="muted">画像ファイル選択、ドラッグ&ドロップ、Ctrl+V / Cmd+V貼り付けに対応しています。</p>
              </div>
              <span className="plan-badge">貼り付け対応</span>
            </div>

            <div className="select-row">
              <div className="field">
                <label>画像内の銘柄</label>
                <select value={analysisSymbol} onChange={(event) => setAnalysisSymbol(event.target.value)}>
                  {ALL_SYMBOLS.map((item) => (
                    <option key={item} value={item}>{item}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>分析基準価格</label>
                <input
                  type="number"
                  step="0.01"
                  value={analysisPrice}
                  onChange={(event) => setAnalysisPrice(event.target.value)}
                />
              </div>
              <div className="field">
                <label>売買判断</label>
                <select value={analysisSide} onChange={(event) => setAnalysisSide(event.target.value)}>
                  <option value="auto">時間足から自動</option>
                  <option value="UP">Buy（買い）</option>
                  <option value="DOWN">Sell（売り）</option>
                  <option value="WAIT">Wait（見送り）</option>
                </select>
              </div>
            </div>

            <div
              className={`upload-zone ${dragOver ? "drag-over" : ""}`}
              onDragOver={(event) => {
                event.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={handleDrop}
              tabIndex="0"
            >
              <input ref={fileInputRef} type="file" accept="image/*" onChange={handleFileInput} />
              {imageData ? (
                <>
                  <img className="preview" src={imageData} alt="貼り付けまたはアップロードされたチャート" />
                  <p className="muted">{imageName || "貼り付け画像"} / 分析対象 {analysisSymbol} / 基準価格 {displaySymbolPrice}</p>
                </>
              ) : (
                <>
                  <h3>チャート画像をここへ貼り付け</h3>
                  <p className="muted">この枠をクリックしてからCtrl+V / Cmd+V、またはスクリーンショット画像をドラッグ&ドロップしてください。</p>
                </>
              )}
              <button className="ghost-button" onClick={() => fileInputRef.current?.click()}>
                画像ファイルを選択
              </button>
            </div>

            <div style={{ marginTop: 12 }}>
              <button className="primary-button" onClick={startImageAnalysis} disabled={isAnalyzing}>
                {isAnalyzing ? "AIがチャートの形状を分析中..." : "チャート画像をアップロードしてAI分析"}
              </button>
            </div>

            {isAnalyzing && (
              <p className="notice" style={{ marginTop: 12 }}>AIがチャートの形状を分析中...</p>
            )}

            {imageReport?.error && (
              <p className="notice" style={{ marginTop: 12 }}>{imageReport.error}</p>
            )}

            {imageReport && !imageReport.error && (
              <AnalysisReport report={imageReport} />
            )}

            <p className="notice" style={{ marginTop: 12 }}>
              XAUEURはXAUUSD/GOLDと混同しやすいため、このパネルでは分析対象銘柄を明示的に選択できます。
              ファイル名にXAUEURが含まれる場合は自動でXAUEURへ切り替え、初期基準価格は€3500.00を使用します。
            </p>
          </div>
        </div>
      );
    }

    function AnalysisReport({ report }) {
      return (
        <div style={{ marginTop: 14 }}>
          <div className="section-title">
            <h2>疑似AI分析レポート</h2>
            <span className={report.judgment === "Sell" ? "down" : report.judgment === "Wait" ? "wait" : "up"}>
              {report.judgment}（{report.japanese}）
            </span>
          </div>
          <div className="report-grid">
            <div className="report-item">
              <div className="metric-label">分析対象銘柄</div>
              <div className="metric-value">{report.symbol}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">分析対象時間足</div>
              <div className="metric-value">{report.timeframe}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">AI総合判断</div>
              <div className="metric-value">{report.judgment}（{report.japanese}）</div>
            </div>
            <div className="report-item">
              <div className="metric-label">信頼度</div>
              <div className="metric-value">{report.confidence}%</div>
            </div>
            <div className="report-item wide">
              <div className="metric-label">推奨戦略</div>
              <div className="metric-value">{report.strategy}</div>
            </div>
            <div className="report-item wide">
              <div className="metric-label">テクニカル分析コメント</div>
              <p className="muted">{report.technical}</p>
            </div>
            <div className="report-item wide">
              <div className="metric-label">インディケーター総合評価</div>
              <div className="metric-value">{report.indicators.bias} / スコア {report.indicators.score}</div>
              <p className="muted" style={{ marginTop: 8 }}>{report.indicators.summary}</p>
              <div className="grid" style={{ marginTop: 12 }}>
                {report.indicators.items.map((item) => (
                  <div className="metric" key={item.name}>
                    <div className="section-title" style={{ marginBottom: 8 }}>
                      <h3>{item.name}</h3>
                      <span className="plan-badge">重要度 {item.impact}</span>
                    </div>
                    <div className="metric-label">{item.value} / {item.signal}</div>
                    <p className="muted" style={{ marginTop: 6 }}>{item.comment}</p>
                  </div>
                ))}
              </div>
            </div>
            <div className="report-item wide">
              <div className="metric-label">勢い分析・利確精度補正</div>
              <div className="metric-value">勢い {report.momentum.strength} / スコア {report.momentum.score}</div>
              <div className="report-grid" style={{ marginTop: 12 }}>
                <div className="report-item">
                  <div className="metric-label">推定ATR</div>
                  <div className="metric-value">{report.momentum.atrDisplay}</div>
                </div>
                <div className="report-item">
                  <div className="metric-label">伸長係数</div>
                  <div className="metric-value">{report.momentum.extensionMultiplier.toFixed(2)}</div>
                </div>
                <div className="report-item wide">
                  <div className="metric-label">勢いコメント</div>
                  <p className="muted">{report.momentum.impulse}</p>
                </div>
                <div className="report-item wide">
                  <div className="metric-label">利確ゾーン算出根拠</div>
                  <p className="muted">{report.targetRationale}</p>
                </div>
                <div className="report-item wide">
                  <div className="metric-label">過熱・失速リスク</div>
                  <p className="muted">{report.momentum.exhaustionRisk}</p>
                </div>
              </div>
            </div>
            <div className="report-item wide">
              <div className="metric-label">ファンダメンタル分析コメント</div>
              <p className="muted">{report.fundamental}</p>
            </div>
            <div className="report-item wide">
              <div className="metric-label">市場心理分析コメント</div>
              <p className="muted">{report.psychology}</p>
            </div>
            <div className="report-item">
              <div className="metric-label">エントリーゾーン</div>
              <div className="metric-value">{report.entryZone}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">利確目標1</div>
              <div className="metric-value up">{report.target1}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">利確目標2</div>
              <div className="metric-value up">{report.target2}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">損切り価格</div>
              <div className="metric-value down">{report.stop}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">リスクリワード比</div>
              <div className="metric-value">{report.riskReward}</div>
            </div>
            <div className="report-item">
              <div className="metric-label">無効化条件</div>
              <div className="metric-value">{report.invalidation}</div>
            </div>
            <div className="report-item wide">
              <div className="metric-label">注意事項</div>
              <p className="muted">この分析は投資判断の補助情報です。実際の取引では資金管理を徹底し、最終判断はご自身で行ってください。</p>
            </div>
          </div>
        </div>
      );
    }

    function ServiceModal({ service, onClose }) {
      return (
        <div className="modal-backdrop" onClick={onClose}>
          <div className="modal" onClick={(event) => event.stopPropagation()}>
            <div className="card-inner">
              <div className="section-title">
                <div>
                  <span className="plan-badge">{service.plan}</span>
                  <h2 style={{ marginTop: 8 }}>{service.name}</h2>
                </div>
                <button className="nav-icon" onClick={onClose}>×</button>
              </div>
              {service.name === "リスク管理ツール" ? <RiskTool /> : <p className="muted">{service.detail} 現在はモックアップ表示です。</p>}
            </div>
          </div>
        </div>
      );
    }

    function RiskTool() {
      const [balance, setBalance] = useState(1000000);
      const [risk, setRisk] = useState(2);
      const [stopPips, setStopPips] = useState(30);
      const [pipValue, setPipValue] = useState(1000);

      const allowedLoss = balance * (risk / 100);
      const lot = stopPips * pipValue > 0 ? allowedLoss / (stopPips * pipValue) : 0;
      const estimatedPip = pipValue * lot;

      return (
        <div className="grid">
          <div className="risk-grid">
            <NumberField label="口座残高（円）" value={balance} setValue={setBalance} />
            <NumberField label="許容リスク（%）" value={risk} setValue={setRisk} />
            <NumberField label="損切り幅（pips）" value={stopPips} setValue={setStopPips} />
            <NumberField label="1ロットあたりpip価値（円）" value={pipValue} setValue={setPipValue} />
          </div>
          <div className="metric-grid">
            <div className="metric">
              <div className="metric-label">許容損失額</div>
              <div className="metric-value">¥{allowedLoss.toLocaleString("ja-JP", { maximumFractionDigits: 0 })}</div>
            </div>
            <div className="metric">
              <div className="metric-label">推奨ポジションサイズ</div>
              <div className="metric-value">{lot.toFixed(2)} ロット</div>
            </div>
            <div className="metric">
              <div className="metric-label">概算pip価値</div>
              <div className="metric-value">¥{estimatedPip.toLocaleString("ja-JP", { maximumFractionDigits: 0 })}</div>
            </div>
          </div>
        </div>
      );
    }

    function NumberField({ label, value, setValue }) {
      return (
        <div className="field">
          <label>{label}</label>
          <input type="number" value={value} onChange={(event) => setValue(Number(event.target.value))} />
        </div>
      );
    }

    ReactDOM.createRoot(document.getElementById("root")).render(<App />);
  </script>
</body>
</html>
"""

render_python_analysis_panel()

with st.expander("React版フル画面UIを表示", expanded=False):
    components.html(APP_HTML, height=1800, scrolling=True)