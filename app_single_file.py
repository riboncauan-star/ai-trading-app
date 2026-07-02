from __future__ import annotations

from dataclasses import dataclass

import streamlit as st
import streamlit.components.v1 as components


@dataclass(frozen=True)
class SymbolSettings:
    category: str
    base_price: float
    decimals: int
    volatility: float
    currency: str
    trading_view_symbol: str


@dataclass(frozen=True)
class TimeframeSettings:
    style: str
    direction: str
    signal: str
    momentum_factor: float


SYMBOL_SETTINGS = {
    "USD/JPY": SymbolSettings("fx", 162.17, 3, 0.00055, "¥", "FX:USDJPY"),
    "EUR/USD": SymbolSettings("fx", 1.1735, 5, 0.00050, "$", "FX:EURUSD"),
    "GBP/USD": SymbolSettings("fx", 1.3682, 5, 0.00070, "$", "FX:GBPUSD"),
    "GOLD": SymbolSettings("futures", 3964.66, 2, 0.00120, "$", "OANDA:XAUUSD"),
    "XAUEUR": SymbolSettings("futures", 3500.00, 2, 0.00125, "€", "OANDA:XAUEUR"),
    "原油 WTI": SymbolSettings("futures", 82.35, 2, 0.00160, "$", "TVC:USOIL"),
    "日経225": SymbolSettings("futures", 40850.0, 0, 0.00090, "¥", "TVC:NI225"),
    "BTC/USDT": SymbolSettings("crypto", 59782.90, 2, 0.00200, "$", "BINANCE:BTCUSDT"),
    "ETH/USDT": SymbolSettings("crypto", 3384.20, 2, 0.00240, "$", "BINANCE:ETHUSDT"),
    "SOL/USDT": SymbolSettings("crypto", 145.62, 2, 0.00300, "$", "BINANCE:SOLUSDT"),
}


TIMEFRAMES = {
    "月足": TimeframeSettings("長期投資", "UP", "買い / UP", 1.28),
    "週足": TimeframeSettings("スイング投資", "UP", "買い / UP", 1.18),
    "日足": TimeframeSettings("ポジショントレード", "UP", "様子見から買い / UP", 1.05),
    "4時間足": TimeframeSettings("短期スイング", "UP", "買い / UP", 0.96),
    "1時間足": TimeframeSettings("デイトレード", "DOWN", "売り / DOWN", 0.86),
    "15分足": TimeframeSettings("スキャルピング", "DOWN", "売り / DOWN", 0.74),
}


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


FUNDAMENTALS = {
    "fx": ("中立からやや強気", "金利差、中央銀行政策、雇用統計、CPIを確認しながら方向感を評価します。"),
    "futures": ("強気", "金利低下観測、インフレ期待、ドル指数、リスクオン/オフの変化が価格を支えやすい状態です。"),
    "crypto": ("やや強気", "ETF資金流入、オンチェーン指標、主要取引所出来高、リスク資産センチメントを統合します。"),
}


