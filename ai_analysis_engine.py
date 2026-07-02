"""AI multi-asset trading analysis engine for Python callers.

This module mirrors the Streamlit/React demo logic in Python so the analysis can
be reused by a future REST API, MT5 bridge, batch job, or native Streamlit UI.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal


Direction = Literal["UP", "DOWN", "WAIT"]
Judgment = Literal["Buy", "Sell", "Wait"]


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
    direction: Direction
    signal: str
    momentum_factor: float


@dataclass(frozen=True)
class IndicatorItem:
    name: str
    value: str
    signal: str
    impact: str
    comment: str


@dataclass(frozen=True)
class IndicatorAnalysis:
    score: int
    bias: str
    summary: str
    items: tuple[IndicatorItem, ...]


@dataclass(frozen=True)
class MomentumAnalysis:
    score: int
    strength: str
    atr_percent: float
    atr_display: str
    extension_multiplier: float
    impulse: str
    exhaustion_risk: str
    target_policy: str


@dataclass(frozen=True)
class TradePlan:
    entry_zone: str
    target1: str
    target2: str
    stop: str
    risk_reward: str
    invalidation: str
    strategy: str
    target_rationale: str


@dataclass(frozen=True)
class AnalysisReport:
    symbol: str
    timeframe: str
    judgment: Judgment
    japanese: str
    confidence: int
    strategy: str
    technical: str
    indicators: IndicatorAnalysis
    momentum: MomentumAnalysis
    fundamental: str
    psychology: str
    entry_zone: str
    target1: str
    target2: str
    stop: str
    risk_reward: str
    invalidation: str
    target_rationale: str
    notice: str = "この分析は投資判断の補助情報です。実際の取引では資金管理を徹底し、最終判断はご自身で行ってください。"

    def to_dict(self) -> dict:
        return asdict(self)


SYMBOL_SETTINGS: dict[str, SymbolSettings] = {
    "USD/JPY": SymbolSettings("fx", 162.17, 3, 0.00055, "¥", "FX:USDJPY"),
    "EUR/USD": SymbolSettings("fx", 1.1735, 5, 0.00050, "$", "FX:EURUSD"),
    "GBP/USD": SymbolSettings("fx", 1.3682, 5, 0.00070, "$", "FX:GBPUSD"),
    "GOLD": SymbolSettings("futures", 3964.66, 2, 0.00120, "$", "OANDA:XAUUSD"),
    # XAUEUR is intentionally independent from GOLD/XAUUSD.
    "XAUEUR": SymbolSettings("futures", 3500.00, 2, 0.00125, "€", "OANDA:XAUEUR"),
    "原油 WTI": SymbolSettings("futures", 82.35, 2, 0.00160, "$", "TVC:USOIL"),
    "日経225": SymbolSettings("futures", 40850.0, 0, 0.00090, "¥", "TVC:NI225"),
    "BTC/USDT": SymbolSettings("crypto", 59782.90, 2, 0.00200, "$", "BINANCE:BTCUSDT"),
    "ETH/USDT": SymbolSettings("crypto", 3384.20, 2, 0.00240, "$", "BINANCE:ETHUSDT"),
    "SOL/USDT": SymbolSettings("crypto", 145.62, 2, 0.00300, "$", "BINANCE:SOLUSDT"),
}


TIMEFRAMES: dict[str, TimeframeSettings] = {
    "月足": TimeframeSettings("長期投資", "UP", "買い / UP", 1.28),
    "週足": TimeframeSettings("スイング投資", "UP", "買い / UP", 1.18),
    "日足": TimeframeSettings("ポジショントレード", "UP", "様子見から買い / UP", 1.05),
    "4時間足": TimeframeSettings("短期スイング", "UP", "買い / UP", 0.96),
    "1時間足": TimeframeSettings("デイトレード", "DOWN", "売り / DOWN", 0.86),
    "15分足": TimeframeSettings("スキャルピング", "DOWN", "売り / DOWN", 0.74),
}


FUNDAMENTALS: dict[str, tuple[str, str]] = {
    "fx": ("中立からやや強気", "金利差、中央銀行政策、雇用統計、CPIを確認しながら方向感を評価します。"),
    "futures": ("強気", "金利低下観測、インフレ期待、ドル指数、リスクオン/オフの変化が価格を支えやすい状態です。"),
    "crypto": ("やや強気", "ETF資金流入、オンチェーン指標、主要取引所出来高、リスク資産センチメントを統合します。"),
}


def normalize_symbol(symbol: str) -> str:
    normalized = symbol.strip().upper().replace("-", "/")
    aliases = {
        "USDJPY": "USD/JPY",
        "EURUSD": "EUR/USD",
        "GBPUSD": "GBP/USD",
        "XAUUSD": "GOLD",
        "BTCUSDT": "BTC/USDT",
        "ETHUSDT": "ETH/USDT",
        "SOLUSDT": "SOL/USDT",
    }
    if normalized == "XAUEUR":
        return "XAUEUR"
    return aliases.get(normalized.replace("/", ""), normalized)


def detect_symbol_from_filename(filename: str) -> str | None:
    compact = "".join(ch for ch in filename.upper() if ch.isalnum())
    if "XAUEUR" in compact:
        return "XAUEUR"
    if "XAUUSD" in compact or "GOLD" in compact:
        return "GOLD"
    for compact_name, symbol in {
        "USDJPY": "USD/JPY",
        "EURUSD": "EUR/USD",
        "GBPUSD": "GBP/USD",
        "BTCUSDT": "BTC/USDT",
        "ETHUSDT": "ETH/USDT",
        "SOLUSDT": "SOL/USDT",
    }.items():
        if compact_name in compact:
            return symbol
    return None


def format_price(symbol: str, price: float) -> str:
    settings = _settings(symbol)
    return f"{settings.currency}{price:,.{settings.decimals}f}"


def calculate_trade_levels(symbol: str, price: float, direction: Direction) -> dict[str, str]:
    settings = _settings(symbol)
    if direction == "DOWN":
        levels = {
            "entry": price * 1.0006,
            "target": price * 0.9962,
            "stop": price * 1.0024,
        }
    else:
        levels = {
            "entry": price * 0.9994,
            "target": price * 1.0038,
            "stop": price * 0.9976,
        }
    return {key: _round(value, settings.decimals) for key, value in levels.items()}


def build_indicator_analysis(judgment: Judgment, timeframe: str) -> IndicatorAnalysis:
    if judgment == "Wait":
        return IndicatorAnalysis(
            score=58,
            bias="中立",
            summary="RSI、MACD、移動平均線が明確に同方向へそろっていないため、方向感の確定待ちです。",
            items=(
                IndicatorItem("RSI", "48〜52", "中立", "中", "50付近で推移しており、買いと売りの勢力が拮抗しています。"),
                IndicatorItem("MACD", "ゼロライン付近", "中立", "中", "シグナル線との距離が小さく、だましを避けるため確定足を待つ局面です。"),
                IndicatorItem("移動平均線", "20MAと50MAが接近", "方向待ち", "高", f"{timeframe}では短期線と中期線の傾きが弱く、ブレイク方向を確認します。"),
                IndicatorItem("ボリンジャーバンド", "収縮", "ブレイク待ち", "中", "バンド幅が狭く、次の値幅拡大に備える局面です。"),
            ),
        )

    if judgment == "Sell":
        return IndicatorAnalysis(
            score=76,
            bias="弱気",
            summary="RSIの反落、MACDのデッドクロス、移動平均線の下向き配列が重なり、戻り売りの根拠を補強しています。",
            items=(
                IndicatorItem("RSI", "62 → 48", "買われ過ぎ圏から反落", "高", "上昇の勢いが鈍化し、戻り局面で売り圧力が出やすい状態です。"),
                IndicatorItem("MACD", "デッドクロス", "売り優勢", "高", "MACD線がシグナル線を下抜け、短期モメンタムの悪化を示します。"),
                IndicatorItem("移動平均線", "20MA < 50MA", "下降配列", "高", f"{timeframe}では短期線が中期線を下回り、戻り売りの優位性が高まっています。"),
                IndicatorItem("ADX", "24〜28", "下降トレンド確認", "中", "トレンド強度が一定以上あり、逆張り買いよりも順張り売りを優先します。"),
                IndicatorItem("ATR", "やや拡大", "損切り幅を広めに管理", "中", "ボラティリティ拡大により、浅い損切りはノイズで刈られやすい状態です。"),
                IndicatorItem("ボリンジャーバンド", "ミドルライン下", "上値抵抗", "中", "価格がミドルラインを回復できず、戻り売りポイントとして意識されます。"),
            ),
        )

    return IndicatorAnalysis(
        score=82,
        bias="強気",
        summary="RSIの反転上昇、MACDのゴールデンクロス、移動平均線の上向き配列が重なり、押し目買いの根拠を補強しています。",
        items=(
            IndicatorItem("RSI", "42 → 58", "売られ過ぎ圏から反転", "高", "過熱しすぎず上向きへ転換しており、買い余地が残っています。"),
            IndicatorItem("MACD", "ゴールデンクロス", "買い優勢", "高", "MACD線がシグナル線を上抜け、短期モメンタムの改善を示します。"),
            IndicatorItem("移動平均線", "20MA > 50MA", "上昇配列", "高", f"{timeframe}では短期線が中期線を上回り、押し目買いの優位性が高まっています。"),
            IndicatorItem("ADX", "25〜30", "上昇トレンド確認", "中", "トレンド強度が一定以上あり、レンジ逆張りより順張り買いを優先します。"),
            IndicatorItem("ATR", "安定から拡大", "値幅拡大余地", "中", "ボラティリティが適度にあり、利確目標までの到達余地を確認できます。"),
            IndicatorItem("ボリンジャーバンド", "ミドルライン上", "下値支持", "中", "価格がミドルライン上で推移し、押し目のサポートとして機能しやすい状態です。"),
        ),
    )


def build_momentum_analysis(
    symbol: str,
    timeframe: str,
    judgment: Judgment,
    indicators: IndicatorAnalysis,
) -> MomentumAnalysis:
    settings = _settings(symbol)
    timeframe_factor = TIMEFRAMES.get(timeframe, TIMEFRAMES["日足"]).momentum_factor
    score = min(100, indicators.score + (3 if timeframe_factor >= 1 and judgment != "Wait" else 0))
    if judgment == "Wait":
        score = min(62, indicators.score)

    atr_percent = max(settings.volatility * 3.1 * timeframe_factor, settings.volatility + 0.0011)
    extension_multiplier = 1.24 if score >= 82 else 1.08 if score >= 74 else 0.92 if score >= 64 else 0.72
    strength = "強い" if score >= 82 else "十分" if score >= 74 else "弱め" if score >= 64 else "低い"

    if judgment == "Sell":
        impulse = "下降方向へのモメンタムが優勢で、戻り売り後の下方向伸長を優先します。"
    elif judgment == "Wait":
        impulse = "方向感よりもレンジ内の往来が優勢で、利確幅は近めに制限します。"
    else:
        impulse = "上昇方向へのモメンタムが優勢で、押し目買い後の上方向伸長を優先します。"

    exhaustion_risk = (
        "勢いは強い一方、TP2付近では利確圧力が出やすいため分割決済を優先します。"
        if score >= 82
        else "勢いは十分ですが、TP1到達後は建値移動で利益を守ります。"
        if score >= 74
        else "勢いが限定的なため、TP1優先で深追いを避けます。"
    )

    return MomentumAnalysis(
        score=score,
        strength=strength,
        atr_percent=atr_percent,
        atr_display=f"{atr_percent * 100:.2f}%",
        extension_multiplier=extension_multiplier,
        impulse=impulse,
        exhaustion_risk=exhaustion_risk,
        target_policy="TP1は直近の反応が出やすい支持/抵抗帯、TP2はATRとモメンタムを加味した伸長ゾーンとして算出します。",
    )


def calculate_analysis_plan(symbol: str, price: float, judgment: Judgment, momentum: MomentumAnalysis) -> TradePlan:
    settings = _settings(symbol)
    decimals = settings.decimals
    atr = price * momentum.atr_percent
    extension = momentum.extension_multiplier

    def zone(first: float, second: float) -> str:
        return f"{_round(min(first, second), decimals)} 〜 {_round(max(first, second), decimals)}"

    def rr(entry_mid: float, stop: float, target_mid: float) -> str:
        risk = abs(entry_mid - stop)
        reward = abs(target_mid - entry_mid)
        return f"約1:{max(1.0, reward / risk):.1f}" if risk else "算出待ち"

    if judgment == "Sell":
        entry_low = price + atr * 0.12
        entry_high = price + atr * 0.58
        target1_low = price - atr * (0.96 + extension * 0.14)
        target1_high = price - atr * (1.18 + extension * 0.16)
        target2_low = price - atr * (1.72 + extension * 0.34)
        target2_high = price - atr * (2.12 + extension * 0.42)
        stop = price + atr * (0.98 + extension * 0.20)
        return TradePlan(
            entry_zone=zone(entry_low, entry_high),
            target1=zone(target1_low, target1_high),
            target2=zone(target2_low, target2_high),
            stop=_round(stop, decimals),
            risk_reward=rr((entry_low + entry_high) / 2, stop, (target2_low + target2_high) / 2),
            invalidation=f"{_round(stop, decimals)}を明確に上抜け、かつMACDが再度上向きへ反転した場合",
            strategy="戻り売り",
            target_rationale=f"推定ATR {momentum.atr_display} と勢いスコア {momentum.score} を使い、TP1は直近サポート反応帯、TP2は下降モメンタム継続時の伸長ゾーンに設定しています。",
        )

    if judgment == "Wait":
        range_width = atr * 0.82
        return TradePlan(
            entry_zone=zone(price - range_width * 0.35, price + range_width * 0.35),
            target1=zone(price - range_width, price + range_width),
            target2=zone(price - range_width * 1.45, price + range_width * 1.45),
            stop=f"{_round(price - range_width * 1.12, decimals)} / {_round(price + range_width * 1.12, decimals)}",
            risk_reward="約1:1.2",
            invalidation="レンジ上下限のどちらかを明確に抜けるまで見送り",
            strategy="見送り",
            target_rationale=f"勢いスコア {momentum.score} が低いため、利確はレンジ内の短い反応帯を優先し、ブレイク確定まではTP2を狙いすぎない設計です。",
        )

    entry_low = price - atr * 0.58
    entry_high = price - atr * 0.12
    target1_low = price + atr * (0.96 + extension * 0.14)
    target1_high = price + atr * (1.18 + extension * 0.16)
    target2_low = price + atr * (1.72 + extension * 0.34)
    target2_high = price + atr * (2.12 + extension * 0.42)
    stop = price - atr * (0.98 + extension * 0.20)
    return TradePlan(
        entry_zone=zone(entry_low, entry_high),
        target1=zone(target1_low, target1_high),
        target2=zone(target2_low, target2_high),
        stop=_round(stop, decimals),
        risk_reward=rr((entry_low + entry_high) / 2, stop, (target2_low + target2_high) / 2),
        invalidation=f"{_round(stop, decimals)}を明確に下抜け、かつMACDが再度下向きへ反転した場合",
        strategy="押し目買い",
        target_rationale=f"推定ATR {momentum.atr_display} と勢いスコア {momentum.score} を使い、TP1は直近レジスタンス反応帯、TP2は上昇モメンタム継続時の伸長ゾーンに設定しています。",
    )


def build_analysis_report(
    symbol: str,
    price: float | None = None,
    timeframe: str = "15分足",
    requested_side: Direction | Literal["auto"] = "auto",
) -> AnalysisReport:
    symbol = normalize_symbol(symbol)
    settings = _settings(symbol)
    timeframe_settings = TIMEFRAMES.get(timeframe, TIMEFRAMES["15分足"])
    direction = timeframe_settings.direction if requested_side == "auto" else requested_side
    judgment: Judgment = "Sell" if direction == "DOWN" else "Wait" if direction == "WAIT" else "Buy"
    japanese = "売り" if judgment == "Sell" else "見送り" if judgment == "Wait" else "買い"
    base_price = settings.base_price if price is None else float(price)

    indicators = build_indicator_analysis(judgment, timeframe)
    momentum = build_momentum_analysis(symbol, timeframe, judgment, indicators)
    plan = calculate_analysis_plan(symbol, base_price, judgment, momentum)
    confidence = _confidence(judgment, indicators.score, momentum.score)
    fundamental_tone, fundamental_reason = FUNDAMENTALS[settings.category]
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

    return AnalysisReport(
        symbol=symbol,
        timeframe=timeframe,
        judgment=judgment,
        japanese=japanese,
        confidence=confidence,
        strategy=plan.strategy,
        technical=f"{technical_prefix}{indicators.summary} {momentum.impulse}",
        indicators=indicators,
        momentum=momentum,
        fundamental=f"ファンダメンタル評価: {fundamental_tone}。理由: {fundamental_reason}",
        psychology=psychology,
        entry_zone=plan.entry_zone,
        target1=plan.target1,
        target2=plan.target2,
        stop=plan.stop,
        risk_reward=plan.risk_reward,
        invalidation=plan.invalidation,
        target_rationale=plan.target_rationale,
    )


def _confidence(judgment: Judgment, indicator_score: int, momentum_score: int) -> int:
    if judgment == "Sell":
        return round(62 + indicator_score * 0.07 + momentum_score * 0.08)
    if judgment == "Wait":
        return round(50 + indicator_score * 0.08 + momentum_score * 0.08)
    return round(66 + indicator_score * 0.07 + momentum_score * 0.08)


def _settings(symbol: str) -> SymbolSettings:
    symbol = normalize_symbol(symbol)
    if symbol not in SYMBOL_SETTINGS:
        raise ValueError(f"Unsupported symbol: {symbol}")
    return SYMBOL_SETTINGS[symbol]


def _round(value: float, decimals: int) -> str:
    return f"{value:.{decimals}f}"


if __name__ == "__main__":
    report = build_analysis_report("XAUEUR", timeframe="4時間足", requested_side="UP")
    print(report.to_dict())
