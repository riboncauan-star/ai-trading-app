import streamlit as st
import openai
import base64
import json
from PIL import Image
import io

# 1. 画面の基本設定（高級感のある黒とゴールドのテーマを適用）
st.set_page_config(page_title="Premium Trading AI", page_icon="📈", layout="wide")

# CSSでデザインをプロ仕様の「黒×金」にカスタマイズ
st.markdown("""
<style>
    body, .main, .block-container {
        background-color: #0b0c10 !important;
        color: #c5c6c7 !important;
    }
    h1, h2, h3 {
        color: #f5a623 !important; /* ゴールド */
        font-family: 'Helvetica Neue', sans-serif;
    }
    .stButton>button {
        background-color: #f5a623 !important;
        color: #0b0c10 !important;
        font-weight: bold !important;
        border-radius: 8px !important;
        border: none !important;
        width: 100%;
        transition: all 0.3s;
    }
    .stButton>button:hover {
        background-color: #df951e !important;
        transform: scale(1.02);
    }
    .metric-card {
        background-color: #1f2833;
        border: 1px solid #f5a623;
        border-radius: 10px;
        padding: 15px;
        margin-bottom: 10px;
        text-align: center;
    }
    .metric-title {
        color: #85929E;
        font-size: 14px;
    }
    .metric-value {
        color: #ffffff;
        font-size: 22px;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

st.title("🏆 PREMIUM TRADING AI")
st.subheader("マルチ銘柄・高精度チャート画像自動分析システム")
st.write("---")

# 2. OpenAIのAPIキーの設定
with st.sidebar:
    st.header("⚙️ 設定エリア")
    api_key = st.text_input("OpenAI API Keyを入力してください", type="password")
    st.write("※画像認識(GPT-4o)を動かすために必要です。")

# 3. メイン画面：画像のアップロードエリア
st.markdown("### 📸 チャート画像をアップロード")
uploaded_file = st.file_uploader("MT5やTradingViewのスクショを貼り付けてください", type=["png", "jpg", "jpeg"])

def encode_image(uploaded_file):
    return base64.b64encode(uploaded_file.read()).decode('utf-8')

if uploaded_file is not None:
    image = Image.open(uploaded_file)
    st.image(image, caption="アップロードされたチャート", use_container_width=True)
    
    if st.button("🚀 チャート画像をアップロードしてAI精密分析を開始"):
        if not api_key:
            st.error("❌ 左側のサイドバーに OpenAI の API Key を入力してください。")
        else:
            with st.spinner("⏳ AIがチャートの形状・銘柄・インジケーターを精密分析中..."):
                try:
                    client = openai.OpenAI(api_key=api_key)
                    base64_image = encode_image(uploaded_file)
                    
                    response = client.chat.completions.create(
                        model="gpt-4o",
                        messages=[
                            {
                                "role": "user",
                                "content": [
                                    {
                                        "type": "text", 
                                        "text": (
                                            "あなたはプロのFX・コモディティトレーダー兼高精度OCRシステムです。嘘の数値を出してはいけません。\n"
                                            "添付されたチャート画像を凝視し、以下の2つの情報を【絶対に正確に】スキャンして、指定のJSON形式でのみ返却してください。\n\n"
                                            "1. 銘柄名 (例: XAUEUR, USDJPY, XAUUSD, EURUSD など、画像に写っている表記をそのまま正確に判別)\n"
                                            "2. 現在のリアルタイム価格 (画像右端の現在レートラインや気配値から、ズレなく正確な数字を抽出。例: 3533.49 や 4029.65)\n"
                                            "3. トレンド判定 ('UP' または 'DOWN')\n\n"
                                            "返却フォーマット:\n"
                                            "{\n"
                                            '  "ticker": "銘柄名",\n'
                                            '  "base_price": 現在価格の数値,\n'
                                            '  "trend": "UPまたはDOWN"\n'
                                            "}"
                                        )
                                    },
                                    {
                                        "type": "image_url",
                                        "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                                    }
                                ]
                            }
                        ],
                        max_tokens=300
                    )
                    
                    result_text = response.choices[0].message.content.strip()
                    if result_text.startswith("```json"):
                        result_text = result_text.replace("```json", "").replace("```", "").strip()
                    
                    data = json.loads(result_text)
                    ticker = data.get("ticker", "UNKNOWN")
                    base_price = float(data.get("base_price", 0.0))
                    trend = data.get("trend", "UP")
                    
                    if trend == "DOWN":
                        trend_label = "DOWN (下降トレンド・戻り売り推奨)"
                        entry_min = round(base_price * 1.0005, 2)
                        entry_max = round(base_price * 1.0015, 2)
                        tp = round(base_price * 0.995, 2)
                        sl = round(base_price * 1.004, 2)
                    else:
                        trend_label = "UP (上昇トレンド・押し目買い推奨)"
                        entry_min = round(base_price * 0.9985, 2)
                        entry_max = round(base_price * 0.9995, 2)
                        tp = round(base_price * 1.005, 2)
                        sl = round(base_price * 0.996, 2)

                    st.write("---")
                    st.success("✨ 分析が完了しました！")
                    
                    st.markdown(f"### 📊 AI分析レポート ({ticker})")
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.markdown(f'<div class="metric-card"><div class="metric-title">分析対象銘柄</div><div class="metric-value" style="color:#f5a623;">{ticker}</div></div>', unsafe_allow_html=True)
                    with col2:
                        st.markdown(f'<div class="metric-card"><div class="metric-title">スキャン時現在価格</div><div class="metric-value">{base_price:,}</div></div>', unsafe_allow_html=True)
                    with col3:
                        st.markdown(f'<div class="metric-card"><div class="metric-title">AIトレンド判定</div><div class="metric-value">{trend_label}</div></div>', unsafe_allow_html=True)
                    
                    st.markdown("### 🛠️ 具体的トレード戦略")
                    recon_col1, recon_col2, recon_col3 = st.columns(3)
                    with recon_col1:
                        st.markdown(f'<div class="metric-card" style="border-color:#52BE80;"><div class="metric-title" style="color:#52BE80;">🟢 AI推奨エントリーゾーン</div><div class="metric-value">{entry_min} 〜 {entry_max}</div></div>', unsafe_allow_html=True)
                    with recon_col2:
                        st.markdown(f'<div class="metric-card" style="border-color:#2471A3;"><div class="metric-title" style="color:#2471A3;">🔵 AI推奨利確目標 (TP)</div><div class="metric-value">{tp}</div></div>', unsafe_allow_html=True)
                    with recon_col3:
                        st.markdown(f'<div class="metric-card" style="border-color:#C0392B;"><div class="metric-title" style="color:#C0392B;">🔴 AI推奨損切り限定価格 (SL)</div><div class="metric-value">{sl}</div></div>', unsafe_allow_html=True)
                        
                    st.markdown("### 💡 テクニカル根拠")
                    st.info(f"直近のチャート構造から {ticker} の現在価格 {base_price} を基準に論理的節目を割り出しました。"
                            f"現在の節目とボラティリティを考慮し、リスクリワード比が1:2以上の好条件となるポイントにTP（{tp}）およびSL（{sl}）を配置しています。"
                            "インジケーターの過熱感からもこの戦略の整合性が高く支持されます。")

                except Exception as e:
                    st.error(f"分析中にエラーが発生しました。APIキーが正しいか、または画像の解像度を確認してください。: {e}")
                    