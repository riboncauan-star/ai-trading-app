import unittest

from ai_analysis_engine import (
    SYMBOL_SETTINGS,
    build_analysis_report,
    calculate_trade_levels,
    detect_symbol_from_filename,
    format_price,
    normalize_symbol,
)


class AiAnalysisEngineTest(unittest.TestCase):
    def test_xaueur_is_independent_from_gold(self):
        self.assertEqual(normalize_symbol("XAUEUR"), "XAUEUR")
        self.assertEqual(detect_symbol_from_filename("mt5_XAUEUR_chart.png"), "XAUEUR")
        self.assertEqual(detect_symbol_from_filename("mt5_XAUUSD_chart.png"), "GOLD")
        self.assertEqual(SYMBOL_SETTINGS["XAUEUR"].base_price, 3500.00)
        self.assertEqual(SYMBOL_SETTINGS["XAUEUR"].currency, "€")
        self.assertNotEqual(SYMBOL_SETTINGS["XAUEUR"].trading_view_symbol, SYMBOL_SETTINGS["GOLD"].trading_view_symbol)

    def test_price_formatting_uses_symbol_decimals(self):
        self.assertEqual(format_price("XAUEUR", 3500), "€3,500.00")
        self.assertEqual(format_price("USD/JPY", 162.1712), "¥162.171")

    def test_buy_report_contains_indicator_and_momentum_analysis(self):
        report = build_analysis_report("XAUEUR", price=3500.0, timeframe="4時間足", requested_side="UP")
        data = report.to_dict()

        self.assertEqual(report.judgment, "Buy")
        self.assertEqual(report.japanese, "買い")
        self.assertEqual(report.strategy, "押し目買い")
        self.assertIn("RSI", [item.name for item in report.indicators.items])
        self.assertIn("MACD", [item.name for item in report.indicators.items])
        self.assertIn("移動平均線", [item.name for item in report.indicators.items])
        self.assertGreaterEqual(report.momentum.score, report.indicators.score)
        self.assertIn("〜", report.target1)
        self.assertIn("〜", report.target2)
        self.assertIn("推定ATR", report.target_rationale)
        self.assertEqual(data["symbol"], "XAUEUR")

    def test_sell_report_uses_downside_target_zones(self):
        report = build_analysis_report("USD/JPY", price=162.17, timeframe="15分足", requested_side="DOWN")
        entry_low, entry_high = _parse_zone(report.entry_zone)
        target1_low, target1_high = _parse_zone(report.target1)
        target2_low, target2_high = _parse_zone(report.target2)

        self.assertEqual(report.judgment, "Sell")
        self.assertGreater(entry_low, 162.17)
        self.assertGreater(entry_high, 162.17)
        self.assertLess(target1_high, 162.17)
        self.assertLess(target2_high, target1_low)
        self.assertLess(target2_low, target1_low)
        self.assertIn("戻り売り", report.strategy)

    def test_trade_levels_still_support_dashboard_cards(self):
        up = calculate_trade_levels("XAUEUR", 3500.0, "UP")
        down = calculate_trade_levels("XAUEUR", 3500.0, "DOWN")

        self.assertEqual(up["entry"], "3497.90")
        self.assertEqual(up["target"], "3513.30")
        self.assertEqual(up["stop"], "3491.60")
        self.assertEqual(down["entry"], "3502.10")
        self.assertEqual(down["target"], "3486.70")
        self.assertEqual(down["stop"], "3508.40")


def _parse_zone(zone: str) -> tuple[float, float]:
    left, right = zone.split("〜")
    return float(left.strip()), float(right.strip())


if __name__ == "__main__":
    unittest.main()
