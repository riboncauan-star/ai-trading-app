# 3. 画面遷移図・通信フロー

給料自動振り分け家計簿アプリ / フェーズ0成果物

---

## 3.1 画面一覧

必須の4画面に加え、認証とAPIキー管理のための補助画面を定義する。

| ID | 画面名 | パス | 認証 | 区分 |
| --- | --- | --- | --- | --- |
| S-01 | ログイン | `/login` | 不要 | 補助 |
| S-02 | 新規登録 | `/signup` | 不要 | 補助 |
| S-03 | メール確認 | `/verify-email` | 不要 | 補助 |
| S-04 | パスワード再設定要求 | `/password/forgot` | 不要 | 補助 |
| S-05 | パスワード再設定 | `/password/reset` | 不要（トークン） | 補助 |
| **S-10** | **給料入力** | `/salary` | 必要 | **必須4画面** |
| **S-11** | **振り分け設定** | `/rules` | 必要 | **必須4画面** |
| **S-12** | **結果表示** | `/allocations/:id` | 必要 | **必須4画面** |
| **S-13** | **金額調整** | `/allocations/:id/adjust` | 必要 | **必須4画面** |
| S-20 | 履歴一覧（任意機能） | `/history` | 必要 | 補助 |
| S-21 | 設定 / アカウント | `/settings` | 必要 | 補助 |
| S-22 | APIキー管理 | `/settings/api-keys` | 必要 | 補助 |

ログイン後のルートパス `/` は `/salary` へリダイレクトする。

---

## 3.2 画面遷移図

```mermaid
flowchart TD
    Start((アクセス)) --> AuthCheck{有効なセッション?}
    AuthCheck -- いいえ --> S01[S-01 ログイン]
    AuthCheck -- はい --> S10

    S01 -- 新規登録へ --> S02[S-02 新規登録]
    S01 -- パスワードを忘れた --> S04[S-04 再設定要求]
    S02 -- 確認メール送信 --> S03[S-03 メール確認]
    S03 -- 確認完了 --> S10
    S04 -- 再設定メールのリンク --> S05[S-05 パスワード再設定]
    S05 -- 再設定完了 --> S01
    S01 -- ログイン成功 --> S10

    S10[S-10 給料入力] -- ルールを編集 --> S11[S-11 振り分け設定]
    S11 -- 保存して戻る --> S10
    S10 -- 振り分け実行 --> S12[S-12 結果表示]
    S12 -- 金額を調整 --> S13[S-13 金額調整]
    S13 -- 調整を保存 --> S12
    S13 -- 破棄して戻る --> S12
    S12 -- 確定 --> S20[S-20 履歴一覧]
    S12 -- やり直す --> S10

    S10 -- 設定 --> S21[S-21 設定]
    S21 -- APIキー管理 --> S22[S-22 APIキー管理]
    S21 -- ログアウト --> S01
    S20 -- 過去の結果を開く --> S12
```

### 遷移の補足

- S-10 → S-12 は、サーバー側で振り分けを作成（`status = 'draft'`）してから、
  払い出された`allocation.id`を使って `/allocations/:id` へ遷移する。
  これにより結果画面のURLが共有・再訪可能になり、リロードしても内容が失われない。
- S-13 の「破棄して戻る」は、調整開始時点のスナップショットに戻す
  （サーバーへ`reset`相当の更新を送るのではなく、未保存の変更をクライアント側で破棄する）。
- 未確定（`draft`）の振り分けが存在する状態でS-10へ戻った場合、
  「作成中の振り分けがあります」というバナーからS-12へ復帰できる。

---

## 3.3 各画面の要素と主要な操作

### S-10 給料入力