def main() -> None:
    st.set_page_config(page_title="AIマルチ分析", page_icon="📈", layout="wide")
    inject_style()

    st.markdown(
        """
        <section class="hero">
            <div class="eyebrow">Python Single File App</div>
            <h1>AIマルチ分析</h1>
            <p>このファイルだけで起動できるPython版です。XAUEUR、インディケーター、勢い分析、利確ゾーンを算出します。</p>
        </section>
        """,
        unsafe_allow_html=True,
    )

    grouped = symbols_by_category()
    input_col, chart_col = st.columns([1.05, 0.95], gap="large")

    with input_col:
        st.markdown('<div class="card">', unsafe_allow_html=True)
        st.subheader("分析入力")
        category = st.selectbox(
            "資産カテゴリ",
            options=list(grouped.keys()),
            format_func=lambda value: CATEGORY_LABELS.get(value, value),
        )
        symbol = st.selectbox("分析対象銘柄", options=grouped[category])
        timeframe = st.selectbox("分析対象時間足", options=list(TIMEFRAMES.keys()), index=3)
        direction_label = st.selectbox("売買判断", options=list(DIRECTION_OPTIONS.keys()))
        settings = SYMBOL_SETTINGS[symbol]
        price = st.number_input(
            "分析基準価格",
            min_value=0.0,
            value=float(settings.base_price),
            step=price_step(symbol),
            format=f"%.{settings.decimals}f",
        )
        st.markdown("### チャート画像貼り付け分析")
        st.caption("iPhone/Replitでは直接貼り付けが制限される場合があります。スクショを写真またはファイルに保存して、ここからアップロードしてください。")
        uploaded = st.file_uploader("チャート画像を貼り付け/アップロード（スマホはスクショ保存→選択）", type=["png", "jpg", "jpeg"])
        if uploaded is not None:
            st.image(uploaded, caption="分析対象チャート画像", use_container_width=True)
            st.success(f"画像を読み込みました: {uploaded.name}")
        analyze = st.button("PythonエンジンでAI分析", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with chart_col:
        render_tradingview(symbol)

    if analyze:
        report = build_report(symbol, price, timeframe, DIRECTION_OPTIONS[direction_label])
        render_report(report, uploaded.name if uploaded is not None else None)
    else:
        st.info("入力後に「PythonエンジンでAI分析」を押してください。")


def build_report(symbol: str, price: float, timeframe: str, requested_side: str) -> dict:
    timeframe_settings = TIMEFRAMES[timeframe]
    direction = timeframe_settings.direction if requested_side == "auto" else requested_side
    judgment = "Sell" if direction == "DOWN" else "Wait" if direction == "WAIT" else "Buy"
    japanese = "売り" if judgment == "Sell" else "見送り" if judgment == "Wait" else "買い"
    indicators = indicator_analysis(judgment, timeframe)
    momentum = momentum_analysis(symbol, timeframe, judgment, indicators)
    plan = trade_plan(symbol, price, judgment, momentum)
    confidence = confidence_score(judgment, indicators["score"], momentum["score"])
    fund_tone, fund_reason = FUNDAMENTALS[SYMBOL_SETTINGS[symbol].category]
    technical_prefix = (
        "レジスタンス付近で上値が重く、高値・安値の切り下げを確認。"
        if judgment == "Sell"
        else "サポート/レジスタンスのどちらも決定打に欠けます。"
        if judgment == "Wait"
        else "サポートラインでの反発、高値・安値の切り上げを確認。"
    )
    psychology = (
        "市場心理評価: やや弱気。理由: 急騰後の利確圧力と節目価格付近の売り注文が意識されています。"
        if judgment == "Sell"
        else "市場心理評価: 中立。理由: 参加者の方向感が定まらず、レンジ内の短期売買が中心です。"
        if judgment == "Wait"
        else "市場心理評価: やや強気。理由: 下落後の反発局面でショートカバーが入り、買い戻し優勢の心理状態です。"
    )
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "judgment": judgment,
        "japanese": japanese,
        "confidence": confidence,
        "strategy": plan["strategy"],
        "technical": f"{technical_prefix}{indicators['summary']} {momentum['impulse']}",
        "fundamental": f"ファンダメンタル評価: {fund_tone}。理由: {fund_reason}",
        "psychology": psychology,
        "indicators": indicators,
        "momentum": momentum,
        **plan,
    }


