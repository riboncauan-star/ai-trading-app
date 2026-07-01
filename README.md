# Crypto Chart Analysis App

仮想通貨チャート分析アプリの Phase 1 実装です。現時点では Binance Spot の実データを取得し、リアルタイム価格とローソク足を表示する機能だけを提供します。

## 重要な免責

- 本ツールは投資助言ではありません。
- 表示価格・ローソク足は取引所APIから取得した実データのみを使用します。
- Buy/Sell シグナル、TP/SL、AI判断は Phase 1 では表示しません。
- 実資金投入前に、バックテストとペーパートレードで十分に検証する前提のアプリです。

## 構成

- `backend/`: FastAPI API
  - REST: `/api/candles`
  - WebSocket: `/ws/candles`
  - 初期ローソク足は CCXT 経由で Binance market-data API から取得
  - リアルタイム更新は Binance Spot market-data WebSocket の kline stream から取得
- `frontend/`: React + TypeScript + TradingView Lightweight Charts

## 起動方法

### Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

別ターミナルで実行します。

```bash
cd frontend
npm install
npm run dev
```

ブラウザで `http://localhost:5173` を開きます。

## Phase 1 完了条件

- 1取引所（Binance Spot）から実データを取得する
- 1銘柄ずつ、選択した時間足のローソク足を表示する
- WebSocketで未確定足を更新する
- 接続状態、取得元、最終更新時刻を常時表示する
- ダミー価格や断定的な売買判断を表示しない
