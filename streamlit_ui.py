from __future__ import annotations

from collections import defaultdict

import streamlit as st
import streamlit.components.v1 as components

from ai_analysis_engine import (
    SYMBOL_SETTINGS,
    TIMEFRAMES,
    build_analysis_report,
    format_price,
)


CATEGORY_LABELS = {
    "fx": "為替 FX",
    "futures": "先物",
    "crypto": "暗号通貨",
}


DIRECTION_OPTIONS = {
    "時間足から自動": "auto",
    "Buy（買い）": "UP",
    "Sell（売り）": "DOWN",
    "Wait（見送り）": "WAIT",
}


def render_python_analysis_panel() -> None:
    """Render a Streamlit screen connected directly to the Python engine."""

    _inject_panel_style()
    symbols_by_category = _symbols_by_category()

    st.markdown(
        """
        <section class="python-hero">
            <div class="python-eyebrow">Python Engine Connected</div>
            <h1>AIマルチ分析 Python連携アプリ</h1>
            <p>Python分析エンジンと画面を合体。XAUEUR、インディケーター、勢い分析、利確ゾーンをPython側で算出します。</p>
        </section>
        """,
        unsafe_allow_html=True,
    )

    with st.container():
        left, right = st.columns([1.05, 0.95], gap="large")

        with left:
            st.markdown('<div class="python-card">', unsafe_allow_html=True)
            st.subheader("分析入力")

            category = st.selectbox(
                "資産カテゴリ",
                options=list(symbols_by_category.keys()),
                format_func=lambda value: CATEGORY_LABELS.get(value, value),
                key="python_category",
            )
            symbol = st.selectbox(
                "分析対象銘柄",
                options=symbols_by_category[category],
                key="python_symbol",
            )
            timeframe = st.selectbox(
                "分析対象時間足",
                options=list(TIMEFRAMES.keys()),
                index=list(TIMEFRAMES.keys()).index("4時間足"),
                key="python_timeframe",
            )
            direction_label = st.selectbox(
                "売買判断",
                options=list(DIRECTION_OPTIONS.keys()),
                key="python_direction",
            )
            default_price = SYMBOL_SETTINGS[symbol].base_price
            price = st.number_input(
                "分析基準価格",
                min_value=0.0,
                value=float(default_price),
                step=_price_step(symbol),
                format=f"%.{SYMBOL_SETTINGS[symbol].decimals}f",
                key=f"python_price_{symbol}",
            )

            st.markdown("### チャート画像貼り付け分析")
            st.caption("iPhone/Replitでは直接貼り付けが制限される場合があります。スクショを写真またはファイルに保存して、ここからアップロードしてください。")
            uploaded = st.file_uploader(
                "チャート画像を貼り付け/アップロード（スマホはスクショ保存→選択）",
                type=["png", "jpg", "jpeg"],
                key="python_chart_image",
            )
            if uploaded is not None:
                st.image(uploaded, caption="分析対象チャート画像", use_container_width=True)
                st.success(f"画像を読み込みました: {uploaded.name}")

            analyze = st.button("PythonエンジンでAI分析", type="primary", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

        with right:
            _render_tradingview_card(symbol)

    if analyze:
        report = build_analysis_report(
            symbol=symbol,
            price=price,
            timeframe=timeframe,
            requested_side=DIRECTION_OPTIONS[direction_label],
        )
        _render_report(report, uploaded.name if uploaded is not None else None)
    else:
        st.info("入力を確認して「PythonエンジンでAI分析」を押すと、Python側で算出したレポートが表示されます。")

def _render_tradingview_card(symbol: str) -> None:
    settings = SYMBOL_SETTINGS[symbol]
    url = f"https://s.tradingview.com/widgetembed/?symbol={settings.trading_view_symbol}&interval=15&theme=dark"
    st.markdown('<div class="python-card">', unsafe_allow_html=True)
    st.subheader("TradingViewチャート")
    components.html(
        f"""
        <iframe
            title="{symbol} TradingView"
            src="{url}"
            style="width:100%;height:430px;border:0;border-radius:18px;background:#050505;"
        ></iframe>
        """,
        height=450,
        scrolling=False,
    )
    st.markdown("</div>", unsafe_allow_html=True)


def _render_report(report, image_name: str | None = None) -> None:
    st.markdown('<div class="python-card report-card">', unsafe_allow_html=True)
    st.subheader(f"Python AI分析レポート: {report.symbol}")

    metric_cols = st.columns(4)
    metric_cols[0].metric("AI総合判断", f"{report.judgment}（{report.japanese}）")
    metric_cols[1].metric("信頼度", f"{report.confidence}%")
    metric_cols[2].metric("勢い", f"{report.momentum.strength} / {report.momentum.score}")
    metric_cols[3].metric("推定ATR", report.momentum.atr_display)

    trade_cols = st.columns(5)
    trade_cols[0].metric("エントリーゾーン", report.entry_zone)
    trade_cols[1].metric("利確目標1", report.target1)
    trade_cols[2].metric("利確目標2", report.target2)
    trade_cols[3].metric("損切り価格", report.stop)
    trade_cols[4].metric("RR比", report.risk_reward)

    st.markdown("#### 分析コメント")
    if image_name:
        st.success(f"画像分析入力: {image_name}")
    else:
        st.info("画像未アップロード: 銘柄・価格・時間足の入力値から分析しています。")
    st.write(report.technical)
    st.write(report.fundamental)
    st.write(report.psychology)

    st.markdown("#### 勢い分析・利確ゾーン根拠")
    momentum_cols = st.columns(2)
    momentum_cols[0].info(report.target_rationale)
    momentum_cols[1].warning(report.momentum.exhaustion_risk)

    st.markdown("#### インディケーター評価")
    st.dataframe(
        [
            {
                "インディケーター": item.name,
                "状態": item.value,
                "シグナル": item.signal,
                "重要度": item.impact,
                "コメント": item.comment,
            }
            for item in report.indicators.items
        ],
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("#### 無効化条件")
    st.error(report.invalidation)
    st.caption(report.notice)
    st.markdown("</div>", unsafe_allow_html=True)


def _symbols_by_category() -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    for symbol, settings in SYMBOL_SETTINGS.items():
        grouped[settings.category].append(symbol)
    return dict(grouped)


def _price_step(symbol: str) -> float:
    decimals = SYMBOL_SETTINGS[symbol].decimals
    if decimals <= 0:
        return 1.0
    return 10 ** -decimals


def _inject_panel_style() -> None:
    st.markdown(
        """
        <style>
            .python-hero {
                margin: 22px auto 18px;
                max-width: 1180px;
                padding: 26px;
                border: 1px solid rgba(212, 175, 55, 0.32);
                border-radius: 28px;
                background:
                    radial-gradient(circle at 10% 0%, rgba(212, 175, 55, 0.22), transparent 34%),
                    linear-gradient(145deg, rgba(26, 26, 26, 0.96), rgba(0, 0, 0, 0.96));
                box-shadow: 0 20px 70px rgba(0, 0, 0, 0.45);
            }
            .python-hero h1 {
                color: #fff8df !important;
                margin: 4px 0 8px;
                letter-spacing: -0.04em;
            }
            .python-hero p {
                color: #b7ae96;
                line-height: 1.7;
            }
            .python-eyebrow {
                color: #D4AF37;
                font-size: 12px;
                letter-spacing: 0.18em;
                text-transform: uppercase;
            }
            .python-card {
                border: 1px solid rgba(212, 175, 55, 0.28);
                border-radius: 24px;
                padding: 18px;
                margin-bottom: 16px;
                background: linear-gradient(145deg, rgba(212, 175, 55, 0.08), rgba(26, 26, 26, 0.96));
                box-shadow: 0 14px 42px rgba(0, 0, 0, 0.42);
            }
            .report-card {
                max-width: 1180px;
                margin-left: auto;
                margin-right: auto;
            }
            div[data-testid="stMetric"] {
                border: 1px solid rgba(212, 175, 55, 0.16);
                border-radius: 16px;
                padding: 12px;
                background: rgba(0, 0, 0, 0.24);
            }
        </style>
        """,
        unsafe_allow_html=True,
    )