| 要素 | 内容 |
| --- | --- |
| 手取り給料額 | 数値入力（`inputmode="numeric"`）。3桁区切り表示、全角→半角自動変換。0〜1,000,000,000 |
| 対象月 | `YYYY-MM` セレクタ。既定はユーザータイムゾーン基準の当月 |
| 適用ルール | セレクトボックス。既定はデフォルトルール。横に「編集」リンク（→ S-11） |
| 調整モード | ラジオ（残額自動調整 / 差額警告表示）。既定はルールの`default_adjustment_mode` |
| プレビュー | 入力に応じてカテゴリー別の割合と金額をリアルタイム表示（保存なし計算API） |
| 主要操作 | 「振り分ける」ボタン → 振り分けを作成しS-12へ |

### S-11 振り分け設定

| 要素 | 内容 |
| --- | --- |
| ルール選択 | ルール一覧、新規作成、デフォルト指定 |
| カテゴリー行 | カテゴリー名、色、割合(%)入力（小数第2位まで）、削除ボタン |
| 合計表示 | 合計割合をリアルタイム表示。100%でなければ赤字で差分を表示 |
| 補助操作 | 「100%に自動調整」（差分を指定カテゴリーへ寄せる）、カテゴリー追加、並び替え |
| 保存 | 合計が100%でなければ保存ボタンを無効化。保存成功でS-10へ戻る |

### S-12 結果表示

| 要素 | 内容 |
| --- | --- |
| サマリ | 手取り額、配分合計、差額（0でなければ強調表示） |
| ドーナツグラフ | カテゴリー別構成比。色は`category_color_snapshot` |
| 明細テーブル | カテゴリー名 / 割合(%) / 金額(円) / 自動計算額との差分 / ロック状態 |
| バッジ | 手動調整済みの行に「調整済み」、ロック行に鍵アイコン |
| 主要操作 | 「金額を調整」（→ S-13）、「確定する」、「やり直す」（→ S-10） |

### S-13 金額調整

| 要素 | 内容 |
| --- | --- |
| 調整モード切替 | 残額自動調整 / 差額警告表示。切替は即座に反映される |
| 金額入力 | 各カテゴリーの金額を直接編集。編集した行は自動的にロックされる |
| ロック切替 | 各行の鍵アイコンで再配分対象への出入りを制御 |
| 差額バナー | `difference_amount ≠ 0` のとき、符号付きで「+3,000円 未配分」等を常時表示 |
| 主要操作 | 「保存」、「自動計算値に戻す」、「破棄して戻る」 |
| 保存時の確認 | 差額が残っている場合は確認ダイアログ（F-410） |

---

## 3.4 クライアント / サーバー通信フロー

### 3.4.1 認証つきリクエストの基本形

```mermaid
sequenceDiagram
    autonumber
    participant B as ブラウザ (SPA)
    participant A as APIサーバー (/api/v1)
    participant D as PostgreSQL

    B->>A: GET /api/v1/allocation-rules/default<br/>Authorization: Bearer <access_token>
    A->>A: JWT署名・有効期限・user_idを検証
    alt トークン有効
        A->>D: SELECT ... WHERE user_id = :uid
        D-->>A: 行
        A-->>B: 200 OK + ETag: "3"
    else トークン期限切れ
        A-->>B: 401 (code: token_expired)
        B->>A: POST /api/v1/auth/refresh<br/>Cookie: refresh_token=...
        A->>D: トークンハッシュ照合 → ローテーション
        A-->>B: 200 + 新access_token / Set-Cookie: 新refresh_token
        B->>A: 元のリクエストを1回だけ再試行
    end
```

**ポイント**

- アクセストークンはJavaScriptのメモリ上のみに保持し、`localStorage`には保存しない。
- リフレッシュトークンはHttpOnly Cookieで送受信する。
- 401受信時の自動リフレッシュは**1リクエストにつき1回まで**。
  同時に複数の401が発生した場合はリフレッシュ処理を1本にまとめ（シングルフライト）、
  完了後に待機中のリクエストをまとめて再試行する。

