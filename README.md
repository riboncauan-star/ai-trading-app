# Crypto Chart Analysis App

Bybit BTC/USDT Perpetual の実データを使って、

- ライブ価格/ローソク足表示
- バックエンドでのテクニカル指標計算
- 1分足・Funding Rate・Open Interest の常時蓄積
- 実データのみを使うバックテスト基盤

を提供するアプリです。

## 重要方針

- 本アプリは投資助言ではありません。
- ダミーデータは使いません。
- この実行環境では Bybit REST 履歴取得が使えないため、履歴は Bybit WebSocket から自前蓄積します。

## 起動

通常起動:

```bash
python3 app.py
```

開発時に自動リロードを有効化したい場合のみ:

```bash
APP_RELOAD=1 python3 app.py
```

## 常時蓄積の前提

`python3 app.py` の起動中は、バックグラウンド collector が Bybit WebSocket を常時購読し、以下を SQLite に保存します。

- 確定済み 1分足ローソク足のみ
- Funding Rate
- Open Interest
- 次回 Funding 時刻

保存先:

- `data/market_data.sqlite3`

### 正式本番蓄積開始

- 蓄積開始: `2026-07-01 04:16:38 UTC`
- 起動方法: `python3 app.py`
- 実行形態: 長時間稼働用の collector をバックグラウンドで常時実行

### 再接続ポリシー

collector は WebSocket 断や一時エラー時に再接続します。

- 戦略: exponential backoff
- 初回待機: 1 秒
- 最大待機: 30 秒
- リトライ回数: 無制限

このリトライは **アプリプロセスが生きている間だけ** 有効です。  
プロセス自体が落ちた場合は、アプリ内ロジックだけでは自動復帰できません。

## 常時稼働の運用メモ

Bybit REST 補完が使えないため、欠損を減らすには **collector を長時間安定稼働** させる必要があります。常時稼働環境では、以下のいずれかを推奨します。

### 1. systemd

Linux サーバーで常駐させる場合の第一候補です。

推奨設定例:

- `Restart=always`
- `RestartSec=5`
- `WorkingDirectory=/path/to/repo`
- `ExecStart=/usr/bin/python3 /path/to/repo/app.py`

### 2. pm2

Node 系のプロセスマネージャですが、Python も監視できます。

用途:

- VPS や開発サーバーで簡易常駐
- 再起動時の自動復帰

### 3. Docker restart policy

Docker で動かす場合:

- `--restart unless-stopped`
- または compose の `restart: always`

用途:

- コンテナ基盤での常時稼働
- 再起動時の自動復帰

## 欠損検知 API

### 収集状態

```http
GET /api/storage/status
```

確認できる内容:

- 保存済み確定足本数
- Funding/OI 保存本数
- collector 状態
- reconnect 回数
- gap summary

### 欠損区間一覧

```http
GET /api/storage/gaps?interval=1
```

返却内容:

- `confirmedCandleGaps`
- `derivativesMetricGaps`

各 gap は以下を含みます。

- `startTime`
- `endTime`
- `missingIntervals`
- `intervalMs`

## バックテスト API

### 実行可能性確認

```http
GET /api/backtest/status?interval=1&minCandles=1000
```

### 実行

```http
POST /api/backtest/run
Content-Type: application/json
```

例:

```json
{
  "interval": "1",
  "minCandles": 1000,
  "failOnGaps": false
}
```

### バックテストの挙動

- シグナル判定: **確定足 N の close**
- 約定: **次足 N+1 の open**
- 指標計算: `backend.technical_indicators.compute_technical_indicators`
- 手数料: maker / taker configurable
- スリッページ: bps 指定
- データ不足時: **実行せず不足を明示**
- 欠損がある場合: **デフォルトでは警告付きで続行**
- `failOnGaps=true` の場合: **欠損があれば実行中止**

## 注意

- 現在保存しているのは 1分足のみです。
- 5m / 15m / 1h はバックテスト時に 1分足から resample します。
- 一度 collector が停止して欠損した期間は、この環境では後から Bybit REST で埋められません。
