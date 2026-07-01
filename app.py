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
        html, body, [data-testid="stAppViewContainer"], .main {
            background: #000000 !important;
        }
        [data-testid="stHeader"],
        [data-testid="stToolbar"],
        [data-testid="stSidebar"],
        footer {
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
            --black: #000000;
            --panel: #1a1a1a;
            --panel-soft: #111111;
            --gold: #D4AF37;
            --gold-soft: rgba(212, 175, 55, 0.18);
            --gold-line: rgba(212, 175, 55, 0.42);
            --text: #f5f1e7;
            --muted: #9d9789;
            --green: #48d597;
            --red: #ff6875;
            --blue: #7bb7ff;
        }

        * {
            box-sizing: border-box;
        }

        html,
        body,
        #root {
            width: 100%;
            min-height: 100%;
            margin: 0;
            background: var(--black);
            color: var(--text);
            font-family: -apple-system, BlinkMacSystemFont, "Hiragino Sans", "Yu Gothic", "Noto Sans JP", sans-serif;
        }

        body {
            overflow-x: hidden;
        }

        button,
        input,
        select {
            font-family: inherit;
        }

        button {
            cursor: pointer;
            -webkit-tap-highlight-color: transparent;
        }

        .app {
            min-height: 100vh;
            background:
                radial-gradient(circle at 18% -8%, rgba(212, 175, 55, 0.18), transparent 28%),
                radial-gradient(circle at 82% 5%, rgba(212, 175, 55, 0.12), transparent 30%),
                linear-gradient(180deg, #080808 0%, #000000 48%, #090806 100%);
            padding: 14px 14px 92px;
        }

        .phone-shell {
            width: min(100%, 1180px);
            margin: 0 auto;
        }

        .top-nav {
            position: sticky;
            top: 0;
            z-index: 10;
            display: grid;
            grid-template-columns: 46px 1fr 46px;
            align-items: center;
            height: 64px;
            margin: -14px -14px 14px;
            padding: 10px 14px;
            background: rgba(0, 0, 0, 0.88);
            border-bottom: 1px solid rgba(212, 175, 55, 0.2);
            backdrop-filter: blur(18px);
        }

        .nav-icon {
            width: 42px;
            height: 42px;
            border: 1px solid var(--gold-line);
            border-radius: 50%;
            color: var(--gold);
            background: linear-gradient(145deg, #1a1a1a, #050505);
            display: grid;
            place-items: center;
            box-shadow: 0 0 24px rgba(212, 175, 55, 0.16);
        }

        .top-title {
            text-align: center;
            font-size: clamp(20px, 5vw, 28px);
            letter-spacing: 0.08em;
            color: var(--gold);
            font-weight: 800;
        }

        .bottom-nav {
            position: fixed;
            left: 50%;
            bottom: 12px;
            z-index: 20;
            width: min(calc(100% - 18px), 720px);
            transform: translateX(-50%);
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 6px;
            padding: 8px;
            border: 1px solid rgba(212, 175, 55, 0.35);
            border-radius: 24px;
            background: rgba(10, 10, 10, 0.92);
            box-shadow: 0 18px 60px rgba(0, 0, 0, 0.55), 0 0 32px rgba(212, 175, 55, 0.12);
            backdrop-filter: blur(20px);
        }

        .bottom-tab {
            border: 0;
            border-radius: 18px;
            padding: 8px 4px;
            color: var(--muted);
            background: transparent;
            transition: transform 0.2s ease, background 0.25s ease, color 0.25s ease;
        }

        .bottom-tab.active {
            color: #0a0a0a;
            background: linear-gradient(135deg, #f3d76e, var(--gold));
            transform: translateY(-2px);
        }

        .bottom-icon {
            display: block;
            font-size: 20px;
            line-height: 1;
            margin-bottom: 4px;
        }

        .bottom-label {
            font-size: 11px;
            font-weight: 700;
            white-space: nowrap;
        }

        .view {
            animation: fadeSlide 0.28s ease both;
        }

        @keyframes fadeSlide {
            from {
                opacity: 0;
                transform: translateY(12px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .hero-card,
        .card {
            border: 1px solid rgba(212, 175, 55, 0.28);
            border-radius: 28px;
            background: linear-gradient(145deg, rgba(26, 26, 26, 0.96), rgba(7, 7, 7, 0.98));
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04), 0 24px 70px rgba(0, 0, 0, 0.4);
        }

        .hero-card {
            padding: 22px;
            overflow: hidden;
            position: relative;
        }

        .hero-card::after {
            content: "";
            position: absolute;
            width: 190px;
            height: 190px;
            border-radius: 50%;
            right: -78px;
            top: -92px;
            background: radial-gradient(circle, rgba(212, 175, 55, 0.24), transparent 68%);
            pointer-events: none;
        }

        .eyebrow {
            color: var(--gold);
            font-size: 12px;
            letter-spacing: 0.22em;
            font-weight: 800;
            text-transform: uppercase;
        }

        .headline {
            margin: 8px 0 8px;
            font-size: clamp(27px, 7vw, 46px);
            line-height: 1.05;
            font-weight: 900;
            letter-spacing: -0.03em;
        }

        .subtext {
            margin: 0;
            color: var(--muted);
            line-height: 1.75;
            font-size: 14px;
        }

        .connection-strip {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 18px;
        }

        .status-chip {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            padding: 9px 12px;
            border: 1px solid rgba(212, 175, 55, 0.24);
            border-radius: 999px;
            background: rgba(212, 175, 55, 0.08);
            color: #eadca8;
            font-size: 12px;
            font-weight: 700;
        }

        .pulse {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background: var(--green);
            box-shadow: 0 0 0 rgba(72, 213, 151, 0.85);
            animation: pulse 1.8s infinite;
        }

        @keyframes pulse {
            0% {
                box-shadow: 0 0 0 0 rgba(72, 213, 151, 0.65);
            }
            70% {
                box-shadow: 0 0 0 10px rgba(72, 213, 151, 0);
            }
            100% {
                box-shadow: 0 0 0 0 rgba(72, 213, 151, 0);
            }
        }

        .grid {
            display: grid;
            gap: 14px;
            margin-top: 14px;
        }

        .dashboard-grid {
            grid-template-columns: minmax(0, 1.2fr) minmax(320px, 0.8fr);
            align-items: start;
        }

        .card {
            padding: 16px;
        }

        .section-title {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            margin-bottom: 14px;
        }

        .section-title h2,
        .section-title h3 {
            margin: 0;
            color: var(--text);
            font-size: 17px;
            letter-spacing: 0.02em;
        }

        .mini-label {
            color: var(--gold);
            font-size: 12px;
            font-weight: 800;
        }

        .tab-row {
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
            margin-bottom: 12px;
        }

        .tab-button {
            border: 1px solid rgba(212, 175, 55, 0.28);
            border-radius: 999px;
            padding: 9px 13px;
            background: rgba(255, 255, 255, 0.03);
            color: var(--muted);
            font-size: 13px;
            font-weight: 800;
            transition: 0.2s ease;
        }

        .tab-button.active,
        .tab-button:hover {
            color: #0b0b0b;
            background: linear-gradient(135deg, #f6df83, var(--gold));
            border-color: transparent;
            box-shadow: 0 8px 22px rgba(212, 175, 55, 0.18);
        }

        .timeframe-row .tab-button {
            padding: 8px 10px;
            font-size: 12px;
        }

        .chart-card {
            overflow: hidden;
            padding: 0;
        }

        .chart-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 14px 16px;
            border-bottom: 1px solid rgba(212, 175, 55, 0.18);
            background: #0b0b0b;
        }

        .symbol-stack strong {
            display: block;
            color: var(--gold);
            font-size: 18px;
        }

        .symbol-stack span {
            color: var(--muted);
            font-size: 12px;
        }

        .live-price {
            text-align: right;
        }

        .live-price span {
            display: block;
            color: var(--muted);
            font-size: 11px;
        }

        .live-price strong {
            color: var(--text);
            font-size: clamp(22px, 6vw, 34px);
            letter-spacing: -0.04em;
        }

        .chart-frame {
            height: min(62vh, 520px);
            min-height: 320px;
            background: #000;
        }

        .chart-frame iframe {
            width: 100%;
            height: 100%;
            border: 0;
        }

        .metrics {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 10px;
            margin-top: 12px;
        }

        .metric {
            border: 1px solid rgba(212, 175, 55, 0.24);
            border-radius: 18px;
            padding: 13px;
            background: rgba(0, 0, 0, 0.34);
        }

        .metric small {
            display: block;
            color: var(--muted);
            font-size: 11px;
            margin-bottom: 7px;
        }

        .metric strong {
            color: var(--gold);
            font-size: clamp(17px, 4vw, 24px);
        }

        .ai-output {
            border: 1px solid rgba(212, 175, 55, 0.22);
            border-radius: 22px;
            padding: 14px;
            margin-top: 12px;
            background: linear-gradient(180deg, rgba(212, 175, 55, 0.1), rgba(255, 255, 255, 0.02));
        }

        .ai-output h3 {
            margin: 0 0 8px;
            color: var(--gold);
            font-size: 16px;
        }

        .ai-output p {
            margin: 0;
            color: #ddd6c2;
            line-height: 1.7;
            font-size: 13px;
        }

        .upload-card {
            border: 1px dashed rgba(212, 175, 55, 0.56);
            border-radius: 24px;
            padding: 16px;
            background: rgba(212, 175, 55, 0.05);
        }

        .upload-drop {
            display: grid;
            place-items: center;
            min-height: 138px;
            border: 1px solid rgba(212, 175, 55, 0.26);
            border-radius: 18px;
            background: #050505;
            text-align: center;
            padding: 16px;
            color: var(--muted);
        }

        .upload-drop img {
            max-width: 100%;
            max-height: 160px;
            border-radius: 14px;
            border: 1px solid rgba(212, 175, 55, 0.22);
        }

        .file-input {
            display: none;
        }

        .gold-button,
        .ghost-button {
            width: 100%;
            border-radius: 16px;
            padding: 13px 15px;
            font-weight: 900;
            margin-top: 12px;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }

        .gold-button {
            border: 1px solid var(--gold);
            color: #060606;
            background: linear-gradient(135deg, #ffe892, var(--gold));
            box-shadow: 0 12px 30px rgba(212, 175, 55, 0.22);
        }

        .ghost-button {
            border: 1px solid rgba(212, 175, 55, 0.35);
            color: var(--gold);
            background: rgba(0, 0, 0, 0.35);
        }

        .gold-button:hover,
        .ghost-button:hover {
            transform: translateY(-1px);
        }

        .loader {
            display: flex;
            align-items: center;
            gap: 10px;
            color: var(--gold);
            margin-top: 14px;
            font-weight: 800;
        }

        .spinner {
            width: 20px;
            height: 20px;
            border: 3px solid rgba(212, 175, 55, 0.2);
            border-top-color: var(--gold);
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
        }

        @keyframes spin {
            to {
                transform: rotate(360deg);
            }
        }

        .report {
            margin-top: 14px;
            padding: 14px;
            border: 1px solid rgba(72, 213, 151, 0.32);
            border-radius: 18px;
            background: rgba(72, 213, 151, 0.07);
        }

        .report h3 {
            margin: 0 0 8px;
            color: var(--green);
            font-size: 16px;
        }

        .report ul {
            margin: 8px 0 0;
            padding-left: 18px;
            color: #dbeadf;
            line-height: 1.7;
            font-size: 13px;
        }

        .list {
            display: grid;
            gap: 10px;
        }

        .list-item {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 14px;
            width: 100%;
            border: 1px solid rgba(212, 175, 55, 0.22);
            border-radius: 20px;
            padding: 14px;
            color: var(--text);
            background: rgba(255, 255, 255, 0.03);
            text-align: left;
        }

        .list-title {
            display: block;
            font-weight: 900;
            color: var(--text);
            margin-bottom: 3px;
        }

        .list-desc {
            display: block;
            color: var(--muted);
            font-size: 12px;
            line-height: 1.6;
        }

        .badge {
            flex: 0 0 auto;
            border-radius: 999px;
            padding: 6px 9px;
            font-size: 11px;
            font-weight: 900;
            color: #080808;
            background: var(--gold);
        }

        .badge.free {
            color: #07130d;
            background: var(--green);
        }

        .mock-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 10px;
        }

        .mock-card {
            min-height: 120px;
            border: 1px solid rgba(212, 175, 55, 0.22);
            border-radius: 20px;
            padding: 14px;
            background: rgba(255, 255, 255, 0.03);
        }

        .mock-card strong {
            color: var(--gold);
            font-size: 20px;
        }

        .mock-card span {
            display: block;
            color: var(--muted);
            font-size: 12px;
            margin-top: 8px;
            line-height: 1.6;
        }

        .modal-backdrop {
            position: fixed;
            inset: 0;
            z-index: 40;
            display: grid;
            place-items: end center;
            padding: 16px;
            background: rgba(0, 0, 0, 0.72);
            backdrop-filter: blur(12px);
            animation: fadeSlide 0.18s ease both;
        }

        .modal {
            width: min(100%, 560px);
            max-height: min(86vh, 760px);
            overflow: auto;
            border: 1px solid rgba(212, 175, 55, 0.4);
            border-radius: 28px;
            padding: 18px;
            background: linear-gradient(145deg, #1a1a1a, #050505);
            box-shadow: 0 30px 80px rgba(0, 0, 0, 0.55);
        }

        .modal-header {
            display: flex;
            align-items: start;
            justify-content: space-between;
            gap: 16px;
            margin-bottom: 12px;
        }

        .modal h2 {
            margin: 0;
            color: var(--gold);
            font-size: 21px;
        }

        .modal p {
            color: var(--muted);
            line-height: 1.7;
            margin: 10px 0;
        }

        .close-button {
            width: 36px;
            height: 36px;
            border: 1px solid rgba(212, 175, 55, 0.28);
            border-radius: 50%;
            color: var(--gold);
            background: transparent;
            font-size: 20px;
        }

        .form-grid {
            display: grid;
            gap: 10px;
        }

        .field {
            display: grid;
            gap: 7px;
        }

        .field label {
            color: #d7c98d;
            font-size: 12px;
            font-weight: 800;
        }

        .field input,
        .field select {
            width: 100%;
            border: 1px solid rgba(212, 175, 55, 0.28);
            border-radius: 14px;
            padding: 12px;
            color: var(--text);
            background: #050505;
            outline: none;
        }

        .result-panel {
            border: 1px solid rgba(212, 175, 55, 0.25);
            border-radius: 18px;
            padding: 13px;
            background: rgba(212, 175, 55, 0.06);
            margin-top: 12px;
        }

        .result-panel strong {
            color: var(--gold);
            font-size: 26px;
        }

        .placeholder-view {
            min-height: 58vh;
        }

        .watchlist {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 12px;
        }

        .watch-tile {
            border: 1px solid rgba(212, 175, 55, 0.22);
            border-radius: 22px;
            padding: 14px;
            background: rgba(255, 255, 255, 0.03);
        }

        .watch-tile strong {
            color: var(--gold);
            font-size: 18px;
        }

        .watch-tile span {
            display: block;
            margin-top: 8px;
            color: var(--muted);
        }

        .up {
            color: var(--green) !important;
        }

        .down {
            color: var(--red) !important;
        }

        @media (max-width: 920px) {
            .dashboard-grid,
            .mock-grid,
            .watchlist {
                grid-template-columns: 1fr;
            }
        }

        @media (max-width: 620px) {
            .app {
                padding: 12px 10px 92px;
            }

            .top-nav {
                margin: -12px -10px 12px;
                padding: 10px;
            }

            .hero-card,
            .card {
                border-radius: 24px;
                padding: 14px;
            }

            .chart-card {
                padding: 0;
            }

            .chart-header {
                align-items: start;
                flex-direction: column;
            }

            .live-price {
                width: 100%;
                text-align: left;
            }

            .chart-frame {
                height: 360px;
                min-height: 300px;
            }

            .metrics {
                grid-template-columns: 1fr;
            }

            .bottom-label {
                font-size: 10px;
            }
        }
    </style>
</head>
<body>
<div id="root"></div>

<script type="text/babel">
    const { useEffect, useMemo, useRef, useState } = React;

    const assetCategories = {
        fx: {
            label: "為替 FX",
            defaultTicker: "USD/JPY",
            tickers: ["USD/JPY", "EUR/USD", "GBP/USD"],
        },
        futures: {
            label: "先物",
            defaultTicker: "GOLD",
            tickers: ["GOLD", "XAUEUR", "原油 WTI", "日経225"],
        },
        crypto: {
            label: "暗号通貨",
            defaultTicker: "BTC/USDT",
            tickers: ["BTC/USDT", "ETH/USDT", "SOL/USDT"],
        },
    };

    const tickerConfig = {
        "USD/JPY": {
            baseline: 162.17,
            digits: 3,
            volatility: 0.00075,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=FX:USDJPY&interval=15&theme=dark",
            source: "FX:USDJPY",
        },
        "EUR/USD": {
            baseline: 1.1742,
            digits: 5,
            volatility: 0.00065,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=FX:EURUSD&interval=15&theme=dark",
            source: "FX:EURUSD",
        },
        "GBP/USD": {
            baseline: 1.3725,
            digits: 5,
            volatility: 0.00075,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=FX:GBPUSD&interval=15&theme=dark",
            source: "FX:GBPUSD",
        },
        GOLD: {
            baseline: 3964.66,
            digits: 2,
            volatility: 0.00105,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=OANDA:XAUUSD&interval=15&theme=dark",
            source: "OANDA:XAUUSD",
        },
        XAUEUR: {
            baseline: 3491.00,
            digits: 2,
            volatility: 0.00105,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=OANDA:XAUEUR&interval=15&theme=dark",
            source: "OANDA:XAUEUR",
        },
        "原油 WTI": {
            baseline: 68.24,
            digits: 2,
            volatility: 0.0014,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=TVC:USOIL&interval=15&theme=dark",
            source: "TVC:USOIL",
        },
        "日経225": {
            baseline: 40420.0,
            digits: 0,
            volatility: 0.0009,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=TVC:NI225&interval=15&theme=dark",
            source: "TVC:NI225",
        },
        "BTC/USDT": {
            baseline: 59782.90,
            digits: 2,
            volatility: 0.0019,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=BINANCE:BTCUSDT&interval=15&theme=dark",
            source: "BINANCE:BTCUSDT",
        },
        "ETH/USDT": {
            baseline: 3384.25,
            digits: 2,
            volatility: 0.0022,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=BINANCE:ETHUSDT&interval=15&theme=dark",
            source: "BINANCE:ETHUSDT",
        },
        "SOL/USDT": {
            baseline: 142.62,
            digits: 2,
            volatility: 0.0025,
            tradingViewSrc: "https://s.tradingview.com/widgetembed/?symbol=BINANCE:SOLUSDT&interval=15&theme=dark",
            source: "BINANCE:SOLUSDT",
        },
    };

    const allTickerOptions = Object.values(assetCategories).flatMap((category) => category.tickers);

    const timeframeProfiles = {
        "月足": {
            style: "長期投資",
            action: "買い",
            direction: "UP",
            reason: "長期の上昇チャネルを維持しており、大口資金の押し目買いが入りやすい局面です。",
        },
        "週足": {
            style: "スイング投資",
            action: "買い",
            direction: "UP",
            reason: "週足の主要サポート上で推移し、反発継続の優位性が高い状態です。",
        },
        "日足": {
            style: "ポジショントレード",
            action: "様子見から買い",
            direction: "UP",
            reason: "日足では高値更新後の調整が浅く、押し目形成を待つ戦略が有効です。",
        },
        "4時間足": {
            style: "短期スイング",
            action: "買い",
            direction: "UP",
            reason: "4時間足の移動平均線が上向きで、直近のブレイク後に価格が定着しています。",
        },
        "1時間足": {
            style: "デイトレード",
            action: "売り",
            direction: "DOWN",
            reason: "1時間足では上値が重く、短期レジスタンスからの戻り売りが優勢です。",
        },
        "15分足": {
            style: "スキャルピング",
            action: "売り",
            direction: "DOWN",
            reason: "15分足では短期モメンタムが低下し、直近サポート割れを試す展開です。",
        },
    };

    const bottomTabs = [
        { id: "dashboard", label: "ダッシュボード", icon: "⌂" },
        { id: "symbols", label: "銘柄一覧", icon: "◆" },
        { id: "services", label: "サービス", icon: "✦" },
        { id: "vault", label: "保管庫", icon: "▣" },
        { id: "market", label: "マーケット", icon: "◉" },
    ];

    const services = [
        { id: "signal", name: "AIシグナル通知", plan: "Pro", desc: "重要価格帯到達時にAI売買シナリオを即時通知します。" },
        { id: "learning", name: "投資学習コース", plan: "無料", desc: "FX・先物・暗号通貨の基礎からリスク管理まで学べます。" },
        { id: "news", name: "マーケットニュース", plan: "Pro", desc: "金利、雇用統計、暗号資産ニュースをAIが要約します。" },
        { id: "risk", name: "リスク管理ツール", plan: "無料", desc: "許容損失からロット数、概算pip価値、損益を計算します。" },
        { id: "backtest", name: "バックテスト機能", plan: "Pro", desc: "AIシグナルの過去勝率と最大ドローダウンを検証します。" },
    ];

    const apiConnectionState = {
        mode: "シミュレーション",
        fetchState: "REST接続待機",
        socketState: "WebSocket接続待機",
    };

    function formatPrice(value, ticker) {
        const digits = tickerConfig[ticker].digits;
        return Number(value).toLocaleString("ja-JP", {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits,
        });
    }

    function calculateTradeLevels(price, ticker, direction) {
        const digits = tickerConfig[ticker].digits;
        const isSell = direction === "DOWN";
        const entry = isSell ? price * 1.0006 : price * 0.9994;
        const takeProfit = isSell ? price * 0.9962 : price * 1.0038;
        const stopLoss = isSell ? price * 1.0024 : price * 0.9976;

        return {
            entry: Number(entry.toFixed(digits)),
            takeProfit: Number(takeProfit.toFixed(digits)),
            stopLoss: Number(stopLoss.toFixed(digits)),
        };
    }

    function App() {
        const [activeView, setActiveView] = useState("dashboard");
        const [category, setCategory] = useState("fx");
        const [ticker, setTicker] = useState(assetCategories.fx.defaultTicker);
        const [timeframe, setTimeframe] = useState("月足");
        const [price, setPrice] = useState(tickerConfig["USD/JPY"].baseline);
        const [tickState, setTickState] = useState("待機中");
        const [selectedService, setSelectedService] = useState(null);
        const [riskValues, setRiskValues] = useState({
            balance: 1000000,
            riskPercent: 1,
            stopPips: 25,
            pipValue: 1000,
        });

        useEffect(() => {
            setPrice(tickerConfig[ticker].baseline);
            setTickState("再同期中");
        }, [ticker]);

        useEffect(() => {
            const intervalMs = 2200 + Math.floor(Math.random() * 700);
            const timer = window.setInterval(() => {
                setPrice((currentPrice) => {
                    const config = tickerConfig[ticker];
                    const drift = timeframeProfiles[timeframe].direction === "UP" ? 0.00008 : -0.00008;
                    const randomMove = (Math.random() - 0.5) * config.volatility + drift;
                    const nextPrice = currentPrice * (1 + randomMove);
                    return Number(nextPrice.toFixed(config.digits));
                });
                setTickState("ライブ更新中");
            }, intervalMs);

            return () => window.clearInterval(timer);
        }, [ticker, timeframe]);

        const timeframeProfile = timeframeProfiles[timeframe];
        const tradeLevels = useMemo(
            () => calculateTradeLevels(price, ticker, timeframeProfile.direction),
            [price, ticker, timeframeProfile.direction],
        );

        const riskResult = useMemo(() => {
            const balance = Number(riskValues.balance) || 0;
            const riskPercent = Number(riskValues.riskPercent) || 0;
            const stopPips = Number(riskValues.stopPips) || 1;
            const pipValue = Number(riskValues.pipValue) || 1;
            const riskAmount = balance * (riskPercent / 100);
            const lots = riskAmount / (stopPips * pipValue);
            const pipValuePerLot = pipValue * Math.max(lots, 0);

            return {
                riskAmount,
                lots,
                pipValuePerLot,
            };
        }, [riskValues]);

        function handleCategoryChange(nextCategory) {
            setCategory(nextCategory);
            setTicker(assetCategories[nextCategory].defaultTicker);
        }

        return (
            <main className="app">
                <div className="phone-shell">
                    <TopNav />
                    <div className="view" key={activeView}>
                        {activeView === "dashboard" && (
                            <DashboardView
                                category={category}
                                ticker={ticker}
                                timeframe={timeframe}
                                price={price}
                                tickState={tickState}
                                tradeLevels={tradeLevels}
                                timeframeProfile={timeframeProfile}
                                onCategoryChange={handleCategoryChange}
                                onTickerChange={setTicker}
                                onTimeframeChange={setTimeframe}
                            />
                        )}
                        {activeView === "symbols" && <SymbolsView onPickTicker={(nextCategory, nextTicker) => {
                            setCategory(nextCategory);
                            setTicker(nextTicker);
                            setActiveView("dashboard");
                        }} />}
                        {activeView === "services" && (
                            <ServicesView
                                onOpenService={setSelectedService}
                                ticker={ticker}
                                timeframeProfile={timeframeProfile}
                            />
                        )}
                        {activeView === "vault" && <VaultView />}
                        {activeView === "market" && <MarketView />}
                    </div>
                    <BottomNav activeView={activeView} onChange={setActiveView} />
                </div>

                {selectedService && (
                    <ServiceModal
                        service={selectedService}
                        onClose={() => setSelectedService(null)}
                        riskValues={riskValues}
                        setRiskValues={setRiskValues}
                        riskResult={riskResult}
                    />
                )}
            </main>
        );
    }

    function TopNav() {
        return (
            <header className="top-nav">
                <button className="nav-icon" aria-label="プロフィール">人</button>
                <div className="top-title">AIマルチ分析</div>
                <button className="nav-icon" aria-label="検索">⌕</button>
            </header>
        );
    }

    function BottomNav({ activeView, onChange }) {
        return (
            <nav className="bottom-nav" aria-label="主要ナビゲーション">
                {bottomTabs.map((tab) => (
                    <button
                        key={tab.id}
                        className={`bottom-tab ${activeView === tab.id ? "active" : ""}`}
                        onClick={() => onChange(tab.id)}
                        type="button"
                    >
                        <span className="bottom-icon">{tab.icon}</span>
                        <span className="bottom-label">{tab.label}</span>
                    </button>
                ))}
            </nav>
        );
    }

    function DashboardView({
        category,
        ticker,
        timeframe,
        price,
        tickState,
        tradeLevels,
        timeframeProfile,
        onCategoryChange,
        onTickerChange,
        onTimeframeChange,
    }) {
        return (
            <>
                <section className="hero-card">
                    <div className="eyebrow">PREMIUM MULTI ASSET AI</div>
                    <h1 className="headline">FX・先物・暗号通貨をひとつのAI画面で統合分析</h1>
                    <p className="subtext">
                        MT5、ブローカーREST、WebSocket接続へ拡張しやすい状態設計で、現在はライブ価格を内部シミュレーションしています。
                    </p>
                    <div className="connection-strip">
                        <span className="status-chip"><span className="pulse"></span>{apiConnectionState.mode}</span>
                        <span className="status-chip">{apiConnectionState.fetchState}</span>
                        <span className="status-chip">{apiConnectionState.socketState}</span>
                    </div>
                </section>

                <section className="grid dashboard-grid">
                    <div className="grid">
                        <div className="card">
                            <div className="section-title">
                                <h2>銘柄カテゴリー</h2>
                                <span className="mini-label">状態連動</span>
                            </div>
                            <div className="tab-row">
                                {Object.entries(assetCategories).map(([id, item]) => (
                                    <button
                                        key={id}
                                        className={`tab-button ${category === id ? "active" : ""}`}
                                        onClick={() => onCategoryChange(id)}
                                        type="button"
                                    >
                                        {item.label}
                                    </button>
                                ))}
                            </div>
                            <div className="tab-row">
                                {assetCategories[category].tickers.map((item) => (
                                    <button
                                        key={item}
                                        className={`tab-button ${ticker === item ? "active" : ""}`}
                                        onClick={() => onTickerChange(item)}
                                        type="button"
                                    >
                                        {item}
                                    </button>
                                ))}
                            </div>
                            <div className="tab-row timeframe-row">
                                {Object.keys(timeframeProfiles).map((item) => (
                                    <button
                                        key={item}
                                        className={`tab-button ${timeframe === item ? "active" : ""}`}
                                        onClick={() => onTimeframeChange(item)}
                                        type="button"
                                    >
                                        {item}
                                    </button>
                                ))}
                            </div>
                        </div>

                        <div className="card chart-card">
                            <div className="chart-header">
                                <div className="symbol-stack">
                                    <strong>{ticker}</strong>
                                    <span>TradingView公式iframe / {tickerConfig[ticker].source}</span>
                                </div>
                                <div className="live-price">
                                    <span>{tickState}・約2〜3秒ごとに更新</span>
                                    <strong>{formatPrice(price, ticker)}</strong>
                                </div>
                            </div>
                            <div className="chart-frame">
                                <iframe
                                    title={`${ticker} リアルタイムチャート`}
                                    src={tickerConfig[ticker].tradingViewSrc}
                                    allowFullScreen
                                ></iframe>
                            </div>
                        </div>
                    </div>

                    <aside className="grid">
                        <div className="card">
                            <div className="section-title">
                                <h2>AI売買シナリオ</h2>
                                <span className="mini-label">{timeframe}</span>
                            </div>
                            <div className="metrics">
                                <div className="metric">
                                    <small>エントリー推奨価格</small>
                                    <strong>{formatPrice(tradeLevels.entry, ticker)}</strong>
                                </div>
                                <div className="metric">
                                    <small>利確（ターゲット）目標価格</small>
                                    <strong>{formatPrice(tradeLevels.takeProfit, ticker)}</strong>
                                </div>
                                <div className="metric">
                                    <small>損切り限定価格</small>
                                    <strong>{formatPrice(tradeLevels.stopLoss, ticker)}</strong>
                                </div>
                            </div>
                            <div className="ai-output">
                                <h3>AI判定: {timeframeProfile.direction}</h3>
                                <p>
                                    {timeframe} = {timeframeProfile.style}: {timeframeProfile.action}。
                                    {timeframeProfile.reason}
                                    現在値 {formatPrice(price, ticker)} を基準に、リスクリワードが崩れにくい価格帯を自動計算しています。
                                </p>
                            </div>
                        </div>

                        <ImageAnalysisPanel ticker={ticker} />
                    </aside>
                </section>
            </>
        );
    }

    function ImageAnalysisPanel({ ticker }) {
        const [preview, setPreview] = useState("");
        const [fileName, setFileName] = useState("");
        const [analysisState, setAnalysisState] = useState("idle");
        const [analysisTicker, setAnalysisTicker] = useState(ticker);
        const [analysisPrice, setAnalysisPrice] = useState(tickerConfig[ticker].baseline);
        const fileInputRef = useRef(null);

        useEffect(() => {
            setAnalysisTicker(ticker);
        }, [ticker]);

        useEffect(() => {
            setAnalysisPrice(tickerConfig[analysisTicker].baseline);
            setAnalysisState("idle");
        }, [analysisTicker]);

        const normalizedAnalysisPrice = Number(analysisPrice) || tickerConfig[analysisTicker].baseline;
        const imageTradeLevels = calculateTradeLevels(normalizedAnalysisPrice, analysisTicker, "UP");

        function detectTickerFromFileName(name) {
            const normalizedName = String(name || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
            const matches = [
                { keyword: "XAUEUR", ticker: "XAUEUR" },
                { keyword: "XAUUSD", ticker: "GOLD" },
                { keyword: "GOLD", ticker: "GOLD" },
                { keyword: "USDJPY", ticker: "USD/JPY" },
                { keyword: "EURUSD", ticker: "EUR/USD" },
                { keyword: "GBPUSD", ticker: "GBP/USD" },
                { keyword: "BTCUSDT", ticker: "BTC/USDT" },
                { keyword: "ETHUSDT", ticker: "ETH/USDT" },
                { keyword: "SOLUSDT", ticker: "SOL/USDT" },
            ];
            return matches.find((match) => normalizedName.includes(match.keyword))?.ticker;
        }

        function readImage(file) {
            if (!file) return;
            const detectedTicker = detectTickerFromFileName(file.name);
            const reader = new FileReader();
            reader.onload = (event) => {
                setPreview(event.target.result);
                setFileName(file.name || "貼り付け画像");
                if (detectedTicker) {
                    setAnalysisTicker(detectedTicker);
                }
                setAnalysisState("idle");
            };
            reader.readAsDataURL(file);
        }

        function handlePaste(event) {
            const items = Array.from(event.clipboardData?.items || []);
            const imageItem = items.find((item) => item.type.startsWith("image/"));
            if (imageItem) {
                readImage(imageItem.getAsFile());
            }
        }

        function runAnalysis() {
            setAnalysisState("loading");
            window.setTimeout(() => setAnalysisState("done"), 1800);
        }

        return (
            <div className="card upload-card" onPaste={handlePaste}>
                <div className="section-title">
                    <h2>AI画像チャート分析ツール</h2>
                    <span className="mini-label">MT5 / TradingView</span>
                </div>
                <div className="form-grid">
                    <div className="field">
                        <label>画像内の銘柄</label>
                        <select
                            value={analysisTicker}
                            onChange={(event) => setAnalysisTicker(event.target.value)}
                        >
                            {allTickerOptions.map((item) => (
                                <option key={item} value={item}>
                                    {item} / {tickerConfig[item].source}
                                </option>
                            ))}
                        </select>
                    </div>
                    <div className="field">
                        <label>分析基準価格</label>
                        <input
                            type="number"
                            step={tickerConfig[analysisTicker].digits === 0 ? "1" : "0.01"}
                            value={analysisPrice}
                            onChange={(event) => {
                                setAnalysisPrice(event.target.value);
                                setAnalysisState("idle");
                            }}
                        />
                    </div>
                </div>
                <p className="subtext">
                    XAUEURのチャート画像を分析する場合は、銘柄をXAUEURにしてください。ファイル名にXAUEURが含まれる場合は自動選択します。
                </p>
                <input
                    ref={fileInputRef}
                    className="file-input"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(event) => readImage(event.target.files?.[0])}
                />
                <div className="upload-drop" onClick={() => fileInputRef.current?.click()} role="button" tabIndex="0">
                    {preview ? (
                        <img src={preview} alt="アップロードされたチャート画像" />
                    ) : (
                        <div>
                            <strong>画像を選択、またはここで貼り付け</strong>
                            <p className="subtext">スクリーンショットを読み込み、ローソク足の形状を疑似AI分析します。</p>
                        </div>
                    )}
                </div>
                {fileName && <p className="subtext">選択中: {fileName}</p>}
                <button className="gold-button" onClick={runAnalysis} type="button">
                    チャート画像をアップロードしてAI分析
                </button>

                {analysisState === "loading" && (
                    <div className="loader">
                        <span className="spinner"></span>
                        AIがチャートの形状を分析中...
                    </div>
                )}

                {analysisState === "done" && (
                    <div className="report">
                        <h3>AI判定: UP / {analysisTicker}</h3>
                        <ul>
                            <li>分析対象: {analysisTicker}（{tickerConfig[analysisTicker].source}）</li>
                            <li>分析基準価格: {formatPrice(normalizedAnalysisPrice, analysisTicker)}</li>
                            <li>{analysisTicker} の直近チャートでサポートラインでの反発を確認しました。</li>
                            <li>下ヒゲ陽線と出来高増加が重なり、短期買い圧力が強まっています。</li>
                            <li>エントリー推奨価格: {formatPrice(imageTradeLevels.entry, analysisTicker)}</li>
                            <li>利確（ターゲット）目標価格: {formatPrice(imageTradeLevels.takeProfit, analysisTicker)}</li>
                            <li>損切り限定価格: {formatPrice(imageTradeLevels.stopLoss, analysisTicker)}</li>
                            <li>高値切り上げが継続する限り、押し目買い優先。ただし直近安値割れでは撤退を推奨します。</li>
                        </ul>
                    </div>
                )}
            </div>
        );
    }

    function SymbolsView({ onPickTicker }) {
        return (
            <section className="card placeholder-view">
                <div className="section-title">
                    <h2>銘柄一覧</h2>
                    <span className="mini-label">タップで分析画面へ</span>
                </div>
                <div className="watchlist">
                    {Object.entries(assetCategories).flatMap(([categoryId, category]) =>
                        category.tickers.map((item) => (
                            <button
                                key={item}
                                className="watch-tile"
                                onClick={() => onPickTicker(categoryId, item)}
                                type="button"
                            >
                                <strong>{item}</strong>
                                <span>{category.label} / AI分析を開始</span>
                            </button>
                        )),
                    )}
                </div>
            </section>
        );
    }

    function ServicesView({ onOpenService, ticker, timeframeProfile }) {
        return (
            <section className="grid">
                <div className="hero-card">
                    <div className="eyebrow">AI SERVICE SUITE</div>
                    <h1 className="headline">プロ仕様の分析サービス</h1>
                    <p className="subtext">
                        通知、学習、ニュース、リスク管理、バックテストを一体化。各ツールはクリックで専用モックアップを開けます。
                    </p>
                </div>
                <div className="card">
                    <div className="section-title">
                        <h2>サービス一覧</h2>
                        <span className="mini-label">インタラクティブ</span>
                    </div>
                    <div className="list">
                        {services.map((service) => (
                            <button
                                key={service.id}
                                className="list-item"
                                onClick={() => onOpenService(service)}
                                type="button"
                            >
                                <span>
                                    <span className="list-title">{service.name}</span>
                                    <span className="list-desc">{service.desc}</span>
                                </span>
                                <span className={`badge ${service.plan === "無料" ? "free" : ""}`}>{service.plan}</span>
                            </button>
                        ))}
                    </div>
                </div>
                <div className="card">
                    <div className="section-title">
                        <h2>チャート画像分析ショートカット</h2>
                        <span className="mini-label">{timeframeProfile.style}</span>
                    </div>
                    <p className="subtext">
                        現在の対象銘柄 {ticker} に対して、チャート画像からローソク足、サポート、レジスタンスを疑似判定します。
                    </p>
                    <ImageAnalysisPanel ticker={ticker} />
                </div>
            </section>
        );
    }

    function ServiceModal({ service, onClose, riskValues, setRiskValues, riskResult }) {
        const isRisk = service.id === "risk";

        return (
            <div className="modal-backdrop" onClick={onClose}>
                <div className="modal" onClick={(event) => event.stopPropagation()}>
                    <div className="modal-header">
                        <div>
                            <h2>{service.name}</h2>
                            <p>{service.desc}</p>
                        </div>
                        <button className="close-button" onClick={onClose} type="button" aria-label="閉じる">×</button>
                    </div>

                    {isRisk ? (
                        <RiskTool
                            riskValues={riskValues}
                            setRiskValues={setRiskValues}
                            riskResult={riskResult}
                        />
                    ) : (
                        <ServiceMockup service={service} />
                    )}
                </div>
            </div>
        );
    }

    function RiskTool({ riskValues, setRiskValues, riskResult }) {
        function updateField(field, value) {
            setRiskValues((current) => ({ ...current, [field]: value }));
        }

        return (
            <>
                <div className="form-grid">
                    <div className="field">
                        <label>口座残高（円）</label>
                        <input value={riskValues.balance} type="number" onChange={(event) => updateField("balance", event.target.value)} />
                    </div>
                    <div className="field">
                        <label>許容リスク（%）</label>
                        <input value={riskValues.riskPercent} type="number" step="0.1" onChange={(event) => updateField("riskPercent", event.target.value)} />
                    </div>
                    <div className="field">
                        <label>損切り幅（pips）</label>
                        <input value={riskValues.stopPips} type="number" step="0.1" onChange={(event) => updateField("stopPips", event.target.value)} />
                    </div>
                    <div className="field">
                        <label>1ロットあたりpip価値（円）</label>
                        <input value={riskValues.pipValue} type="number" step="10" onChange={(event) => updateField("pipValue", event.target.value)} />
                    </div>
                </div>
                <div className="result-panel">
                    <p>許容損失額</p>
                    <strong>{Math.round(riskResult.riskAmount).toLocaleString("ja-JP")} 円</strong>
                    <p>推奨ポジションサイズ: {riskResult.lots.toFixed(2)} ロット</p>
                    <p>概算pip価値: {Math.round(riskResult.pipValuePerLot).toLocaleString("ja-JP")} 円 / pip</p>
                </div>
            </>
        );
    }

    function ServiceMockup({ service }) {
        const details = {
            signal: ["本日の優先通知", "GOLD レジスタンス接近", "BTC 急変動アラート"],
            learning: ["ローソク足基礎", "資金管理", "AI分析の読み方"],
            news: ["米金利見通し", "原油在庫速報", "暗号資産ETFフロー"],
            backtest: ["勝率 64.8%", "最大DD 7.2%", "平均RR 1.92"],
        };

        return (
            <div className="mock-grid">
                {(details[service.id] || ["準備中", "データ接続待機", "近日公開"]).map((item) => (
                    <div className="mock-card" key={item}>
                        <strong>{item}</strong>
                        <span>実運用ではRESTまたはWebSocketから取得した状態に置き換えられます。</span>
                    </div>
                ))}
            </div>
        );
    }

    function VaultView() {
        return (
            <section className="card placeholder-view">
                <div className="section-title">
                    <h2>保管庫</h2>
                    <span className="mini-label">分析履歴</span>
                </div>
                <div className="mock-grid">
                    <div className="mock-card">
                        <strong>保存済みAIレポート</strong>
                        <span>画像分析、売買シナリオ、リスク計算の履歴をここに保存できます。</span>
                    </div>
                    <div className="mock-card">
                        <strong>ウォッチリスト</strong>
                        <span>重要銘柄と価格アラートをまとめて管理します。</span>
                    </div>
                    <div className="mock-card">
                        <strong>取引ノート</strong>
                        <span>エントリー根拠と結果を記録し、AI改善に活用します。</span>
                    </div>
                </div>
            </section>
        );
    }

    function MarketView() {
        return (
            <section className="card placeholder-view">
                <div className="section-title">
                    <h2>マーケット</h2>
                    <span className="mini-label">ライブ概況</span>
                </div>
                <div className="watchlist">
                    <div className="watch-tile">
                        <strong className="up">ドル円 強気</strong>
                        <span>米金利上昇を背景に押し目買いが優勢です。</span>
                    </div>
                    <div className="watch-tile">
                        <strong className="up">ゴールド 上昇</strong>
                        <span>安全資産需要とインフレ警戒で高値圏を維持しています。</span>
                    </div>
                    <div className="watch-tile">
                        <strong className="down">BTC 調整</strong>
                        <span>短期過熱感から15分足では戻り売りが出やすい局面です。</span>
                    </div>
                </div>
            </section>
        );
    }

    ReactDOM.createRoot(document.getElementById("root")).render(<App />);
</script>
</body>
</html>
"""


components.html(APP_HTML, height=1100, scrolling=True)