### 3.4.2 給料入力 → 振り分け作成 → 結果表示

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant B as ブラウザ (S-10)
    participant A as APIサーバー
    participant E as 振り分け計算エンジン
    participant D as PostgreSQL

    U->>B: 手取り額 250,000 を入力
    B->>A: POST /api/v1/allocations/preview<br/>{salary_amount, rule_id, adjustment_mode}
    A->>D: ルールと明細を取得
    A->>E: calculate(salary, items, largest_remainder)
    E-->>A: 配分結果（合計 = salary を保証）
    A-->>B: 200 {items:[{category, ratio_bp, amount}], total, difference:0}
    B-->>U: 割合と金額をリアルタイム表示（未保存）

    U->>B: 「振り分ける」を押下
    B->>A: POST /api/v1/allocations<br/>{salary_amount, rule_id, period_year_month, adjustment_mode}
    A->>D: BEGIN
    A->>D: INSERT allocations（rule_snapshotを保存）
    A->>D: INSERT allocation_items（calculated = adjusted）
    A->>D: COMMIT
    A-->>B: 201 Created {id, items, total, difference}
    B->>B: /allocations/{id} へ遷移（S-12）
```

### 3.4.3 手動調整（残額自動調整モード）

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant B as ブラウザ (S-13)
    participant A as APIサーバー
    participant E as 調整エンジン
    participant D as PostgreSQL

    U->>B: 「貯金」を 50,000 → 60,000 に変更
    B->>A: PATCH /api/v1/allocations/{id}/items/{itemId}<br/>If-Match: "3"<br/>{adjusted_amount: 60000}
    A->>D: SELECT ... FOR UPDATE（allocation と items）
    A->>A: version 照合
    alt version 一致
        A->>E: rebalance(items, changedItem, mode=auto_balance)
        Note over E: 差分 +10,000 を<br/>ロックされていない他カテゴリーへ<br/>現在額の比率で按分（最大剰余法）
        E-->>A: 更新後の全明細 + difference
        A->>D: UPDATE allocation_items（一括）
        A->>D: UPDATE allocations（allocated_total, difference, version+1）
        A->>D: INSERT allocation_adjustments（redistribution付き）
        A-->>B: 200 {items（全件）, total, difference, version:4}
        B-->>U: 全カテゴリーの金額とグラフを更新
    else version 不一致（他端末が更新済み）
        A-->>B: 409 Conflict + 現在のリソース
        B-->>U: 「他の端末で更新されました。再読み込みしますか？」
    end
```

**設計上の要点**: 調整APIは変更した1行だけでなく**常に全明細を返す**。
自動再配分では他の行も変わるため、クライアントはレスポンスで状態を丸ごと置き換える。
これによりクライアント側に再配分ロジックを二重実装せずに済む（NFR-M01）。

### 3.4.4 手動調整（差額警告表示モード）

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant B as ブラウザ (S-13)
    participant A as APIサーバー
    participant D as PostgreSQL

    U->>B: 「娯楽費」を 25,000 → 30,000 に変更
    B->>A: PATCH /api/v1/allocations/{id}/items/{itemId}<br/>{adjusted_amount: 30000}
    A->>A: mode = warn_only のため他明細は変更しない
    A->>D: UPDATE 当該明細 / allocations.difference_amount = -5000
    A-->>B: 200 {items, total: 255000, difference: -5000, has_warning: true}
    B-->>U: 「配分が手取りを 5,000円 超過しています」を警告表示
    U->>B: そのまま保存
    B->>A: POST /api/v1/allocations/{id}/confirm {acknowledge_difference: true}
    A-->>B: 200 {status: "confirmed", difference: -5000}
