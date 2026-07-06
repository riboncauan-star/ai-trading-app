import json
import os
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


st.set_page_config(
    page_title="AIマルチ分析",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)


CONFIG = {
    "marketDataProxyUrl": os.getenv("MARKET_DATA_PROXY_URL", ""),
    "marketDataProxyPath": os.getenv("MARKET_DATA_PROXY_PATH", "/ohlcv"),
    "brokerApiBaseUrl": os.getenv("BROKER_API_BASE_URL", ""),
    "brokerApiPath": os.getenv("BROKER_API_OHLCV_PATH", "/ohlcv"),
    "mt5BridgeUrl": os.getenv("MT5_BRIDGE_URL", ""),
    "mt5BridgePath": os.getenv("MT5_BRIDGE_OHLCV_PATH", "/ohlcv"),
    "economicCalendarUrl": os.getenv("ECONOMIC_CALENDAR_URL", ""),
    "economicCalendarPath": os.getenv("ECONOMIC_CALENDAR_PATH", "/events"),
}


st.markdown(
    """
    <style>
        .stApp, body, [data-testid="stAppViewContainer"], [data-testid="stHeader"] {
            background: #050505 !important;
            color: #f4ead2 !important;
        }
        [data-testid="stToolbar"], footer { display: none !important; }
        .block-container {
            max-width: 1180px;
            padding: 0.25rem 0.25rem 1rem;
        }
        iframe {
            border-radius: 24px;
            border: 1px solid rgba(212, 175, 55, 0.28);
            background: #050505;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


html = Path(__file__).with_name("app.html").read_text(encoding="utf-8")
html = html.replace("__APP_CONFIG__", json.dumps(CONFIG, ensure_ascii=False))
components.html(html, height=2400, scrolling=True)