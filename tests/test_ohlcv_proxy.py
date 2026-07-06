import pytest

from ohlcv_proxy import SYMBOL_MAP, TIMEFRAME_YAHOO, fetch_ohlcv


def test_xaueur_maps_independently():
    assert SYMBOL_MAP["XAUEUR"] == "XAUEUR=X"
    assert SYMBOL_MAP["GOLD"] == "GC=F"
    assert SYMBOL_MAP["XAUEUR"] != SYMBOL_MAP["GOLD"]


def test_timeframe_mapping_exists():
    assert "1H" in TIMEFRAME_YAHOO
    assert "15M" in TIMEFRAME_YAHOO


def test_fetch_ohlcv_raises_on_unknown_symbol():
    with pytest.raises(ValueError):
        fetch_ohlcv("UNKNOWN", "1H", 10)