```

`difference ≠ 0` のまま確定する場合、リクエストに `acknowledge_difference: true` を必須とする。
これが無い場合は `422` を返し、クライアントに確認ダイアログの提示を強制する。

### 3.4.5 マルチデバイス同期

```mermaid
sequenceDiagram
    autonumber
    participant P as PCブラウザ
    participant M as スマホブラウザ
    participant A as APIサーバー
    participant D as PostgreSQL

    P->>A: PUT /api/v1/allocation-rules/{id}<br/>If-Match: "5" {items:[...]}
    A->>D: UPDATE ... WHERE id=:id AND version=5
    D-->>A: 1行更新（version → 6）
    A-->>P: 200 + ETag: "6"

    Note over M: スマホは version 5 を保持したまま
    M->>A: GET /api/v1/allocation-rules/{id}<br/>If-None-Match: "5"
    A-->>M: 200 + ETag: "6" + 最新の本文
    M->>M: ローカルキャッシュを置換して再描画

    Note over M: もし version 5 のまま更新を試みると
    M->>A: PUT /api/v1/allocation-rules/{id} If-Match: "5"
    A->>D: UPDATE ... WHERE version=5
    D-->>A: 0行更新
    A-->>M: 409 Conflict + 現在のリソース(version 6)
```

同期のトリガー:

1. 画面マウント時のデータ取得
2. ブラウザタブが再フォーカスされたときの再取得（`refetchOnWindowFocus`）
3. ネットワーク復帰時の再取得
4. 更新系API成功後の関連クエリの無効化

---

## 3.5 外部アプリからの公開API呼び出しフロー

### 3.5.1 APIキーの発行

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant B as ブラウザ (S-22)
    participant A as APIサーバー (/api/v1)
    participant D as PostgreSQL

    U->>B: キー名とスコープを指定して「発行」
    B->>A: POST /api/v1/api-keys<br/>{name, scopes:["allocations:write","categories:read"]}
    A->>A: 32バイトの乱数を生成 → hbk_live_<base62>
    A->>A: SHA-256(平文) を算出
    A->>D: INSERT api_keys（key_hash, key_prefix, key_last4, scopes）
    A->>D: INSERT audit_logs（api_key.created）
    A-->>B: 201 {id, name, key_prefix, scopes, api_key: "hbk_live_..."}
    B-->>U: 平文キーを一度だけ表示（コピー用UI + 再表示不可の注意書き）
```

### 3.5.2 外部アプリによる給料登録

```mermaid
sequenceDiagram
    autonumber
    participant X as 外部アプリ
    participant G as リバースプロキシ (HTTPS/TLS終端)
    participant P as 公開APIサブアプリ (/public/v1)
    participant R as Redis
    participant E as 振り分け計算エンジン
    participant D as PostgreSQL

    X->>G: POST /public/v1/allocations<br/>Authorization: Bearer hbk_live_...<br/>Idempotency-Key: 8f14e...<br/>{salary_amount, period_year_month}
    G->>P: 転送（HTTP以外は301でHTTPSへ）
    P->>P: キー書式を検証 → SHA-256を算出
    P->>R: キャッシュ照合（api_key:<hash>）
    alt キャッシュミス
        P->>D: SELECT api_keys WHERE key_hash = :hash
        D-->>P: キー情報（scopes / 失効・期限 / 上限）
        P->>R: 60秒キャッシュ
    end
    P->>P: 失効・期限・IP許可リストを検証
    P->>P: スコープ検証（allocations:write が必要）
    P->>R: レート制限（トークンバケット: 分/日）
    alt 上限超過
        P-->>X: 429 + Retry-After + RateLimit-* ヘッダ
    else 通過
        P->>D: Idempotency-Key の既存レコードを確認
        alt 既に同一キーで作成済み
            P-->>X: 200 + 既存の振り分け結果（再作成しない）
        else 新規
            P->>D: デフォルトルールを取得
            P->>E: calculate(salary, items)
            E-->>P: 配分結果
            P->>D: BEGIN → INSERT allocations/allocation_items → COMMIT
            P->>D: INSERT api_request_logs
            P-->>X: 201 + {id, items, total, difference} + RateLimit-* ヘッダ
        end
    end
```

