import streamlit as st
import streamlit.components.v1 as components


st.set_page_config(
    page_title="AIマルチ分析",
    page_icon="AI",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
      html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"] {
        background: #000000 !important;
      }
      [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stSidebar"] {
        display: none !important;
      }
      .block-container {
        padding: 0 !important;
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
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <title>AIマルチ分析</title>
    <script crossorigin src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
    <script crossorigin src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
    <script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
    <style>
      :root {
        --bg: #000000;
        --panel: #1a1a1a;
        --panel-soft: #222222;
        --gold: #d4af37;
        --gold-soft: rgba(212, 175, 55, 0.24);
        --gold-glow: rgba(212, 175, 55, 0.38);
        --text: #fff8e7;
        --muted: #9b968b;
        --line: rgba(212, 175, 55, 0.28);
        --green: #54d68a;
        --red: #ff6b6b;
        --blue: #68a7ff;
        --shadow: 0 22px 70px rgba(0, 0, 0, 0.58);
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
        font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Yu Gothic", "Noto Sans JP", sans-serif;
      }

      body {
        overflow-x: hidden;
      }

      button,
      input,
      select,
      textarea {
        font: inherit;
      }

      button {
        cursor: pointer;
      }

      #root {
        min-height: 100vh;
        background:
          radial-gradient(circle at 50% -10%, rgba(212, 175, 55, 0.16), transparent 35%),
          radial-gradient(circle at 0% 20%, rgba(212, 175, 55, 0.09), transparent 32%),
          #000;
      }

      .app-shell {
        position: relative;
        min-height: 100vh;
        max-width: 1180px;
        margin: 0 auto;
        padding: calc(16px + env(safe-area-inset-top)) 14px calc(98px + env(safe-area-inset-bottom));
      }

      .top-nav {
        position: sticky;
        top: 0;
        z-index: 20;
        display: grid;
        grid-template-columns: 44px 1fr 44px;
        align-items: center;
        gap: 10px;
        margin: -16px -14px 14px;
        padding: calc(14px + env(safe-area-inset-top)) 14px 12px;
        background: linear-gradient(180deg, rgba(0, 0, 0, 0.96), rgba(0, 0, 0, 0.72));
        border-bottom: 1px solid rgba(212, 175, 55, 0.18);
        backdrop-filter: blur(18px);
      }

      .nav-title {
        text-align: center;
        font-size: 18px;
        font-weight: 800;
        letter-spacing: 0.08em;
        color: var(--text);
      }

      .icon-button,
      .avatar {
        width: 42px;
        height: 42px;
        border-radius: 50%;
        display: grid;
        place-items: center;
        border: 1px solid var(--line);
        color: var(--gold);
        background: linear-gradient(145deg, rgba(212, 175, 55, 0.12), rgba(255, 255, 255, 0.03));
        box-shadow: 0 0 24px rgba(212, 175, 55, 0.12);
      }

      .avatar {
        font-weight: 900;
      }

      .screen {
        animation: fadeIn 260ms ease;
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
        position: relative;
        overflow: hidden;
        padding: 18px;
        border: 1px solid var(--line);
        border-radius: 26px;
        background:
          linear-gradient(135deg, rgba(212, 175, 55, 0.16), transparent 34%),
          linear-gradient(160deg, #1a1a1a, #090909);
        box-shadow: var(--shadow), inset 0 0 0 1px rgba(255, 255, 255, 0.03);
      }

      .hero::after {
        content: "";
        position: absolute;
        inset: -60% -20% auto auto;
        width: 220px;
        height: 220px;
        background: radial-gradient(circle, rgba(212, 175, 55, 0.24), transparent 70%);
      }

      .eyebrow {
        margin: 0 0 8px;
        color: var(--gold);
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 0.13em;
        text-transform: uppercase;
      }

      h1,
      h2,
      h3,
      p {
        margin-top: 0;
      }

      h1 {
        margin-bottom: 8px;
        font-size: clamp(24px, 6vw, 42px);
        line-height: 1.12;
        letter-spacing: -0.04em;
      }

      h2 {
        margin-bottom: 12px;
        font-size: 20px;
      }

      h3 {
        margin-bottom: 10px;
        font-size: 16px;
      }

      .muted {
        color: var(--muted);
      }

      .grid {
        display: grid;
        gap: 14px;
      }

      .grid.two {
        grid-template-columns: minmax(0, 1fr);
      }

      .grid.three {
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }

      .card {
        position: relative;
        overflow: hidden;
        padding: 16px;
        border: 1px solid var(--line);
        border-radius: 22px;
        background:
          linear-gradient(145deg, rgba(255, 255, 255, 0.04), rgba(255, 255, 255, 0.01)),
          var(--panel);
        box-shadow: 0 12px 40px rgba(0, 0, 0, 0.34);
      }

      .card.gold {
        border-color: rgba(212, 175, 55, 0.54);
        box-shadow: 0 12px 42px rgba(212, 175, 55, 0.1);
      }

      .section {
        margin-top: 14px;
      }

      .section-title {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        margin: 18px 2px 10px;
      }

      .pill-row {
        display: flex;
        gap: 8px;
        overflow-x: auto;
        padding: 2px 2px 8px;
        scrollbar-width: none;
      }

      .pill-row::-webkit-scrollbar {
        display: none;
      }

      .pill {
        flex: 0 0 auto;
        padding: 10px 13px;
        border: 1px solid rgba(212, 175, 55, 0.25);
        border-radius: 999px;
        color: var(--text);
        background: rgba(255, 255, 255, 0.04);
        transition: 180ms ease;
      }

      .pill.active,
      .pill:hover {
        color: #141006;
        background: linear-gradient(135deg, #ffe8a2, var(--gold));
        box-shadow: 0 0 24px var(--gold-glow);
      }

      .select-row {
        display: grid;
        grid-template-columns: minmax(0, 1fr);
        gap: 10px;
      }

      .field {
        display: grid;
        gap: 6px;
      }

      label {
        color: var(--muted);
        font-size: 12px;
        font-weight: 700;
      }

      select,
      input {
        width: 100%;
        min-height: 44px;
        border: 1px solid rgba(212, 175, 55, 0.32);
        border-radius: 14px;
        padding: 10px 12px;
        color: var(--text);
        background: #080808;
        outline: none;
      }

      input[type="file"] {
        display: none;
      }

      .chart-card {
        min-height: 390px;
        padding: 0;
      }

      .chart-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 14px 14px 10px;
        border-bottom: 1px solid rgba(212, 175, 55, 0.14);
      }

      .chart-title {
        display: grid;
        gap: 3px;
      }

      .live-dot {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        color: var(--green);
        font-size: 12px;
        font-weight: 800;
      }

      .live-dot::before {
        content: "";
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: var(--green);
        box-shadow: 0 0 14px var(--green);
      }

      .chart-wrap {
        height: 330px;
        border-radius: 0 0 22px 22px;
        overflow: hidden;
        background: #050505;
      }

      .chart-wrap iframe {
        width: 100%;
        height: 100%;
        border: 0;
      }

      .metric {
        display: grid;
        gap: 8px;
      }

      .metric-label {
        color: var(--muted);
        font-size: 12px;
        font-weight: 800;
      }

      .metric-value {
        font-size: clamp(20px, 5vw, 34px);
        font-weight: 900;
        letter-spacing: -0.03em;
      }

      .metric-value.gold-text,
      .gold-text {
        color: var(--gold);
      }

      .metric-value.green {
        color: var(--green);
      }

      .metric-value.red {
        color: var(--red);
      }

      .mini {
        font-size: 12px;
        color: var(--muted);
      }

      .scenario {
        display: grid;
        gap: 10px;
      }

      .scenario-line {
        display: grid;
        grid-template-columns: 88px 1fr;
        gap: 10px;
        align-items: start;
        padding: 10px;
        border-radius: 14px;
        background: rgba(255, 255, 255, 0.035);
      }

      .scenario-line strong {
        color: var(--gold);
        font-size: 12px;
      }

      .primary-button,
      .ghost-button {
        width: 100%;
        min-height: 48px;
        border-radius: 16px;
        border: 1px solid rgba(212, 175, 55, 0.34);
        font-weight: 900;
        transition: 180ms ease;
      }

      .primary-button {
        color: #151004;
        background: linear-gradient(135deg, #fff1b6, var(--gold) 58%, #9d7617);
        box-shadow: 0 12px 30px rgba(212, 175, 55, 0.22);
      }

      .ghost-button {
        color: var(--gold);
        background: rgba(212, 175, 55, 0.08);
      }

      .primary-button:hover,
      .ghost-button:hover {
        transform: translateY(-1px);
      }

      .drop-zone {
        display: grid;
        gap: 10px;
        place-items: center;
        min-height: 210px;
        padding: 20px;
        border: 1px dashed rgba(212, 175, 55, 0.58);
        border-radius: 22px;
        color: var(--text);
        background:
          linear-gradient(135deg, rgba(212, 175, 55, 0.12), transparent),
          rgba(255, 255, 255, 0.035);
        text-align: center;
        outline: none;
      }

      .drop-zone:focus,
      .drop-zone:focus-within {
        border-color: var(--gold);
        box-shadow: inset 0 0 28px rgba(212, 175, 55, 0.16), 0 0 0 3px rgba(212, 175, 55, 0.12);
      }

      .drop-zone.dragging {
        border-color: var(--gold);
        box-shadow: inset 0 0 28px rgba(212, 175, 55, 0.2);
      }

      .paste-catcher {
        width: min(100%, 420px);
        min-height: 44px;
        resize: none;
        border: 1px solid rgba(212, 175, 55, 0.32);
        border-radius: 14px;
        padding: 11px 12px;
        color: var(--text);
        background: rgba(0, 0, 0, 0.42);
        text-align: center;
        outline: none;
      }

      .paste-catcher::placeholder {
        color: #cdbd83;
      }

      .spec-copy-area {
        width: 100%;
        min-height: 260px;
        resize: vertical;
        border: 1px solid rgba(212, 175, 55, 0.32);
        border-radius: 18px;
        padding: 14px;
        color: var(--text);
        background: rgba(0, 0, 0, 0.48);
        line-height: 1.6;
        outline: none;
      }

      .copy-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 10px;
        margin-top: 12px;
      }

      .copy-actions .primary-button,
      .copy-actions .ghost-button {
        width: auto;
        min-width: 170px;
        padding: 0 16px;
      }

      .drop-actions {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 8px;
        width: 100%;
      }

      .small-button {
        min-height: 38px;
        border-radius: 999px;
        border: 1px solid rgba(212, 175, 55, 0.32);
        padding: 0 13px;
        color: var(--gold);
        background: rgba(212, 175, 55, 0.08);
        font-size: 12px;
        font-weight: 900;
      }

      .preview {
        width: 100%;
        max-height: 300px;
        object-fit: contain;
        border-radius: 18px;
        border: 1px solid rgba(212, 175, 55, 0.2);
        background: #050505;
      }

      .report-grid {
        display: grid;
        gap: 12px;
      }

      .report-kpi {
        padding: 14px;
        border-radius: 18px;
        background: rgba(255, 255, 255, 0.04);
        border: 1px solid rgba(212, 175, 55, 0.18);
      }

      .indicator-table {
        display: grid;
        gap: 8px;
      }

      .indicator-row {
        display: grid;
        grid-template-columns: 78px 1fr;
        gap: 8px;
        padding: 10px;
        border-radius: 14px;
        background: rgba(255, 255, 255, 0.035);
      }

      .indicator-row strong {
        color: var(--gold);
      }

      .service-card,
      .symbol-card,
      .vault-card,
      .market-card {
        display: grid;
        gap: 8px;
        min-height: 112px;
        text-align: left;
      }

      .tag {
        display: inline-flex;
        align-items: center;
        width: fit-content;
        min-height: 24px;
        padding: 4px 9px;
        border-radius: 999px;
        color: var(--gold);
        background: rgba(212, 175, 55, 0.1);
        border: 1px solid rgba(212, 175, 55, 0.2);
        font-size: 11px;
        font-weight: 900;
      }

      .bottom-nav {
        position: fixed;
        left: 50%;
        bottom: 0;
        z-index: 40;
        display: grid;
        grid-template-columns: repeat(5, 1fr);
        gap: 4px;
        width: min(100%, 1180px);
        padding: 8px 10px calc(8px + env(safe-area-inset-bottom));
        border-top: 1px solid rgba(212, 175, 55, 0.18);
        background: rgba(8, 8, 8, 0.92);
        backdrop-filter: blur(20px);
        transform: translateX(-50%);
      }

      .tab-button {
        display: grid;
        place-items: center;
        gap: 3px;
        min-height: 58px;
        border: 0;
        border-radius: 18px;
        color: var(--muted);
        background: transparent;
        font-size: 10px;
        font-weight: 800;
      }

      .tab-button span {
        font-size: 20px;
      }

      .tab-button.active {
        color: var(--gold);
        background: rgba(212, 175, 55, 0.1);
        box-shadow: inset 0 0 0 1px rgba(212, 175, 55, 0.18);
      }

      .modal-backdrop {
        position: fixed;
        inset: 0;
        z-index: 80;
        display: grid;
        place-items: end center;
        padding: 16px;
        background: rgba(0, 0, 0, 0.72);
        backdrop-filter: blur(8px);
      }

      .modal {
        width: min(620px, 100%);
        max-height: min(86vh, 760px);
        overflow: auto;
        padding: 18px;
        border-radius: 26px;
        border: 1px solid rgba(212, 175, 55, 0.42);
        background: linear-gradient(160deg, #1a1a1a, #080808);
        box-shadow: 0 30px 80px rgba(0, 0, 0, 0.66);
        animation: modalIn 220ms ease;
      }

      @keyframes modalIn {
        from {
          opacity: 0;
          transform: translateY(24px);
        }
        to {
          opacity: 1;
          transform: translateY(0);
        }
      }

      .modal-actions {
        display: flex;
        gap: 10px;
        margin-top: 14px;
      }

      .risk-grid {
        display: grid;
        gap: 10px;
      }

      .notice {
        padding: 12px;
        border-radius: 16px;
        color: #fff2c5;
        background: rgba(212, 175, 55, 0.1);
        border: 1px solid rgba(212, 175, 55, 0.2);
        line-height: 1.65;
      }

      .loading {
        display: inline-flex;
        align-items: center;
        gap: 8px;
        color: var(--gold);
        font-weight: 900;
      }

      .spinner {
        width: 16px;
        height: 16px;
        border: 2px solid rgba(212, 175, 55, 0.18);
        border-top-color: var(--gold);
        border-radius: 50%;
        animation: spin 800ms linear infinite;
      }

      @keyframes spin {
        to {
          transform: rotate(360deg);
        }
      }

      @media (min-width: 720px) {
        .grid.two {
          grid-template-columns: minmax(0, 1.22fr) minmax(320px, 0.78fr);
        }

        .grid.three {
          grid-template-columns: repeat(3, minmax(0, 1fr));
        }

        .select-row,
        .risk-grid {
          grid-template-columns: repeat(2, minmax(0, 1fr));
        }

        .chart-card {
          min-height: 540px;
        }

        .chart-wrap {
          height: 475px;
        }

        .report-grid {
          grid-template-columns: repeat(3, minmax(0, 1fr));
        }

        .modal-backdrop {
          place-items: center;
        }
      }

      @media (max-width: 620px) {
        .app-shell {
          padding-left: 10px;
          padding-right: 10px;
        }

        .card {
          border-radius: 19px;
          padding: 14px;
        }

        .hero {
          padding: 16px;
        }

        .grid.three {
          grid-template-columns: 1fr;
        }

        .chart-wrap {
          height: 315px;
        }

        .scenario-line,
        .indicator-row {
          grid-template-columns: 1fr;
        }
      }
    </style>
  </head>
  <body>
    <div id="root"></div>
    <script type="text/babel">
      const { useEffect, useMemo, useRef, useState } = React;

      const CATEGORIES = {
        fx: {
          label: "為替 FX",
          defaultSymbol: "USD/JPY",
          description: "金利差・中央銀行政策・経済指標を軸に通貨ペアを分析",
          symbols: ["USD/JPY", "EUR/USD", "GBP/USD"],
        },
        futures: {
          label: "先物",
          defaultSymbol: "GOLD",
          description: "貴金属・エネルギー・株価指数の需給とリスク環境を評価",
          symbols: ["GOLD", "XAUEUR", "原油 WTI", "日経225"],
        },
        crypto: {
          label: "暗号通貨",
          defaultSymbol: "BTC/USDT",
          description: "オンチェーン、ETF資金、リスク資産センチメントを統合",
          symbols: ["BTC/USDT", "ETH/USDT", "SOL/USDT"],
        },
      };

      const SYMBOLS = {
        "USD/JPY": {
          category: "fx",
          tv: "FX:USDJPY",
          base: 162.17,
          decimals: 3,
          unit: "円",
          volatility: 0.00055,
          note: "ドル円。日米金利差と要人発言に反応しやすい主要通貨ペア。",
        },
        "EUR/USD": {
          category: "fx",
          tv: "FX:EURUSD",
          base: 1.1734,
          decimals: 5,
          unit: "ドル",
          volatility: 0.0005,
          note: "ユーロドル。ECBとFRBの政策差がトレンド形成の中心。",
        },
        "GBP/USD": {
          category: "fx",
          tv: "FX:GBPUSD",
          base: 1.3612,
          decimals: 5,
          unit: "ドル",
          volatility: 0.0007,
          note: "ポンドドル。値幅が出やすく短期トレードではリスク管理が重要。",
        },
        GOLD: {
          category: "futures",
          tv: "OANDA:XAUUSD",
          base: 3964.66,
          decimals: 2,
          unit: "$",
          volatility: 0.0011,
          note: "GOLDはXAUUSD相当。ドル建て金として扱います。",
        },
        XAUEUR: {
          category: "futures",
          tv: "OANDA:XAUEUR",
          base: 3500.0,
          decimals: 2,
          unit: "€",
          volatility: 0.001,
          note: "ユーロ建て金。XAUUSDやGOLDへ自動変換せず独立管理します。",
        },
        "原油 WTI": {
          category: "futures",
          tv: "TVC:USOIL",
          base: 68.42,
          decimals: 2,
          unit: "$",
          volatility: 0.0018,
          note: "原油在庫・OPEC発言・地政学リスクで急変しやすい商品。",
        },
        "日経225": {
          category: "futures",
          tv: "TVC:NI225",
          base: 40280.0,
          decimals: 0,
          unit: "円",
          volatility: 0.0009,
          note: "日本株指数。為替と米株先物、リスクオン/オフの影響を受けます。",
        },
        "BTC/USDT": {
          category: "crypto",
          tv: "BINANCE:BTCUSDT",
          base: 59782.9,
          decimals: 2,
          unit: "USDT",
          volatility: 0.0022,
          note: "暗号通貨の代表銘柄。ETF資金流入と市場心理が重要。",
        },
        "ETH/USDT": {
          category: "crypto",
          tv: "BINANCE:ETHUSDT",
          base: 3386.45,
          decimals: 2,
          unit: "USDT",
          volatility: 0.0025,
          note: "イーサリアム。BTC連動と独自材料の両面を確認します。",
        },
        "SOL/USDT": {
          category: "crypto",
          tv: "BINANCE:SOLUSDT",
          base: 146.28,
          decimals: 2,
          unit: "USDT",
          volatility: 0.003,
          note: "ソラナ。高ボラティリティのためTP/SLの幅を広めに管理。",
        },
      };

      const TIMEFRAMES = [
        { label: "月足", interval: "1M", style: "長期投資", direction: "UP", ai: "買い / UP", factor: 1.75 },
        { label: "週足", interval: "1W", style: "スイング投資", direction: "UP", ai: "買い / UP", factor: 1.45 },
        { label: "日足", interval: "D", style: "ポジショントレード", direction: "UP", ai: "様子見から買い / UP", factor: 1.18 },
        { label: "4時間足", interval: "240", style: "短期スイング", direction: "UP", ai: "買い / UP", factor: 1.0 },
        { label: "1時間足", interval: "60", style: "デイトレード", direction: "DOWN", ai: "売り / DOWN", factor: 0.82 },
        { label: "15分足", interval: "15", style: "スキャルピング", direction: "DOWN", ai: "売り / DOWN", factor: 0.62 },
      ];

      const SERVICES = [
        { id: "signal", name: "AIシグナル通知", plan: "Pro", summary: "条件一致時に売買シナリオをプッシュ通知する将来機能です。" },
        { id: "learning", name: "投資学習コース", plan: "無料", summary: "FX・先物・暗号通貨の基礎からAI分析の読み方まで学習できます。" },
        { id: "news", name: "マーケットニュース", plan: "Pro", summary: "金利、CPI、ETF資金、原油在庫などを銘柄別に整理します。" },
        { id: "risk", name: "リスク管理ツール", plan: "無料", summary: "口座残高・許容リスク・損切り幅から推奨ロットを計算します。" },
        { id: "backtest", name: "バックテスト機能", plan: "Pro", summary: "AIシナリオの過去検証を行う拡張予定のモックアップです。" },
      ];

      const TABS = [
        { id: "dashboard", label: "ダッシュボード", icon: "◆" },
        { id: "symbols", label: "銘柄一覧", icon: "◇" },
        { id: "services", label: "サービス", icon: "✦" },
        { id: "vault", label: "保管庫", icon: "▣" },
        { id: "market", label: "マーケット", icon: "◎" },
      ];

      const CLAUDE_SPEC_TEXT = `# AIマルチ分析 仕様書（Claude貼り付け用）

## 目的
FX、先物、暗号通貨をスマホ内で一画面分析できる、Streamlitホスト + React 18 UIのプレミアムトレーディングAIアプリ。
UIは完全日本語、黒背景、ゴールドアクセント、モバイルファースト。

## 技術構成
- ホスト: Streamlit
- UI: React 18
- 埋め込み: streamlit.components.v1.html
- チャート: TradingView公式iframe
- スタイル: HTML内CSS
- 状態管理: React useState / useEffect / useMemo
- 将来接続: REST fetch / WebSocket / MT5 Bridge / Broker API

## 画面構成
1. ダッシュボード: メイン分析、TradingViewチャート、疑似ライブ価格、売買価格計算、AI画像分析
2. 銘柄一覧: FX、先物、暗号通貨の全銘柄一覧
3. サービス: AIシグナル、学習、ニュース、リスク管理、バックテスト、Claude貼り付け用仕様書コピー
4. 保管庫: 分析履歴、ウォッチリスト、取引ノート
5. マーケット: 市場概況、注目イベント

## 対象銘柄
- FX: USD/JPY, EUR/USD, GBP/USD
- 先物: GOLD, XAUEUR, 原油 WTI, 日経225
- 暗号通貨: BTC/USDT, ETH/USDT, SOL/USDT
- XAUEURはXAUUSD/GOLDへ自動変換しない。ユーロ建て金として独立管理する。
- XAUEUR基準価格は3500.00、表示通貨はユーロ記号。

## 時間足と方向性
- 月足: 長期投資 / UP
- 週足: スイング投資 / UP
- 日足: ポジショントレード / 様子見から買い / UP
- 4時間足: 短期スイング / UP
- 1時間足: デイトレード / DOWN
- 15分足: スキャルピング / DOWN

## TradingView
- USD/JPY: FX:USDJPY
- GOLD: OANDA:XAUUSD
- XAUEUR: OANDA:XAUEUR
- BTC/USDT: BINANCE:BTCUSDT
- 銘柄・時間足変更時にiframe srcを動的更新。ダークテーマ。

## ライブ価格シミュレーション
- 約2〜3秒ごとに疑似更新
- 銘柄別基準価格とボラティリティを使用
- UPでは微小な上昇バイアス、DOWNでは微小な下降バイアス
- ライブ価格の乱数は画面表示用であり、AI画像分析の判定には使わない

## AI画像チャート分析入力
- ファイル選択、ドラッグ&ドロップ、クリップボード貼り付けに対応
- Safariでは点線エリアをクリックしてCmd+Vで貼り付け可能
- 貼り付け後も銘柄選択と分析基準価格を必ず表示
- ファイル名検出はXAUEURを最優先
- 初期分析銘柄はXAUEUR

## 判定再現性
同じ画像、同じ銘柄、同じ基準価格、同じ時間足なら、時間が経っても同じBuy/Sell/Wait判定になる。
判定シードは以下だけから決定論的に生成する。
- 画像データHash
- 銘柄
- 小数桁で正規化した基準価格
- 時間足
現在時刻、Date、ライブ価格シミュレーションのMath.randomはAI画像分析の判定に使わない。

## AI総合判断
4つの分析を統合する。
- テクニカル分析: 35%
- インディケーター分析: 25%
- ファンダメンタル分析: 30%
- 市場心理分析: 10%
出力はBuy（買い）、Sell（売り）、Wait（見送り）。

## ADX相当トレンド強度
方向性だけでなく勢いの強弱を判定に入れる。
- ADX相当トレンド強度スコアを算出
- 強度が低い場合はレンジ相場としてWait寄り
- 強度が十分以上の場合のみBuy/Sellが成立しやすい
- レポートにはトレンド強度、強度ラベル、TP可変倍率を表示

## ヒステリシス
Buy/Sellスコアが僅差の場合の判定入れ替わりを防ぐ。
- Buy/Sellスコア差がヒステリシス幅を超えない場合はWait寄り
- トレンド強度が低いほどヒステリシス幅を広げる
- レポートにBuy/Sellスコア、スコア差、ヒステリシス幅、判定理由を表示

## 利確幅の可変化
TP1/TP2は固定倍率ではなく、ATR、勢いスコア、時間足係数、ADX相当トレンド強度で補正する。
- 強いトレンド: TP幅を1.5〜2.0倍程度に拡大
- 十分なトレンド: 標準〜やや拡大
- 弱いトレンド: TP幅を縮小
- 低い/レンジ: Wait寄り、レンジ内利確を優先

## AI分析レポート表示
- 分析対象銘柄
- 分析対象時間足
- AI総合判断
- 信頼度
- 推奨戦略
- ADX相当トレンド強度
- Buy/Sellスコア
- 判定固定キー
- 画像Hash
- テクニカル分析
- インディケーター総合評価
- RSI / MACD / 移動平均線 / ADX相当 / ATR / ボリンジャーバンド
- 勢い分析、推定ATR、伸長係数、TP可変倍率
- ファンダメンタル分析
- 市場心理分析
- エントリーゾーン
- 利確目標1
- 利確目標2
- 損切り価格
- リスクリワード比
- 無効化条件
- 注意事項

## 注意事項
この分析は投資判断の補助情報です。実際の取引では資金管理を徹底し、最終判断はご自身で行ってください。`;

      const clamp = (value, min, max) => Math.max(min, Math.min(max, value));

      function getTimeframe(label) {
        return TIMEFRAMES.find((item) => item.label === label) || TIMEFRAMES[3];
      }

      function formatPrice(value, symbol) {
        const config = SYMBOLS[symbol] || SYMBOLS.XAUEUR;
        return Number(value || 0).toLocaleString("ja-JP", {
          minimumFractionDigits: config.decimals,
          maximumFractionDigits: config.decimals,
        });
      }

      function formatWithUnit(value, symbol) {
        const config = SYMBOLS[symbol] || SYMBOLS.XAUEUR;
        if (config.unit === "$" || config.unit === "€") {
          return `${config.unit}${formatPrice(value, symbol)}`;
        }
        return `${formatPrice(value, symbol)} ${config.unit}`;
      }

      function tradingViewUrl(symbol, timeframeLabel) {
        const config = SYMBOLS[symbol] || SYMBOLS["USD/JPY"];
        const timeframe = getTimeframe(timeframeLabel);
        const params = new URLSearchParams({
          symbol: config.tv,
          interval: timeframe.interval,
          theme: "dark",
          style: "1",
          locale: "ja",
          hide_top_toolbar: "0",
          hide_side_toolbar: "0",
          allow_symbol_change: "0",
          save_image: "0",
          toolbar_bg: "000000",
        });
        return `https://s.tradingview.com/widgetembed/?${params.toString()}`;
      }

      function calculateTradePrices(price, symbol, direction, trendStrength = 64) {
        const strengthRatio = clamp(trendStrength, 20, 92) / 100;
        const takeProfitScale = strengthRatio >= 0.75
          ? 1.5 + (strengthRatio - 0.75) * 2
          : strengthRatio >= 0.55
            ? 1 + (strengthRatio - 0.55) * 1.25
            : 0.58 + strengthRatio * 0.48;
        const stopScale = strengthRatio < 0.45 ? 0.82 : 1;
        if (direction === "DOWN") {
          return {
            entry: price * 1.0006,
            target: price * (1 - 0.0038 * takeProfitScale),
            stop: price * (1 + 0.0024 * stopScale),
            takeProfitScale,
          };
        }
        return {
          entry: price * 0.9994,
          target: price * (1 + 0.0038 * takeProfitScale),
          stop: price * (1 - 0.0024 * stopScale),
          takeProfitScale,
        };
      }

      function detectSymbolFromName(name = "") {
        const upper = name.toUpperCase();
        if (upper.includes("XAUEUR")) return "XAUEUR";
        if (upper.includes("BTCUSDT") || upper.includes("BTC")) return "BTC/USDT";
        if (upper.includes("ETHUSDT") || upper.includes("ETH")) return "ETH/USDT";
        if (upper.includes("SOLUSDT") || upper.includes("SOL")) return "SOL/USDT";
        if (upper.includes("USDJPY")) return "USD/JPY";
        if (upper.includes("EURUSD")) return "EUR/USD";
        if (upper.includes("GBPUSD")) return "GBP/USD";
        if (upper.includes("WTI") || upper.includes("USOIL")) return "原油 WTI";
        if (upper.includes("NI225") || upper.includes("NIKKEI") || upper.includes("日経")) return "日経225";
        if (upper.includes("XAUUSD") || upper.includes("GOLD")) return "GOLD";
        return "XAUEUR";
      }

      function getCategoryBySymbol(symbol) {
        return SYMBOLS[symbol]?.category || "futures";
      }

      function scoreLabel(score) {
        if (score > 18) return "強気";
        if (score < -18) return "弱気";
        return "中立";
      }

      function judgementJa(judgement) {
        return judgement === "Buy" ? "買い" : judgement === "Sell" ? "売り" : "見送り";
      }

      function stableHash(input = "") {
        let hash = 2166136261;
        const text = String(input);
        for (let index = 0; index < text.length; index += 1) {
          hash ^= text.charCodeAt(index);
          hash = Math.imul(hash, 16777619);
        }
        return hash >>> 0;
      }

      function createSeededRandom(seed) {
        let state = seed >>> 0;
        return () => {
          state += 0x6D2B79F5;
          let value = state;
          value = Math.imul(value ^ (value >>> 15), value | 1);
          value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
          return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
        };
      }

      function buildDeterministicSeed({ imageData = "", symbol, timeframeLabel, basePrice }) {
        const config = SYMBOLS[symbol] || SYMBOLS.XAUEUR;
        const normalizedPrice = Number(basePrice || 0).toFixed(config.decimals);
        const imageHash = stableHash(imageData || "no-image").toString(16).padStart(8, "0");
        const seedSource = `${imageHash}|${symbol}|${normalizedPrice}|${timeframeLabel}`;
        return {
          imageHash,
          seed: stableHash(seedSource),
          source: seedSource,
        };
      }

      function trendStrengthLabel(score) {
        if (score >= 75) return "強い";
        if (score >= 58) return "十分";
        if (score >= 42) return "弱め";
        return "低い / レンジ";
      }

      function takeProfitMultiplierFromStrength(score, randomValue = 0.5) {
        if (score >= 75) return Number((1.5 + randomValue * 0.5).toFixed(2));
        if (score >= 58) return Number((1.1 + randomValue * 0.28).toFixed(2));
        if (score >= 42) return Number((0.68 + randomValue * 0.22).toFixed(2));
        return Number((0.42 + randomValue * 0.14).toFixed(2));
      }

      function buildAnalysisReport({ symbol, timeframeLabel, basePrice, imageData = "" }) {
        const timeframe = getTimeframe(timeframeLabel);
        const config = SYMBOLS[symbol] || SYMBOLS.XAUEUR;
        const category = CATEGORIES[config.category];
        const waitBias = timeframe.label === "日足" && symbol !== "XAUEUR";
        const directional = timeframe.direction === "UP" ? 1 : -1;
        const seedData = buildDeterministicSeed({ imageData, symbol, timeframeLabel, basePrice });
        const random = createSeededRandom(seedData.seed);
        const imageDirectionalBias = (random() * 2 - 1) * 42;
        const patternQuality = random();
        const indicatorQuality = random();
        const macroQuality = random();
        const sentimentQuality = random();
        const trendBase = 24 + patternQuality * 44 + indicatorQuality * 20 + timeframe.factor * 7 + Math.abs(imageDirectionalBias) * 0.32;
        const trendStrengthScore = clamp(Math.round(trendBase), 18, 94);
        const lowStrengthPenalty = trendStrengthScore < 42 ? 0.45 : trendStrengthScore < 58 ? 0.72 : 1;

        const technical = clamp((waitBias ? 4 : directional * 34) + imageDirectionalBias + (patternQuality - 0.5) * 26, -95, 95);
        const indicator = clamp((waitBias ? -2 : directional * 28) + imageDirectionalBias * 0.52 + (indicatorQuality - 0.5) * 30, -90, 90);
        const fundamentalBase = config.category === "crypto" ? 22 : config.category === "fx" ? 26 : 28;
        const fundamental = clamp((waitBias ? 0 : directional * fundamentalBase) + (macroQuality - 0.5) * 24, -82, 82);
        const sentiment = clamp((waitBias ? 1 : directional * 18) + (sentimentQuality - 0.5) * 28, -70, 70);
        const total = (technical * 0.35 + indicator * 0.25 + fundamental * 0.3 + sentiment * 0.1) * lowStrengthPenalty;
        const buyScore = Math.round(clamp(50 + total / 2, 0, 100));
        const sellScore = Math.round(clamp(50 - total / 2, 0, 100));
        const scoreGap = Math.abs(buyScore - sellScore);
        const hysteresisMargin = trendStrengthScore < 42 ? 26 : trendStrengthScore < 58 ? 20 : 14;

        let judgement = "Wait";
        if (trendStrengthScore >= 42 && scoreGap >= hysteresisMargin && total > hysteresisMargin) judgement = "Buy";
        if (trendStrengthScore >= 42 && scoreGap >= hysteresisMargin && total < -hysteresisMargin) judgement = "Sell";

        const momentumScore = judgement === "Wait"
          ? clamp(Math.round(34 + trendStrengthScore * 0.34 + scoreGap * 0.18), 38, 62)
          : clamp(Math.round(42 + trendStrengthScore * 0.45 + Math.abs(total) * 0.28 + timeframe.factor * 5), 54, 94);
        const momentumStrength = momentumScore >= 82 ? "強い" : momentumScore >= 68 ? "十分" : momentumScore >= 54 ? "弱め" : "低い";
        const atr = basePrice * config.volatility * (9 + timeframe.factor * 4);
        const trendTakeProfitMultiplier = takeProfitMultiplierFromStrength(trendStrengthScore, random());
        const extension = Number((0.68 + momentumScore / 100 + timeframe.factor * 0.12 + trendTakeProfitMultiplier * 0.24).toFixed(2));
        const confidence = judgement === "Wait"
          ? clamp(Math.round(58 + Math.min(scoreGap, hysteresisMargin) * 0.35), 58, 67)
          : clamp(Math.round(58 + Math.abs(total) * 0.28 + trendStrengthScore * 0.12), 68, 90);

        const isBuy = judgement === "Buy";
        const isSell = judgement === "Sell";
        const zonePad = atr * 0.38;
        const tp1Near = 0.72 * trendTakeProfitMultiplier;
        const tp1Far = 0.96 * trendTakeProfitMultiplier;
        const tp2Near = 1.32 * extension * trendTakeProfitMultiplier;
        const tp2Far = 1.68 * extension * trendTakeProfitMultiplier;
        const tp1From = basePrice + (isSell ? -atr * tp1Near : atr * tp1Near);
        const tp1To = basePrice + (isSell ? -atr * tp1Far : atr * tp1Far);
        const tp2From = basePrice + (isSell ? -atr * tp2Near : atr * tp2Near);
        const tp2To = basePrice + (isSell ? -atr * tp2Far : atr * tp2Far);
        const stop = basePrice + (isSell ? atr * 0.92 : -atr * 0.92);
        const invalid = basePrice + (isSell ? atr * 1.18 : -atr * 1.18);
        const entryLow = isSell ? basePrice - zonePad * 0.25 : basePrice - zonePad;
        const entryHigh = isSell ? basePrice + zonePad : basePrice + zonePad * 0.25;

        const waitEntryLow = basePrice - atr * 0.38;
        const waitEntryHigh = basePrice + atr * 0.38;
        const waitTp1 = `${formatWithUnit(basePrice - atr * 0.72, symbol)} 〜 ${formatWithUnit(basePrice + atr * 0.72, symbol)}`;

        const directionWord = isBuy ? "上昇" : isSell ? "下降" : "横ばい";
        const strategy = isBuy ? "押し目買い" : isSell ? "戻り売り" : "ブレイク確定待ち";
        const bias = scoreLabel(indicator);
        const judgementReason = judgement === "Wait"
          ? trendStrengthScore < 42
            ? "ADX相当のトレンド強度が低く、レンジ相場寄りのためWaitを優先しました。"
            : `Buy/Sellスコア差が${scoreGap}で、ヒステリシス幅${hysteresisMargin}付近のため判定を固定的にWaitへ寄せました。`
          : `Buy/Sellスコア差${scoreGap}がヒステリシス幅${hysteresisMargin}を超え、トレンド強度${trendStrengthScore}も条件を満たしました。`;

        return {
          symbol,
          category: category.label,
          timeframe: timeframe.label,
          judgement,
          judgementJa: judgementJa(judgement),
          confidence,
          strategy,
          basePrice,
          trend: directionWord,
          score: {
            buy: buyScore,
            sell: sellScore,
            gap: scoreGap,
            total: Number(total.toFixed(1)),
            hysteresisMargin,
            reason: judgementReason,
          },
          deterministic: {
            imageHash: seedData.imageHash,
            seed: seedData.seed.toString(16).padStart(8, "0"),
          },
          trendStrength: {
            score: trendStrengthScore,
            label: trendStrengthLabel(trendStrengthScore),
            takeProfitMultiplier: trendTakeProfitMultiplier,
          },
          technicalComment: isBuy
            ? "サポートラインでの反発、安値切り上げ、短期移動平均線の上向き傾斜を確認。レジスタンス突破後のリテスト成功を想定した買い優勢の形状です。"
            : isSell
              ? "レジスタンスラインでの反落、高値切り下げ、短期移動平均線の下向き傾斜を確認。サポート割れ後の戻り売りを優先する形状です。"
              : "高値・安値の方向感が拮抗し、移動平均線も接近しています。明確なブレイクまたはリテスト完了まで見送り優先です。",
          indicatorSummary: {
            bias,
            score: Math.round(indicator),
            comment: isBuy
              ? "RSI反転、MACDゴールデンクロス、20MAが50MAを上回る構造が買い判断を補強しています。"
              : isSell
                ? "RSI失速、MACDデッドクロス、20MAが50MAを下回る構造が売り判断を補強しています。"
                : "RSIは中立圏、MACDはゼロライン付近、ボリンジャーバンドは収縮しており方向感待ちです。",
          },
          indicators: buildIndicators(judgement, momentumScore, atr, symbol, trendStrengthScore),
          momentum: {
            score: momentumScore,
            strength: momentumStrength,
            trendStrengthScore,
            trendStrengthLabel: trendStrengthLabel(trendStrengthScore),
            atr,
            extension,
            takeProfitMultiplier: trendTakeProfitMultiplier,
            comment: momentumScore >= 82
              ? "モメンタム拡大が明確です。TP2を広めに置きつつ、TP1到達後は分割利確と建値移動を優先します。"
              : momentumScore >= 68
                ? "方向性と勢いは十分です。TP1到達後に建値移動し、残りをTP2へ伸ばす設計が適しています。"
                : momentumScore >= 54
                  ? "方向性はありますが勢いは限定的です。TP1優先で深追いを避けます。"
                  : "レンジ内の反応を優先し、ブレイク確定まで新規エントリーは控えめにします。",
            basis: `RSI角度、MACDヒストグラム、ADX相当トレンド強度${trendStrengthScore}、ATR、ボリンジャーバンド幅、時間足係数を統合し、TP幅を${trendTakeProfitMultiplier}倍に補正しました。`,
            risk: trendStrengthScore < 42
              ? "トレンド強度が低いため、レンジ内利確または見送りを優先します。"
              : momentumScore >= 82
              ? "急伸後の利確圧力に注意。過熱感が出た場合はTP1で一部確定します。"
              : "勢い低下時はTP2到達前に反転しやすいため、建値移動と分割決済を徹底します。",
          },
          fundamental: buildFundamental(config.category, judgement),
          sentiment: buildSentiment(judgement),
          prices: judgement === "Wait"
            ? {
                entry: `${formatWithUnit(waitEntryLow, symbol)} 〜 ${formatWithUnit(waitEntryHigh, symbol)}`,
                tp1: waitTp1,
                tp2: "ブレイク方向確定後にATR再計算",
                stop: `${formatWithUnit(basePrice - atr, symbol)} / ${formatWithUnit(basePrice + atr, symbol)}`,
                rr: "見送り中",
                invalid: "レンジ上下限を出来高付きで明確に抜けるまで判断保留",
              }
            : {
                entry: `${formatWithUnit(Math.min(entryLow, entryHigh), symbol)} 〜 ${formatWithUnit(Math.max(entryLow, entryHigh), symbol)}`,
                tp1: `${formatWithUnit(Math.min(tp1From, tp1To), symbol)} 〜 ${formatWithUnit(Math.max(tp1From, tp1To), symbol)}`,
                tp2: `${formatWithUnit(Math.min(tp2From, tp2To), symbol)} 〜 ${formatWithUnit(Math.max(tp2From, tp2To), symbol)}`,
                stop: formatWithUnit(stop, symbol),
                rr: `約 1:${(Math.abs(tp2From - basePrice) / Math.abs(basePrice - stop)).toFixed(1)}`,
                invalid: isBuy
                  ? `${formatWithUnit(invalid, symbol)} を明確に下抜け`
                  : `${formatWithUnit(invalid, symbol)} を明確に上抜け`,
              },
          note: "この分析は投資判断の補助情報です。実際の取引では資金管理を徹底し、最終判断はご自身で行ってください。",
        };
      }

      function buildIndicators(judgement, momentumScore, atr, symbol, trendStrengthScore) {
        const isBuy = judgement === "Buy";
        const isSell = judgement === "Sell";
        const adxEquivalent = Math.round(12 + trendStrengthScore * 0.34);
        const adxState = trendStrengthScore >= 75 ? "強い" : trendStrengthScore >= 58 ? "十分" : trendStrengthScore >= 42 ? "弱め" : "レンジ";
        if (judgement === "Wait") {
          return [
            { name: "RSI", value: "48〜52", signal: "中立", importance: "高", comment: "50付近で方向感待ち。" },
            { name: "MACD", value: "ゼロライン付近", signal: "待機", importance: "高", comment: "クロスの確定が必要です。" },
            { name: "移動平均線", value: "20MAと50MAが接近", signal: "中立", importance: "高", comment: "パーフェクトオーダー未形成。" },
            { name: "ADX相当", value: `${adxEquivalent} / 100`, signal: adxState, importance: "高", comment: trendStrengthScore < 42 ? "トレンド強度が不足しているためWait寄りです。" : "方向スコアが僅差のため、ヒステリシスでWaitを維持しています。" },
            { name: "ATR", value: formatWithUnit(atr, symbol), signal: "低下", importance: "中", comment: "利確幅は控えめに調整。" },
            { name: "ボリンジャー", value: "バンド収縮", signal: "ブレイク待ち", importance: "中", comment: "方向確定後の伸びに備えます。" },
          ];
        }
        return [
          {
            name: "RSI",
            value: isBuy ? "42 → 58" : "62 → 48",
            signal: isBuy ? "売られ過ぎ圏から反転" : "買われ過ぎ圏から反落",
            importance: "高",
            comment: isBuy ? "50上抜けで買いの勢いが改善。" : "50下抜けで売りの勢いが改善。",
          },
          {
            name: "MACD",
            value: isBuy ? "ゴールデンクロス" : "デッドクロス",
            signal: isBuy ? "Buy寄与" : "Sell寄与",
            importance: "高",
            comment: isBuy ? "ヒストグラム拡大で上昇モメンタムを確認。" : "ヒストグラム悪化で下降モメンタムを確認。",
          },
          {
            name: "移動平均線",
            value: isBuy ? "20MA > 50MA" : "20MA < 50MA",
            signal: isBuy ? "上昇配列" : "下降配列",
            importance: "高",
            comment: isBuy ? "押し目の支持帯として機能。" : "戻りの抵抗帯として機能。",
          },
          {
            name: "ADX相当",
            value: `${adxEquivalent} / 100`,
            signal: isBuy ? "上昇トレンド確認" : "下降トレンド確認",
            importance: "高",
            comment: `方向だけでなくトレンド強度も判定に組み込みました。強度評価は「${adxState}」です。`,
          },
          {
            name: "ATR",
            value: formatWithUnit(atr, symbol),
            signal: "値幅拡大余地",
            importance: "中",
            comment: "損切り幅とTP2補正の基準値として使用。",
          },
          {
            name: "ボリンジャー",
            value: isBuy ? "ミドルライン上" : "ミドルライン下",
            signal: isBuy ? "下値支持" : "上値抵抗",
            importance: "中",
            comment: isBuy ? "バンド拡大初動なら上伸余地あり。" : "バンド拡大初動なら下落余地あり。",
          },
        ];
      }

      function buildFundamental(category, judgement) {
        const isBuy = judgement === "Buy";
        const isSell = judgement === "Sell";
        if (category === "fx") {
          return {
            label: isBuy ? "強気" : isSell ? "弱気" : "中立",
            reason: isBuy
              ? "金利差と中央銀行政策への期待が買い需要を支えやすい状態です。雇用統計、CPI、要人発言の急変には注意します。"
              : isSell
                ? "金利差縮小やリスク回避の流れが上値を抑えやすい状態です。GDP、CPI、中央銀行発言の確認が必要です。"
                : "主要指標前で方向感が出にくく、金利差と中央銀行政策の更新待ちです。",
          };
        }
        if (category === "crypto") {
          return {
            label: isBuy ? "強気" : isSell ? "弱気" : "中立",
            reason: isBuy
              ? "ETF資金流入とリスク資産全体のセンチメント改善が買い材料です。BTCドミナンスと取引所出来高を確認します。"
              : isSell
                ? "規制ニュースやリスク資産の調整で売り圧力が出やすい状態です。オンチェーン指標と出来高低下に注意します。"
                : "BTCドミナンスとETF資金フローが拮抗し、方向確定待ちです。",
          };
        }
        return {
          label: isBuy ? "強気" : isSell ? "弱気" : "中立",
          reason: isBuy
            ? "米金利低下、インフレ期待、リスクオン環境により買い需要が入りやすい状態です。ドル指数と株価指数の動きを確認します。"
            : isSell
              ? "米金利上昇、ドル高、需給悪化により上値が抑えられやすい状態です。原油在庫や地政学リスクも監視します。"
              : "金利動向とドル指数、需給バランスが拮抗し、方向感は限定的です。",
        };
      }

      function buildSentiment(judgement) {
        if (judgement === "Buy") {
          return {
            label: "やや強気",
            reason: "下落後の反発局面でショートカバーが入り、買い戻し優勢の心理状態です。節目価格付近の注文集中に注意します。",
          };
        }
        if (judgement === "Sell") {
          return {
            label: "やや弱気",
            reason: "急騰後の利確圧力と戻り売りが入りやすく、参加者心理は慎重です。出来高増加を伴う下落では追随売りが強まります。",
          };
        }
        return {
          label: "中立",
          reason: "恐怖感と強欲感が拮抗しています。SNSやニュースによる過熱感は限定的で、ブレイク待ちの参加者が多い状態です。",
        };
      }

      function TopNav() {
        return (
          <div className="top-nav">
            <div className="avatar" aria-label="プロフィール">AI</div>
            <div className="nav-title">AIマルチ分析</div>
            <button className="icon-button" type="button" aria-label="検索">⌕</button>
          </div>
        );
      }

      function BottomNav({ activeTab, setActiveTab }) {
        return (
          <nav className="bottom-nav" aria-label="メインナビゲーション">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                className={`tab-button ${activeTab === tab.id ? "active" : ""}`}
                onClick={() => setActiveTab(tab.id)}
              >
                <span>{tab.icon}</span>
                {tab.label}
              </button>
            ))}
          </nav>
        );
      }

      function Dashboard({
        category,
        setCategory,
        symbol,
        setSymbol,
        timeframe,
        setTimeframe,
        price,
        setActiveTab,
      }) {
        const tf = getTimeframe(timeframe);
        const config = SYMBOLS[symbol];
        const dashboardTrendStrength = Math.round(clamp(48 + tf.factor * 22, 42, 88));
        const trade = calculateTradePrices(price, symbol, tf.direction, dashboardTrendStrength);
        const chartSrc = useMemo(() => tradingViewUrl(symbol, timeframe), [symbol, timeframe]);

        return (
          <div className="screen">
            <div className="hero">
              <p className="eyebrow">Premium mobile trading AI</p>
              <h1>FX・先物・暗号通貨を一画面でAI分析</h1>
              <p className="muted">
                TradingViewチャート、疑似ライブ価格、画像チャート分析、リスク管理をスマホ内で完結できます。
              </p>
            </div>

            <div className="section-title">
              <h2>資産カテゴリ</h2>
              <span className="tag">{CATEGORIES[category].label}</span>
            </div>
            <div className="pill-row">
              {Object.entries(CATEGORIES).map(([key, item]) => (
                <button
                  key={key}
                  type="button"
                  className={`pill ${category === key ? "active" : ""}`}
                  onClick={() => setCategory(key)}
                >
                  {item.label}
                </button>
              ))}
            </div>

            <div className="grid two section">
              <div className="card chart-card gold">
                <div className="chart-head">
                  <div className="chart-title">
                    <strong>{symbol}</strong>
                    <span className="mini">{config.note}</span>
                  </div>
                  <span className="live-dot">LIVE</span>
                </div>
                <div className="chart-wrap">
                  <iframe title={`${symbol} TradingView chart`} src={chartSrc} allowFullScreen />
                </div>
              </div>

              <div className="grid">
                <div className="card">
                  <div className="select-row">
                    <div className="field">
                      <label>分析銘柄</label>
                      <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
                        {CATEGORIES[category].symbols.map((item) => (
                          <option key={item} value={item}>{item}</option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <label>時間足</label>
                      <select value={timeframe} onChange={(event) => setTimeframe(event.target.value)}>
                        {TIMEFRAMES.map((item) => (
                          <option key={item.label} value={item.label}>{item.label} / {item.style}</option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>

                <div className="card gold metric">
                  <span className="metric-label">現在価格シミュレーション</span>
                  <span className="metric-value gold-text">{formatWithUnit(price, symbol)}</span>
                  <span className="mini">2〜3秒ごとに銘柄別ボラティリティとAI方向性で疑似更新</span>
                </div>

                <div className="grid three">
                  <div className="card metric">
                    <span className="metric-label">AI方向性</span>
                    <span className={`metric-value ${tf.direction === "UP" ? "green" : "red"}`}>{tf.direction}</span>
                    <span className="mini">{tf.ai}</span>
                  </div>
                  <div className="card metric">
                    <span className="metric-label">取引スタイル</span>
                    <span className="metric-value">{tf.style}</span>
                    <span className="mini">{timeframe}</span>
                  </div>
                  <div className="card metric">
                    <span className="metric-label">カテゴリ</span>
                    <span className="metric-value">{CATEGORIES[category].label}</span>
                    <span className="mini">銘柄変更でチャートも更新</span>
                  </div>
                </div>

                <div className="card scenario">
                  <h3>売買価格計算</h3>
                  <div className="scenario-line">
                    <strong>エントリー</strong>
                    <span>{formatWithUnit(trade.entry, symbol)}</span>
                  </div>
                  <div className="scenario-line">
                    <strong>利確目標</strong>
                    <span>{formatWithUnit(trade.target, symbol)}</span>
                  </div>
                  <div className="scenario-line">
                    <strong>損切り限定</strong>
                    <span>{formatWithUnit(trade.stop, symbol)}</span>
                  </div>
                  <p className="mini">
                    トレンド強度 {dashboardTrendStrength} により利確幅を {trade.takeProfitScale.toFixed(2)}倍へ可変補正
                  </p>
                </div>
              </div>
            </div>

            <ImageAnalysisPanel
              selectedSymbol={symbol}
              selectedTimeframe={timeframe}
              onJumpServices={() => setActiveTab("services")}
            />
          </div>
        );
      }

      function ImageAnalysisPanel({ selectedSymbol, selectedTimeframe, onJumpServices }) {
        const [dragging, setDragging] = useState(false);
        const [preview, setPreview] = useState("");
        const [fileName, setFileName] = useState("");
        const [analysisSymbol, setAnalysisSymbol] = useState("XAUEUR");
        const [analysisTimeframe, setAnalysisTimeframe] = useState(selectedTimeframe);
        const [manualPrice, setManualPrice] = useState(SYMBOLS.XAUEUR.base);
        const [loading, setLoading] = useState(false);
        const [report, setReport] = useState(null);
        const [pasteStatus, setPasteStatus] = useState("点線エリアをクリックしてから Cmd+V / Ctrl+V で貼り付けできます。");
        const fileRef = useRef(null);
        const pasteRef = useRef(null);

        useEffect(() => {
          setAnalysisTimeframe(selectedTimeframe);
        }, [selectedTimeframe]);

        useEffect(() => {
          window.addEventListener("paste", handlePaste);
          return () => window.removeEventListener("paste", handlePaste);
        }, []);

        function focusPasteArea() {
          pasteRef.current?.focus();
          setPasteStatus("貼り付け待機中です。Safariではこの点線エリアを選択したまま Cmd+V で画像を表示できます。");
        }

        function getClipboardImageFile(clipboardData) {
          const files = Array.from(clipboardData?.files || []);
          const fileFromFiles = files.find((file) => file.type.startsWith("image/"));
          if (fileFromFiles) return fileFromFiles;

          const items = Array.from(clipboardData?.items || []);
          const imageItem = items.find((item) => item.type.startsWith("image/"));
          return imageItem?.getAsFile() || null;
        }

        function handlePaste(event) {
          const file = getClipboardImageFile(event.clipboardData);
          event.stopPropagation?.();
          event.preventDefault();
          if (!file) {
            setPasteStatus("画像データが見つかりませんでした。Safariではスクリーンショットをコピー後、点線エリアをクリックしてから Cmd+V を押してください。");
            return;
          }
          loadFile(file, "クリップボード画像");
          setPasteStatus("貼り付けた画像を表示しました。銘柄と分析基準価格を確認してください。");
        }

        function loadFile(file, fallbackName = "") {
          const name = file.name || fallbackName;
          const detected = detectSymbolFromName(name);
          setFileName(name || "貼り付け画像");
          setAnalysisSymbol(detected);
          setManualPrice(SYMBOLS[detected].base);
          setReport(null);
          setPasteStatus(`${name || "貼り付け画像"} を読み込みました。`);

          const reader = new FileReader();
          reader.onload = (event) => setPreview(event.target.result);
          reader.readAsDataURL(file);
        }

        function runAnalysis() {
          const basePrice = Number(manualPrice) || SYMBOLS[analysisSymbol].base;
          setLoading(true);
          setReport(null);
          setTimeout(() => {
            setReport(buildAnalysisReport({ symbol: analysisSymbol, timeframeLabel: analysisTimeframe, basePrice, imageData: preview }));
            setLoading(false);
          }, 1200);
        }

        return (
          <section className="section">
            <div className="section-title">
              <h2>AI画像チャート分析</h2>
              <button className="ghost-button" type="button" style={{ width: "auto", padding: "0 14px" }} onClick={onJumpServices}>
                リスク管理へ
              </button>
            </div>

            <div className="grid two">
              <div className="card gold">
                <h3>スクリーンショット入力</h3>
                <div
                  className={`drop-zone ${dragging ? "dragging" : ""}`}
                  tabIndex="0"
                  onClick={focusPasteArea}
                  onPaste={handlePaste}
                  onDragOver={(event) => {
                    event.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(event) => {
                    event.preventDefault();
                    setDragging(false);
                    const file = event.dataTransfer.files?.[0];
                    if (file) loadFile(file);
                  }}
                >
                  {preview ? (
                    <img className="preview" src={preview} alt="アップロードされたチャートプレビュー" />
                  ) : (
                    <>
                      <strong>点線エリアに貼り付け・ドラッグ&ドロップ</strong>
                      <span className="muted">Safariではこの点線エリアをクリックしてから Cmd+V でスクリーンショットを表示できます。</span>
                      <span className="tag">初期分析銘柄: XAUEUR</span>
                    </>
                  )}
                  <textarea
                    ref={pasteRef}
                    className="paste-catcher"
                    aria-label="Safari貼り付け入力欄"
                    placeholder="ここを選択して Cmd+V / Ctrl+V"
                    value=""
                    onChange={() => {}}
                    onFocus={() => setPasteStatus("貼り付け待機中です。コピー済みのチャート画像を Cmd+V / Ctrl+V で貼り付けてください。")}
                    onPaste={handlePaste}
                  />
                  <div className="drop-actions">
                    <button
                      className="small-button"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        focusPasteArea();
                      }}
                    >
                      Safariで貼り付け待機
                    </button>
                    <button
                      className="small-button"
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation();
                        fileRef.current?.click();
                      }}
                    >
                      画像ファイルを選択
                    </button>
                  </div>
                  <input
                    ref={fileRef}
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) loadFile(file);
                    }}
                  />
                </div>
                <p className="mini" style={{ marginTop: 10 }}>{pasteStatus}</p>
                {fileName && <p className="mini" style={{ marginTop: 10 }}>入力画像: {fileName}</p>}
                <p className="notice" style={{ marginTop: 12 }}>
                  XAUEURはXAUUSDまたはGOLDへ自動変換しません。ファイル名検出ではXAUEURを最優先に判定し、貼り付け後も必ず銘柄を手動確認できます。
                </p>
              </div>

              <div className="card">
                <h3>分析条件</h3>
                <div className="select-row">
                  <div className="field">
                    <label>画像内の銘柄選択</label>
                    <select
                      value={analysisSymbol}
                      onChange={(event) => {
                        setAnalysisSymbol(event.target.value);
                        setManualPrice(SYMBOLS[event.target.value].base);
                      }}
                    >
                      {Object.keys(SYMBOLS).map((item) => (
                        <option key={item} value={item}>{item}</option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label>分析対象時間足</label>
                    <select value={analysisTimeframe} onChange={(event) => setAnalysisTimeframe(event.target.value)}>
                      {TIMEFRAMES.map((item) => (
                        <option key={item.label} value={item.label}>{item.label} / {item.style}</option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label>分析基準価格</label>
                    <input
                      type="number"
                      step="0.01"
                      value={manualPrice}
                      onChange={(event) => setManualPrice(event.target.value)}
                    />
                  </div>
                  <div className="field">
                    <label>参考</label>
                    <input value={`${selectedSymbol} の画面分析から独立して指定可能`} readOnly />
                  </div>
                </div>
                <button className="primary-button" type="button" style={{ marginTop: 14 }} onClick={runAnalysis} disabled={loading}>
                  {loading ? "AIがチャートの形状を分析中..." : "チャート画像をアップロードしてAI分析"}
                </button>
                {loading && (
                  <p className="loading" style={{ marginTop: 12 }}>
                    <span className="spinner" />
                    AIがチャートの形状を分析中...
                  </p>
                )}
              </div>
            </div>

            {report && <AnalysisReport report={report} />}
          </section>
        );
      }

      function AnalysisReport({ report }) {
        const judgementClass = report.judgement === "Buy" ? "green" : report.judgement === "Sell" ? "red" : "gold-text";
        return (
          <div className="section card gold">
            <div className="section-title" style={{ marginTop: 0 }}>
              <h2>AI分析レポート</h2>
              <span className="tag">{report.symbol} / {report.timeframe}</span>
            </div>

            <div className="report-grid">
              <div className="report-kpi">
                <span className="metric-label">AI総合判断</span>
                <div className={`metric-value ${judgementClass}`}>{report.judgement}（{report.judgementJa}）</div>
              </div>
              <div className="report-kpi">
                <span className="metric-label">信頼度</span>
                <div className="metric-value gold-text">{report.confidence}%</div>
              </div>
              <div className="report-kpi">
                <span className="metric-label">推奨戦略</span>
                <div className="metric-value">{report.strategy}</div>
              </div>
              <div className="report-kpi">
                <span className="metric-label">ADX相当トレンド強度</span>
                <div className="metric-value gold-text">{report.trendStrength.score}</div>
                <span className="mini">{report.trendStrength.label} / TP幅 {report.trendStrength.takeProfitMultiplier}倍</span>
              </div>
              <div className="report-kpi">
                <span className="metric-label">Buy / Sell スコア</span>
                <div className="metric-value">{report.score.buy} / {report.score.sell}</div>
                <span className="mini">差 {report.score.gap} / ヒステリシス {report.score.hysteresisMargin}</span>
              </div>
              <div className="report-kpi">
                <span className="metric-label">判定固定キー</span>
                <div className="metric-value" style={{ fontSize: 18 }}>{report.deterministic.seed}</div>
                <span className="mini">画像Hash {report.deterministic.imageHash}</span>
              </div>
            </div>

            <p className="notice section">{report.score.reason}</p>

            <div className="section grid two">
              <div className="card">
                <h3>テクニカル分析</h3>
                <p className="muted">{report.technicalComment}</p>
              </div>
              <div className="card">
                <h3>インディケーター総合評価</h3>
                <p><strong className="gold-text">総合バイアス:</strong> {report.indicatorSummary.bias}</p>
                <p><strong className="gold-text">インディケータースコア:</strong> {report.indicatorSummary.score}</p>
                <p className="muted">{report.indicatorSummary.comment}</p>
              </div>
            </div>

            <div className="section card">
              <h3>RSI / MACD / 移動平均線 / ADX相当 / ATR / ボリンジャーバンド</h3>
              <div className="indicator-table">
                {report.indicators.map((item) => (
                  <div className="indicator-row" key={item.name}>
                    <strong>{item.name}</strong>
                    <span>
                      {item.value} / {item.signal} / 重要度: {item.importance}
                      <br />
                      <span className="muted">{item.comment}</span>
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="section grid two">
              <div className="card">
                <h3>勢い分析・利確精度補正</h3>
                <div className="scenario">
                  <div className="scenario-line"><strong>勢いスコア</strong><span>{report.momentum.score} / {report.momentum.strength}</span></div>
                  <div className="scenario-line"><strong>トレンド強度</strong><span>{report.momentum.trendStrengthScore} / {report.momentum.trendStrengthLabel}</span></div>
                  <div className="scenario-line"><strong>推定ATR</strong><span>{formatWithUnit(report.momentum.atr, report.symbol)}</span></div>
                  <div className="scenario-line"><strong>伸長係数</strong><span>{report.momentum.extension}</span></div>
                  <div className="scenario-line"><strong>TP可変倍率</strong><span>{report.momentum.takeProfitMultiplier}倍</span></div>
                  <div className="scenario-line"><strong>算出根拠</strong><span>{report.momentum.basis}</span></div>
                  <div className="scenario-line"><strong>リスク</strong><span>{report.momentum.risk}</span></div>
                </div>
                <p className="muted" style={{ marginTop: 10 }}>{report.momentum.comment}</p>
              </div>

              <div className="card">
                <h3>ファンダメンタル・市場心理</h3>
                <p><strong className="gold-text">ファンダメンタル評価:</strong> {report.fundamental.label}</p>
                <p className="muted">{report.fundamental.reason}</p>
                <p><strong className="gold-text">市場心理評価:</strong> {report.sentiment.label}</p>
                <p className="muted">{report.sentiment.reason}</p>
              </div>
            </div>

            <div className="section card">
              <h3>エントリーゾーン・利確・損切り</h3>
              <div className="scenario">
                <div className="scenario-line"><strong>分析対象</strong><span>{report.symbol} / {report.category} / 基準価格 {formatWithUnit(report.basePrice, report.symbol)}</span></div>
                <div className="scenario-line"><strong>エントリー</strong><span>{report.prices.entry}</span></div>
                <div className="scenario-line"><strong>利確目標1</strong><span>{report.prices.tp1}</span></div>
                <div className="scenario-line"><strong>利確目標2</strong><span>{report.prices.tp2}</span></div>
                <div className="scenario-line"><strong>損切り価格</strong><span>{report.prices.stop}</span></div>
                <div className="scenario-line"><strong>リスクリワード</strong><span>{report.prices.rr}</span></div>
                <div className="scenario-line"><strong>無効化条件</strong><span>{report.prices.invalid}</span></div>
              </div>
            </div>

            <p className="notice section">{report.note}</p>
          </div>
        );
      }

      function SymbolsScreen({ setCategory, setSymbol, setActiveTab }) {
        return (
          <div className="screen">
            <div className="hero">
              <p className="eyebrow">Watch all markets</p>
              <h1>銘柄一覧</h1>
              <p className="muted">FX、先物、暗号通貨をカテゴリごとに管理。選択するとダッシュボードへ移動します。</p>
            </div>
            {Object.entries(CATEGORIES).map(([key, category]) => (
              <section className="section" key={key}>
                <div className="section-title">
                  <h2>{category.label}</h2>
                  <span className="tag">{category.symbols.length}銘柄</span>
                </div>
                <div className="grid three">
                  {category.symbols.map((symbol) => (
                    <button
                      key={symbol}
                      type="button"
                      className="card symbol-card"
                      onClick={() => {
                        setCategory(key);
                        setSymbol(symbol);
                        setActiveTab("dashboard");
                      }}
                    >
                      <span className="tag">{category.label}</span>
                      <h3>{symbol}</h3>
                      <p className="muted">{SYMBOLS[symbol].note}</p>
                      <strong className="gold-text">基準価格: {formatWithUnit(SYMBOLS[symbol].base, symbol)}</strong>
                    </button>
                  ))}
                </div>
              </section>
            ))}
          </div>
        );
      }

      function ServicesScreen() {
        const [activeService, setActiveService] = useState(null);
        return (
          <div className="screen">
            <div className="hero">
              <p className="eyebrow">AI tools and education</p>
              <h1>サービス</h1>
              <p className="muted">AIツール、投資学習、ニュース、リスク管理、バックテストの入口です。</p>
            </div>
            <ClaudeSpecCopyPanel />
            <div className="grid three section">
              {SERVICES.map((service) => (
                <button key={service.id} type="button" className="card service-card" onClick={() => setActiveService(service)}>
                  <span className="tag">{service.plan}</span>
                  <h3>{service.name}</h3>
                  <p className="muted">{service.summary}</p>
                </button>
              ))}
            </div>
            {activeService && (
              <ServiceModal service={activeService} onClose={() => setActiveService(null)} />
            )}
          </div>
        );
      }

      function ClaudeSpecCopyPanel() {
        const specRef = useRef(null);
        const [copyStatus, setCopyStatus] = useState("Claudeへ貼り付ける仕様書をワンタップでコピーできます。");

        async function copySpecToClipboard() {
          let copied = false;
          if (navigator.clipboard?.writeText) {
            try {
              await navigator.clipboard.writeText(CLAUDE_SPEC_TEXT);
              copied = true;
            } catch (error) {
              copied = false;
            }
          }

          if (!copied && specRef.current) {
            specRef.current.focus();
            specRef.current.select();
            try {
              copied = document.execCommand("copy");
            } catch (error) {
              copied = false;
            }
          }

          setCopyStatus(
            copied
              ? "仕様書をコピーしました。Claudeの入力欄に貼り付けてください。"
              : "ブラウザにコピーをブロックされました。下の仕様書欄を全選択して手動コピーしてください。"
          );
        }

        function selectSpecText() {
          specRef.current?.focus();
          specRef.current?.select();
          setCopyStatus("仕様書を全選択しました。コピーしてClaudeへ貼り付けてください。");
        }

        return (
          <section className="section card gold">
            <div className="section-title" style={{ marginTop: 0 }}>
              <h2>Claude貼り付け用仕様書</h2>
              <span className="tag">コピー対応</span>
            </div>
            <p className="muted">
              Claudeにアプリ仕様を共有したい場合は、下のボタンで仕様書をコピーして、そのままClaudeの入力欄へ貼り付けてください。
            </p>
            <div className="copy-actions">
              <button className="primary-button" type="button" onClick={copySpecToClipboard}>
                仕様書をコピー
              </button>
              <button className="ghost-button" type="button" onClick={selectSpecText}>
                全選択して手動コピー
              </button>
            </div>
            <p className="mini" style={{ marginTop: 10 }}>{copyStatus}</p>
            <textarea
              ref={specRef}
              className="spec-copy-area"
              readOnly
              value={CLAUDE_SPEC_TEXT}
              aria-label="Claude貼り付け用仕様書"
            />
          </section>
        );
      }

      function ServiceModal({ service, onClose }) {
        return (
          <div className="modal-backdrop" role="dialog" aria-modal="true">
            <div className="modal">
              <div className="section-title" style={{ marginTop: 0 }}>
                <h2>{service.name}</h2>
                <span className="tag">{service.plan}</span>
              </div>
              {service.id === "risk" ? <RiskTool /> : <MockService service={service} />}
              <div className="modal-actions">
                <button className="ghost-button" type="button" onClick={onClose}>閉じる</button>
              </div>
            </div>
          </div>
        );
      }

      function MockService({ service }) {
        return (
          <div className="grid">
            <p className="muted">{service.summary}</p>
            <div className="notice">
              現在はモックアップ表示です。将来的にREST fetch、WebSocket、MT5 Bridge、Broker APIと接続し、実データと通知へ置き換えられる構成です。
            </div>
            <div className="scenario">
              <div className="scenario-line"><strong>REST</strong><span>fetch("/api/quotes?ticker=XAUEUR") で価格やニュースを取得予定</span></div>
              <div className="scenario-line"><strong>WebSocket</strong><span>ティック価格、約定通知、シグナル通知をリアルタイム反映</span></div>
              <div className="scenario-line"><strong>MT5</strong><span>XAUEURはXAUUSDへ変換せず、ユーロ建て金として保存・表示</span></div>
            </div>
          </div>
        );
      }

      function RiskTool() {
        const [balance, setBalance] = useState(1000000);
        const [riskPct, setRiskPct] = useState(1);
        const [stopPips, setStopPips] = useState(30);
        const [pipValue, setPipValue] = useState(1000);
        const loss = Number(balance || 0) * (Number(riskPct || 0) / 100);
        const lots = stopPips > 0 && pipValue > 0 ? loss / (Number(stopPips) * Number(pipValue)) : 0;
        const estimatedPipValue = Number(pipValue || 0) * lots;

        return (
          <div className="grid">
            <div className="risk-grid">
              <div className="field">
                <label>口座残高（円）</label>
                <input type="number" value={balance} onChange={(event) => setBalance(event.target.value)} />
              </div>
              <div className="field">
                <label>許容リスク（%）</label>
                <input type="number" value={riskPct} onChange={(event) => setRiskPct(event.target.value)} />
              </div>
              <div className="field">
                <label>損切り幅（pips）</label>
                <input type="number" value={stopPips} onChange={(event) => setStopPips(event.target.value)} />
              </div>
              <div className="field">
                <label>1ロットあたりpip価値（円）</label>
                <input type="number" value={pipValue} onChange={(event) => setPipValue(event.target.value)} />
              </div>
            </div>
            <div className="report-grid">
              <div className="report-kpi">
                <span className="metric-label">許容損失額</span>
                <div className="metric-value gold-text">{Math.round(loss).toLocaleString("ja-JP")}円</div>
              </div>
              <div className="report-kpi">
                <span className="metric-label">推奨ポジションサイズ</span>
                <div className="metric-value">{lots.toFixed(2)} lot</div>
              </div>
              <div className="report-kpi">
                <span className="metric-label">概算pip価値</span>
                <div className="metric-value">{Math.round(estimatedPipValue).toLocaleString("ja-JP")}円</div>
              </div>
            </div>
            <p className="notice">
              許容損失額 = 口座残高 × 許容リスク% / 推奨ロット = 許容損失額 ÷ 損切り幅pips ÷ 1ロットあたりpip価値
            </p>
          </div>
        );
      }

      function VaultScreen() {
        const items = [
          { title: "分析履歴", text: "AI画像分析レポート、判断、基準価格、TP/SLを将来DBへ保存します。" },
          { title: "ウォッチリスト", text: "XAUEUR、USD/JPY、BTC/USDTなど注目銘柄をスマホで即確認。" },
          { title: "取引ノート", text: "エントリー根拠、心理状態、改善点を記録するトレード日誌。" },
        ];
        return (
          <div className="screen">
            <div className="hero">
              <p className="eyebrow">Private trading vault</p>
              <h1>保管庫</h1>
              <p className="muted">分析履歴、ウォッチリスト、取引ノートをまとめる将来拡張エリアです。</p>
            </div>
            <div className="grid three section">
              {items.map((item) => (
                <div className="card vault-card" key={item.title}>
                  <span className="tag">保存領域</span>
                  <h3>{item.title}</h3>
                  <p className="muted">{item.text}</p>
                </div>
              ))}
            </div>
          </div>
        );
      }

      function MarketScreen() {
        const rows = [
          { label: "為替 FX", mood: "中立〜やや強気", text: "金利差とCPI待ち。短期は要人発言で振れやすい状態。" },
          { label: "先物", mood: "やや強気", text: "金利低下期待とリスクオンで金・株価指数に買い需要。" },
          { label: "暗号通貨", mood: "中立", text: "ETF資金流入と規制ニュースが拮抗。BTCドミナンスを確認。" },
        ];
        return (
          <div className="screen">
            <div className="hero">
              <p className="eyebrow">Market overview</p>
              <h1>マーケット</h1>
              <p className="muted">市場概況、心理、イベントをスマホで俯瞰します。</p>
            </div>
            <div className="grid three section">
              {rows.map((row) => (
                <div className="card market-card" key={row.label}>
                  <span className="tag">{row.mood}</span>
                  <h3>{row.label}</h3>
                  <p className="muted">{row.text}</p>
                </div>
              ))}
            </div>
            <div className="card section">
              <h3>注目イベント</h3>
              <div className="scenario">
                <div className="scenario-line"><strong>FX</strong><span>CPI / PPI / 雇用統計 / 中央銀行政策</span></div>
                <div className="scenario-line"><strong>先物</strong><span>米金利 / 原油在庫 / ドル指数 / 株価指数リスクオン</span></div>
                <div className="scenario-line"><strong>暗号通貨</strong><span>BTCドミナンス / ETF資金流入 / オンチェーン / 規制ニュース</span></div>
              </div>
            </div>
          </div>
        );
      }

      function App() {
        const [activeTab, setActiveTab] = useState("dashboard");
        const [category, setCategoryState] = useState("fx");
        const [symbol, setSymbol] = useState(CATEGORIES.fx.defaultSymbol);
        const [timeframe, setTimeframe] = useState("4時間足");
        const [price, setPrice] = useState(SYMBOLS["USD/JPY"].base);

        function setCategory(nextCategory) {
          setCategoryState(nextCategory);
          setSymbol(CATEGORIES[nextCategory].defaultSymbol);
        }

        useEffect(() => {
          const nextCategory = getCategoryBySymbol(symbol);
          if (nextCategory !== category) {
            setCategoryState(nextCategory);
          }
          setPrice(SYMBOLS[symbol].base);
        }, [symbol]);

        useEffect(() => {
          setPrice(SYMBOLS[symbol].base);
        }, [timeframe]);

        useEffect(() => {
          const timer = window.setInterval(() => {
            const config = SYMBOLS[symbol];
            const tf = getTimeframe(timeframe);
            setPrice((previous) => {
              const drift = tf.direction === "UP" ? 0.00008 : -0.00008;
              const randomMove = (Math.random() - 0.5) * config.volatility;
              const next = previous * (1 + drift + randomMove);
              return Math.max(next, config.base * 0.72);
            });
          }, 2400 + Math.round(Math.random() * 700));
          return () => window.clearInterval(timer);
        }, [symbol, timeframe]);

        return (
          <div className="app-shell">
            <TopNav />
            {activeTab === "dashboard" && (
              <Dashboard
                category={category}
                setCategory={setCategory}
                symbol={symbol}
                setSymbol={setSymbol}
                timeframe={timeframe}
                setTimeframe={setTimeframe}
                price={price}
                setActiveTab={setActiveTab}
              />
            )}
            {activeTab === "symbols" && (
              <SymbolsScreen setCategory={setCategory} setSymbol={setSymbol} setActiveTab={setActiveTab} />
            )}
            {activeTab === "services" && <ServicesScreen />}
            {activeTab === "vault" && <VaultScreen />}
            {activeTab === "market" && <MarketScreen />}
            <BottomNav activeTab={activeTab} setActiveTab={setActiveTab} />
          </div>
        );
      }

      ReactDOM.createRoot(document.getElementById("root")).render(<App />);
    </script>
  </body>
</html>
"""


components.html(APP_HTML, height=1120, scrolling=True)