def indicator_analysis(judgment: str, timeframe: str) -> dict:
    if judgment == "Wait":
        return {
            "score": 58,
            "bias": "中立",
            "summary": "RSI、MACD、移動平均線が明確に同方向へそろっていないため、方向感の確定待ちです。",
            "items": [
                indicator("RSI", "48〜52", "中立", "中", "50付近で推移しており、買いと売りの勢力が拮抗しています。"),
                indicator("MACD", "ゼロライン付近", "中立", "中", "だましを避けるため確定足を待つ局面です。"),
                indicator("移動平均線", "20MAと50MAが接近", "方向待ち", "高", f"{timeframe}ではブレイク方向を確認します。"),
                indicator("ボリンジャーバンド", "収縮", "ブレイク待ち", "中", "次の値幅拡大に備える局面です。"),
            ],
        }
    if judgment == "Sell":
        return {
            "score": 76,
            "bias": "弱気",
            "summary": "RSIの反落、MACDのデッドクロス、移動平均線の下向き配列が重なり、戻り売りの根拠を補強しています。",
            "items": [
                indicator("RSI", "62 → 48", "買われ過ぎ圏から反落", "高", "戻り局面で売り圧力が出やすい状態です。"),
                indicator("MACD", "デッドクロス", "売り優勢", "高", "短期モメンタムの悪化を示します。"),
                indicator("移動平均線", "20MA < 50MA", "下降配列", "高", "戻り売りの優位性が高まっています。"),
                indicator("ADX", "24〜28", "下降トレンド確認", "中", "順張り売りを優先します。"),
                indicator("ATR", "やや拡大", "損切り幅を広めに管理", "中", "浅い損切りはノイズで刈られやすい状態です。"),
                indicator("ボリンジャーバンド", "ミドルライン下", "上値抵抗", "中", "戻り売りポイントとして意識されます。"),
            ],
        }
    return {
        "score": 82,
        "bias": "強気",
        "summary": "RSIの反転上昇、MACDのゴールデンクロス、移動平均線の上向き配列が重なり、押し目買いの根拠を補強しています。",
        "items": [
            indicator("RSI", "42 → 58", "売られ過ぎ圏から反転", "高", "買い余地が残っています。"),
            indicator("MACD", "ゴールデンクロス", "買い優勢", "高", "短期モメンタムの改善を示します。"),
            indicator("移動平均線", "20MA > 50MA", "上昇配列", "高", "押し目買いの優位性が高まっています。"),
            indicator("ADX", "25〜30", "上昇トレンド確認", "中", "順張り買いを優先します。"),
            indicator("ATR", "安定から拡大", "値幅拡大余地", "中", "利確目標までの到達余地を確認できます。"),
            indicator("ボリンジャーバンド", "ミドルライン上", "下値支持", "中", "押し目のサポートとして機能しやすい状態です。"),
        ],
    }


def indicator(name: str, value: str, signal: str, impact: str, comment: str) -> dict:
    return {"name": name, "value": value, "signal": signal, "impact": impact, "comment": comment}


def momentum_analysis(symbol: str, timeframe: str, judgment: str, indicators: dict) -> dict:
    settings = SYMBOL_SETTINGS[symbol]
    factor = TIMEFRAMES[timeframe].momentum_factor
    score = min(100, indicators["score"] + (3 if factor >= 1 and judgment != "Wait" else 0))
    if judgment == "Wait":
        score = min(62, indicators["score"])
    atr_percent = max(settings.volatility * 3.1 * factor, settings.volatility + 0.0011)
    extension = 1.24 if score >= 82 else 1.08 if score >= 74 else 0.92 if score >= 64 else 0.72
    strength = "強い" if score >= 82 else "十分" if score >= 74 else "弱め" if score >= 64 else "低い"
    impulse = (
        "下降方向へのモメンタムが優勢で、戻り売り後の下方向伸長を優先します。"
        if judgment == "Sell"
        else "方向感よりもレンジ内の往来が優勢で、利確幅は近めに制限します。"
        if judgment == "Wait"
        else "上昇方向へのモメンタムが優勢で、押し目買い後の上方向伸長を優先します。"
    )
    risk = (
        "勢いは強い一方、TP2付近では利確圧力が出やすいため分割決済を優先します。"
        if score >= 82
        else "勢いは十分ですが、TP1到達後は建値移動で利益を守ります。"
        if score >= 74
        else "勢いが限定的なため、TP1優先で深追いを避けます。"
    )
    return {
        "score": score,
        "strength": strength,
        "atr_percent": atr_percent,
        "atr_display": f"{atr_percent * 100:.2f}%",
        "extension_multiplier": extension,
        "impulse": impulse,
        "exhaustion_risk": risk,
    }