### 3.5.3 内部API / 公開API の呼び出し経路の対比

```mermaid
flowchart LR
    subgraph Clients[クライアント]
        FE[自社SPA<br/>PC / スマートフォン]
        EXT[外部アプリ]
    end

    subgraph Edge[エッジ]
        LB[リバースプロキシ<br/>TLS終端 / HSTS / IP単位の基本制限]
    end

    subgraph App[アプリケーション]
        IN["内部APIルータ /api/v1<br/>認証: JWT + Cookie<br/>CSRF対策あり"]
        PUB["公開APIルータ /public/v1<br/>認証: APIキー<br/>スコープ + レート制限"]
        SVC[ドメインサービス層<br/>振り分け計算 / 調整 / カテゴリー管理]
    end

    subgraph Data[データ]
        PG[(PostgreSQL)]
        RD[(Redis)]
    end

    FE --> LB --> IN --> SVC
    EXT --> LB --> PUB --> SVC
    SVC --> PG
    IN --> RD
    PUB --> RD
```

**この構成の要点**

- 認証方式もミドルウェアも異なる2つの入口を持つが、**振り分け計算・調整のロジックは
  ドメインサービス層に1つだけ存在する**。内部APIと公開APIで結果が食い違わないことを構造で保証する（NFR-M01）。
- 公開APIルータにはAPIキー検証・スコープ検証・レート制限・監査ログという
  追加のセキュリティ層が適用される。内部APIにはこれらは適用されず、代わりにCSRF対策が適用される。

---

## 3.6 レスポンシブ設計方針

| ブレークポイント | レイアウト |
| --- | --- |
| < 480px（スマートフォン縦） | 1カラム。明細はテーブルではなくカード形式。グラフは画面幅いっぱい。主要ボタンは画面下部に固定 |
| 480–767px（大きめのスマートフォン） | 1カラム。カード内を2列表示（割合 / 金額） |
| 768–1023px（タブレット） | 2カラム。左にグラフ、右に明細 |
| ≥ 1024px（PC） | 2カラム（最大幅1180px、中央寄せ）。S-13は明細と差額サマリを左右に並べる |

共通の方針:

- モバイルファーストでCSSを記述し、`min-width`のメディアクエリで拡張する。
- 金額入力は`inputmode="numeric"`（NFR-U04）。
- タップターゲットは44×44px以上（NFR-U02）。
- グラフは`ResizeObserver`で親要素幅に追随させる。
- iOSのSafariでの入力ズームを避けるため、フォーム要素のフォントサイズは16px以上とする。

---

## 3.7 クライアント状態管理とエラー表示

| 状態 | 扱い |
| --- | --- |
| サーバー状態 | TanStack Query によるキャッシュ。クエリキーは`['allocations', id]`等でリソース単位に分割 |
| 認証状態 | Reactコンテキストでアクセストークンと最小限のユーザー情報を保持（メモリのみ） |
| フォーム入力 | ローカル状態。金額は文字列で保持し、送信直前に整数へ正規化 |
| 楽観的更新 | 金額調整では行わない（自動再配分の結果はサーバーが正）。並び替えなど副作用のない操作のみ適用 |

| HTTPステータス | クライアントの挙動 |
| --- | --- |
| 400 / 422 | 該当フィールドの直下にエラーメッセージを表示 |
| 401 | リフレッシュを1回試行。失敗時はログイン画面へ遷移し、元のURLを`?next=`で保持 |
| 403 | 「この操作を行う権限がありません」をトースト表示 |
| 404 | 画面全体を「見つかりませんでした」状態に切り替え |
| 409 | 競合ダイアログ（再読み込み / 自分の変更を破棄）を表示 |
| 429 | 「時間をおいて再試行してください」＋`Retry-After`秒数を表示 |
| 5xx | 「一時的なエラーが発生しました」＋再試行ボタン。`X-Request-Id`を控えられるよう表示 |