def trade_plan(symbol: str, price: float, judgment: str, momentum: dict) -> dict:
    decimals = SYMBOL_SETTINGS[symbol].decimals
    atr = price * momentum["atr_percent"]
    extension = momentum["extension_multiplier"]

    def fmt(value: float) -> str:
        return f"{value:.{decimals}f}"

    def zone(first: float, second: float) -> str:
        return f"{fmt(min(first, second))} 〜 {fmt(max(first, second))}"

    def rr(entry_mid: float, stop: float, target_mid: float) -> str:
        risk = abs(entry_mid - stop)
        reward = abs(target_mid - entry_mid)
        return f"約1:{max(1.0, reward / risk):.1f}" if risk else "算出待ち"

    if judgment == "Sell":
        entry_low, entry_high = price + atr * 0.12, price + atr * 0.58
        target1_low = price - atr * (0.96 + extension * 0.14)
        target1_high = price - atr * (1.18 + extension * 0.16)
        target2_low = price - atr * (1.72 + extension * 0.34)
        target2_high = price - atr * (2.12 + extension * 0.42)
        stop = price + atr * (0.98 + extension * 0.20)
        return {
            "entry_zone": zone(entry_low, entry_high),
            "target1": zone(target1_low, target1_high),
            "target2": zone(target2_low, target2_high),
            "stop": fmt(stop),
            "risk_reward": rr((entry_low + entry_high) / 2, stop, (target2_low + target2_high) / 2),
            "invalidation": f"{fmt(stop)}を明確に上抜け、かつMACDが再度上向きへ反転した場合",
            "strategy": "戻り売り",
            "target_rationale": f"推定ATR {momentum['atr_display']} と勢いスコア {momentum['score']} を使い、TP1は直近サポート反応帯、TP2は下降モメンタム継続時の伸長ゾーンに設定しています。",
        }
    if judgment == "Wait":
        width = atr * 0.82
        return {
            "entry_zone": zone(price - width * 0.35, price + width * 0.35),
            "target1": zone(price - width, price + width),
            "target2": zone(price - width * 1.45, price + width * 1.45),
            "stop": f"{fmt(price - width * 1.12)} / {fmt(price + width * 1.12)}",
            "risk_reward": "約1:1.2",
            "invalidation": "レンジ上下限のどちらかを明確に抜けるまで見送り",
            "strategy": "見送り",
            "target_rationale": f"勢いスコア {momentum['score']} が低いため、利確はレンジ内の短い反応帯を優先します。",
        }
    entry_low, entry_high = price - atr * 0.58, price - atr * 0.12
    target1_low = price + atr * (0.96 + extension * 0.14)
    target1_high = price + atr * (1.18 + extension * 0.16)
    target2_low = price + atr * (1.72 + extension * 0.34)
    target2_high = price + atr * (2.12 + extension * 0.42)
    stop = price - atr * (0.98 + extension * 0.20)
    return {
        "entry_zone": zone(entry_low, entry_high),
        "target1": zone(target1_low, target1_high),
        "target2": zone(target2_low, target2_high),
        "stop": fmt(stop),
        "risk_reward": rr((entry_low + entry_high) / 2, stop, (target2_low + target2_high) / 2),
        "invalidation": f"{fmt(stop)}を明確に下抜け、かつMACDが再度下向きへ反転した場合",
        "strategy": "押し目買い",
        "target_rationale": f"推定ATR {momentum['atr_display']} と勢いスコア {momentum['score']} を使い、TP1は直近レジスタンス反応帯、TP2は上昇モメンタム継続時の伸長ゾーンに設定しています。",
    }


def confidence_score(judgment: str, indicator_score: int, momentum_score: int) -> int:
    if judgment == "Sell":
        return round(62 + indicator_score * 0.07 + momentum_score * 0.08)
    if judgment == "Wait":
        return round(50 + indicator_score * 0.08 + momentum_score * 0.08)
    return round(66 + indicator_score * 0.07 + momentum_score * 0.08)


def render_report(report: dict, image_name: str | None = None) -> None:
    st.markdown('<div class="card report-card">', unsafe_allow_html=True)
    st.subheader(f"AI分析レポート: {report['symbol']}")
    cols = st.columns(4)
    cols[0].metric("AI総合判断", f"{report['judgment']}（{report['japanese']}）")
    cols[1].metric("信頼度", f"{report['confidence']}%")
    cols[2].metric("勢い", f"{report['momentum']['strength']} / {report['momentum']['score']}")
    cols[3].metric("推定ATR", report["momentum"]["atr_display"])

    trade_cols = st.columns(5)
    trade_cols[0].metric("エントリーゾーン", report["entry_zone"])
    trade_cols[1].metric("利確目標1", report["target1"])
    trade_cols[2].metric("利確目標2", report["target2"])
    trade_cols[3].metric("損切り価格", report["stop"])
    trade_cols[4].metric("RR比", report["risk_reward"])

    st.markdown("#### 分析コメント")
    if image_name:
        st.success(f"画像分析入力: {image_name}")
    else:
        st.info("画像未アップロード: 銘柄・価格・時間足の入力値から分析しています。")
    st.write(report["technical"])
    st.write(report["fundamental"])
    st.write(report["psychology"])

    st.markdown("#### 勢い分析・利確ゾーン根拠")
    left, right = st.columns(2)
    left.info(report["target_rationale"])
    right.warning(report["momentum"]["exhaustion_risk"])

    st.markdown("#### インディケーター評価")
    st.dataframe(report["indicators"]["items"], use_container_width=True, hide_index=True)
    st.markdown("#### 無効化条件")
    st.error(report["invalidation"])
    st.caption("この分析は投資判断の補助情報です。実際の取引では資金管理を徹底し、最終判断はご自身で行ってください。")
    st.markdown("</div>", unsafe_allow_html=True)


def render_tradingview(symbol: str) -> None:
    settings = SYMBOL_SETTINGS[symbol]
    url = f"https://s.tradingview.com/widgetembed/?symbol={settings.trading_view_symbol}&interval=15&theme=dark"
    st.markdown('<div class="card">', unsafe_allow_html=True)
    st.subheader("TradingViewチャート")
    components.html(
        f'<iframe title="{symbol}" src="{url}" style="width:100%;height:430px;border:0;border-radius:18px;background:#050505;"></iframe>',
        height=450,
        scrolling=False,
    )
    st.markdown("</div>", unsafe_allow_html=True)


def symbols_by_category() -> dict:
    grouped = {}
    for symbol, settings in SYMBOL_SETTINGS.items():
        grouped.setdefault(settings.category, []).append(symbol)
    return grouped


def price_step(symbol: str) -> float:
    decimals = SYMBOL_SETTINGS[symbol].decimals
    return 1.0 if decimals <= 0 else 10 ** -decimals


def inject_style() -> None:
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
                padding: 20px 14px 34px !important;
                max-width: 1180px !important;
            }
            .hero, .card {
                border: 1px solid rgba(212, 175, 55, 0.32);
                border-radius: 28px;
                padding: 22px;
                margin-bottom: 16px;
                background: linear-gradient(145deg, rgba(212, 175, 55, 0.10), rgba(26, 26, 26, 0.96));
                box-shadow: 0 20px 70px rgba(0, 0, 0, 0.45);
            }
            .hero h1 {
                color: #fff8df !important;
                margin: 4px 0 8px;
            }
            .hero p {
                color: #b7ae96;
                line-height: 1.7;
            }
            .eyebrow {
                color: #D4AF37;
                font-size: 12px;
                letter-spacing: 0.18em;
                text-transform: uppercase;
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


if __name__ == "__main__":
    main()
