# 6. 公開API設計方針

給料自動振り分け家計簿アプリ / フェーズ0成果物

他アプリから本アプリの機能（給料登録・振り分け計算・カテゴリー管理など）を呼び出せるようにするための、
外部公開APIの設計方針。実装はフェーズ5で行う。

---

## 6.1 スコープと想定ユースケース

| ユースケース | 呼び出す機能 |
| --- | --- |
| 自作の家計ダッシュボードに今月の配分を表示する | 振り分け結果の取得、カテゴリー一覧の取得 |
| 給与明細を取り込む別アプリから、給料額を自動登録する | 給料登録（振り分けの作成） |
| 外部ツール上で「もしこの割合なら」を試算する | 振り分け計算（保存なし） |
| 別アプリから配分ルールを一括更新する | ルールの取得・更新 |
| スプレッドシート連携で過去の配分履歴を取り込む | 振り分け一覧の取得 |

**重要な位置づけ**: 公開APIは「**ユーザー本人が、自分のデータを、自分の別ツールから操作する**」ための
インターフェースである。第三者が他ユーザーの代理でアクセスするモデルは初回リリースの対象外とする。
この前提が認証方式の選定を決定づけている（6.3参照）。

---

## 6.2 基本仕様

| 項目 | 決定 |
| --- | --- |
| ベースURL | `https://<アプリのドメイン>/public/v1` |
| プロトコル | HTTPS のみ。HTTPは301でHTTPSへリダイレクト |
| バージョニング | **URLパス方式**（`/public/v1`）。理解しやすく、ブラウザやcurlでの検証が容易 |
| データ形式 | JSON（`application/json; charset=utf-8`） |
| 文字エンコーディング | UTF-8 |
| 日時形式 | RFC 3339（例: `2026-09-04T01:23:45Z`）。常にUTC |
| 金額 | 円単位の整数（JSONの`number`ではなく整数値。小数は返さない） |
| 割合 | `ratio_bp`（整数、bp）を正とし、参考値として`ratio_percent`（小数）も併記する |
| 命名規則 | JSONのキーは`snake_case` |
| エラー形式 | **RFC 9457 Problem Details**（`application/problem+json`） |
| 相関ID | 全レスポンスに`X-Request-Id`を付与 |
| CORS | `Access-Control-Allow-Origin: *`。Cookieを使わないため`credentials`は許可しない |

---

## 6.3 認証方式: APIキー

### 選定の結論と理由

**APIキー方式を採用する。OAuth 2.0 は初回リリースでは採用しない。**

| 観点 | APIキー | OAuth 2.0（Authorization Code + PKCE） |
| --- | --- | --- |
| 想定ユースケースとの適合 | ◎ 本人が自分のツールから自分のデータを操作する形に一致 | △ 「第三者アプリがユーザーの代理でアクセスする」ためのモデル。今回は代理関係が存在しない |
| 利用者の導入コスト | ◎ キーをコピーしてヘッダに付けるだけ | × 認可サーバー・リダイレクトURI登録・トークン交換の実装が必要 |
| 提供側の実装コスト | ◎ 発行・ハッシュ保存・検証・失効で完結 | × クライアント登録、同意画面、認可コード、トークン発行・更新・失効の一式が必要 |
| サーバー間連携（画面なし） | ◎ そのまま使える | △ Client Credentialsが必要になり、結局APIキー相当になる |
| 権限の粒度 | ○ スコープで制御可能 | ◎ 同意画面を伴う細やかな委譲が可能 |
| 漏洩時の影響 | △ キー単体で権限を持つため、失効手段とスコープ制限が重要 | ○ 短命トークンで影響を限定できる |

APIキーの弱点（キー単体で権限を持つ）は、**スコープ制限・有効期限・IP許可リスト・
即時失効・レート制限・監査ログ**の組み合わせで軽減する。

**将来のOAuth 2.0移行**: サードパーティ製アプリが他ユーザーの代理でアクセスする要求が出た時点で、
Authorization Code + PKCE を追加する。そのために、
認証ヘッダは今から `Authorization: Bearer <credential>` 形式に統一しておき、
スコープ名も OAuth のスコープとしてそのまま使える語彙（`resource:action`）で設計する。
これにより移行時にエンドポイント本体を変更せずに済む。

### キーの形式

```
hbk_live_3xK9pQ2mZvR7tY4nB8sL6wA1dF5gH0jC
└┬┘ └─┬┘ └────────────── 32バイトのランダム値（Base62） ──────────────┘
 │    └─ 環境識別子（live / test）
 └────── プロダクト接頭辞（Household Budget Key）
```

| 項目 | 内容 |
| --- | --- |
| 乱数 | `secrets.token_bytes(32)`（256bit）をBase62エンコード |
| 接頭辞 | `hbk_live_` / `hbk_test_`。誤って本番キーを検証環境で使う事故を防ぐ。またソースコード公開時のシークレットスキャンで検出されやすくする |
| 保存 | **SHA-256ハッシュのみ**を`api_keys.key_hash`に保存。平文は保存しない |
| ハッシュにArgon2を使わない理由 | キーは256bitの高エントロピー乱数であり、辞書攻撃・総当たりが成立しない。毎リクエストで低速ハッシュを実行するとレイテンシ要件（NFR-P02）を満たせない。パスワードとは前提が異なる |
| 表示 | 発行時に一度だけ平文を返す。以後の一覧では`key_prefix`（`hbk_live_3xK9`）と末尾4文字のみ表示 |
| 有効期限 | 任意設定（既定は無期限）。90日・180日・365日をUIで選択可能にする |
| 上限 | 1ユーザーあたり有効なキーは最大10件 |

### 認証ヘッダ

```http
Authorization: Bearer hbk_live_3xK9pQ2mZvR7tY4nB8sL6wA1dF5gH0jC
```

- 簡易なクライアント向けに `X-API-Key: hbk_live_...` も受け付ける（同等に扱う）。
- 両方が指定された場合は`Authorization`を優先する。
- キーをクエリパラメータで受け付けることは**しない**（URLがログやReferer経由で漏洩するため）。

### 検証手順（リクエストごと）

```mermaid
flowchart TD
    A[リクエスト受信] --> B{ヘッダにキーあり?}
    B -- なし --> E401[401 unauthorized]
    B -- あり --> C{接頭辞と長さが妥当?}
    C -- 不正 --> E401
    C -- 妥当 --> D[SHA-256を算出]
    D --> F{Redisにキャッシュあり?}
    F -- あり --> H
    F -- なし --> G[DBを key_hash で検索]
    G --> G2{該当あり?}
    G2 -- なし --> E401
    G2 -- あり --> G3[60秒キャッシュ] --> H
    H{revoked / 期限切れ?}
    H -- はい --> E401
    H -- いいえ --> I{IP許可リスト設定あり?}
    I -- あり かつ 不一致 --> E403[403 ip_not_allowed]
    I -- 通過 --> J{必要スコープを保有?}
    J -- なし --> E403S[403 insufficient_scope]
    J -- あり --> K{レート制限内?}
    K -- 超過 --> E429[429 rate_limit_exceeded]
    K -- 通過 --> L{ユーザーが有効?}
    L -- いいえ --> E403U[403 account_inactive]
    L -- はい --> M[ハンドラ実行]
    M --> N[api_request_logs へ記録]
```

- ハッシュ照合はインデックス検索1回で完了する（`UNIQUE (key_hash)`）。
- 失効・期限切れ・IP不一致・スコープ不足は明確に区別してエラーコードを返す
  （これらは利用者側の設定ミスであり、区別しても攻撃者に有用な情報を与えない）。
- キーを失効させた場合、キャッシュTTL（60秒）以内は通ってしまうため、
  失効時にはRedisの該当キャッシュを明示的に削除する。

---

## 6.4 スコープ設計

`resource:action` 形式。将来OAuthのスコープとしてそのまま流用できる語彙とする。

| スコープ | 許可される操作 |
| --- | --- |
| `profile:read` | 自分のプロフィール（表示名・タイムゾーン・通貨）の取得 |
| `categories:read` | カテゴリー一覧・詳細の取得 |
| `categories:write` | カテゴリーの作成・更新・アーカイブ |
| `rules:read` | 振り分けルールの取得 |
| `rules:write` | 振り分けルールの作成・更新・デフォルト設定 |
| `allocations:read` | 振り分け結果の一覧・詳細取得 |
| `allocations:write` | 給料登録（振り分けの作成）、手動調整、確定、削除 |

**設計上の原則**

- 計算のみ（保存なし）の`POST /allocations/calculate`は**書き込みを伴わない**ため`allocations:read`で実行できる。
- `*:write` は対応する `*:read` を**含意しない**。書き込み専用キーを発行できるようにするため、
  必要なら両方を明示的に付与する。
- キー発行UIでは、ユースケース別のプリセット（「閲覧のみ」「給料登録のみ」「フルアクセス」）を提示する。
- スコープ不足時は `403` と `insufficient_scope`、および必要なスコープ名をレスポンスに含める
  （利用者が自力で解決できるようにする）。
- **公開APIからは認証・APIキー管理・退会の操作を一切行えない**。
  これらは内部APIのみで提供する。APIキーによるAPIキーの自己増殖や権限昇格を防ぐため。

---

## 6.5 エンドポイント一覧

| メソッド | パス | 必要スコープ | 概要 |
| --- | --- | --- | --- |
| `GET` | `/public/v1/health` | 不要 | 稼働確認 |
| `GET` | `/public/v1/me` | `profile:read` | キー所有ユーザーの基本情報 |
| `GET` | `/public/v1/categories` | `categories:read` | カテゴリー一覧 |
| `POST` | `/public/v1/categories` | `categories:write` | カテゴリー作成 |
| `GET` | `/public/v1/categories/{category_id}` | `categories:read` | カテゴリー取得 |
| `PATCH` | `/public/v1/categories/{category_id}` | `categories:write` | カテゴリー更新 |
| `DELETE` | `/public/v1/categories/{category_id}` | `categories:write` | カテゴリーのアーカイブ |
| `GET` | `/public/v1/allocation-rules` | `rules:read` | ルール一覧 |
| `GET` | `/public/v1/allocation-rules/default` | `rules:read` | デフォルトルールの取得 |
| `PUT` | `/public/v1/allocation-rules/default` | `rules:write` | デフォルトルールの割合を一括更新 |
| `GET` | `/public/v1/allocation-rules/{rule_id}` | `rules:read` | ルール取得 |
| `PUT` | `/public/v1/allocation-rules/{rule_id}` | `rules:write` | ルール更新 |
| `POST` | `/public/v1/allocations/calculate` | `allocations:read` | **保存せず**振り分けを試算 |
| `POST` | `/public/v1/allocations` | `allocations:write` | **給料登録**（振り分けを作成して保存） |
| `GET` | `/public/v1/allocations` | `allocations:read` | 振り分け一覧（期間・状態で絞り込み） |
| `GET` | `/public/v1/allocations/{allocation_id}` | `allocations:read` | 振り分け結果の取得 |
| `PATCH` | `/public/v1/allocations/{allocation_id}/items/{item_id}` | `allocations:write` | 金額の手動調整 |
| `POST` | `/public/v1/allocations/{allocation_id}/confirm` | `allocations:write` | 確定 |
| `DELETE` | `/public/v1/allocations/{allocation_id}` | `allocations:write` | 削除 |
| `GET` | `/public/v1/openapi.json` | 不要 | OpenAPI 3.1 仕様書 |
| `GET` | `/public/v1/docs` | 不要 | Swagger UI |
| `GET` | `/public/v1/redoc` | 不要 | Redoc |

### 主要エンドポイントの入出力例

#### 給料登録: `POST /public/v1/allocations`

```http
POST /public/v1/allocations HTTP/1.1
Host: example.com
Authorization: Bearer hbk_live_3xK9pQ2mZvR7tY4nB8sL6wA1dF5gH0jC
Content-Type: application/json
Idempotency-Key: 8f14e45fceea167a5a36dedd4bea2543

{
  "salary_amount": 250000,
  "period_year_month": "2026-09",
  "rule_id": null,
  "adjustment_mode": "auto_balance",
  "memo": "9月給与",
  "confirm": false
}
```

`rule_id` を省略（`null`）した場合はデフォルトルールが適用される。

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /public/v1/allocations/0190f3c2-1a2b-7c3d-8e4f-5a6b7c8d9e0f
X-Request-Id: 0190f3c2-aaaa-7c3d-8e4f-5a6b7c8d9e0f
RateLimit-Limit: 60
RateLimit-Remaining: 58
RateLimit-Reset: 42

{
  "id": "0190f3c2-1a2b-7c3d-8e4f-5a6b7c8d9e0f",
  "salary_amount": 250000,
  "allocated_total": 250000,
  "difference_amount": 0,
  "period_year_month": "2026-09",
  "adjustment_mode": "auto_balance",
  "status": "draft",
  "rule": { "id": "0190f3c0-...", "name": "デフォルトルール" },
  "items": [
    { "id": "0190f3c5-...", "category_id": "0190f3c3-...", "category_name": "生活費",
      "ratio_bp": 5000, "ratio_percent": 50.0,
      "calculated_amount": 125000, "adjusted_amount": 125000,
      "is_manually_adjusted": false, "is_locked": false },
    { "id": "0190f3c6-...", "category_id": "0190f3c4-...", "category_name": "貯金",
      "ratio_bp": 2000, "ratio_percent": 20.0,
      "calculated_amount": 50000, "adjusted_amount": 50000,
      "is_manually_adjusted": false, "is_locked": false }
  ],
  "warnings": [],
  "created_at": "2026-09-04T01:23:45Z",
  "updated_at": "2026-09-04T01:23:45Z",
  "version": 1
}
```

#### 試算（保存なし）: `POST /public/v1/allocations/calculate`

```json
{
  "salary_amount": 250000,
  "items": [
    { "category_id": "0190f3c3-...", "ratio_bp": 6000 },
    { "category_id": "0190f3c4-...", "ratio_bp": 4000 }
  ]
}
```

`items` を省略した場合はデフォルトルールで試算する。
`items` を指定した場合は合計が `10000` であることを検証し、
異なれば `422` を返す。このエンドポイントはデータを一切変更しない。

#### 手動調整: `PATCH /public/v1/allocations/{id}/items/{item_id}`

```json
{ "adjusted_amount": 60000, "version": 1 }
```

レスポンスは**全明細**を含む振り分け全体を返す（自動調整モードでは他の明細も変化するため）。
`version` が現在値と異なる場合は `409` を返す。

---

## 6.6 レート制限と不正利用対策

### レート制限

| 対象 | 既定値 | 備考 |
| --- | --- | --- |
| APIキー単位（短期） | **60リクエスト / 分** | トークンバケット。バースト許容量は60 |
| APIキー単位（長期） | **10,000リクエスト / 日** | 固定ウィンドウ（UTC日） |
| 書き込み系（`POST` / `PATCH` / `PUT` / `DELETE`） | **20リクエスト / 分** | 上記に加えて適用される追加の制限 |
| 未認証エンドポイント（IP単位） | 30リクエスト / 分 | `/health`、`/openapi.json` 等 |
| 認証失敗（IP単位） | 20回 / 分 | キーの総当たり探索を抑止 |

- アルゴリズムはトークンバケット。Redis上でLuaスクリプトによる原子的な消費を行う。
- 上限は`api_keys.rate_limit_per_min` / `rate_limit_per_day`でキー単位に変更できる。
- 制限値の最終決定はフェーズ5で実利用状況を見て調整する（初期値は上表）。

**レスポンスヘッダ**（すべてのレスポンスに付与）

| ヘッダ | 内容 |
| --- | --- |
| `RateLimit-Limit` | 現在のウィンドウの上限 |
| `RateLimit-Remaining` | 残り回数 |
| `RateLimit-Reset` | リセットまでの秒数 |
| `Retry-After` | 429時のみ。再試行までの秒数 |

**429のレスポンス例**

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 37
RateLimit-Limit: 60
RateLimit-Remaining: 0
RateLimit-Reset: 37

{
  "type": "https://example.com/problems/rate-limit-exceeded",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "1分あたりのリクエスト上限（60回）を超えました。37秒後に再試行してください。",
  "code": "rate_limit_exceeded",
  "request_id": "0190f3c2-..."
}
```

### その他の不正利用対策

| 対策 | 内容 |
| --- | --- |
| リクエストサイズ上限 | ボディは256KBまで。超過時は`413` |
| ページネーション上限 | `limit`の既定20、最大100。カーソル方式（`cursor`）で安定したページングを提供 |
| 入力値の厳格検証 | 金額・割合・期間はPydanticで範囲検証。範囲外は`422`。想定外のフィールドは拒否（`extra="forbid"`） |
| IP許可リスト | キーごとにCIDRで制限可能（任意設定） |
| 有効期限 | キーごとに設定可能。期限切れは自動的に`401` |
| 異常検知 | 短時間の大量429、深夜帯の異常なアクセス増、通常と異なるIPからの利用を監視し、キー所有者へメール通知する |
| シークレット漏洩対策 | 接頭辞`hbk_live_`により、GitHub等のシークレットスキャンで検出されやすくする |
| 監査 | 全リクエストを`api_request_logs`に記録（90日保持）。ボディは保存しない |
| 段階的な失効 | 不審な利用を検知した場合、まず所有者へ通知し、深刻な場合は自動失効させる |

### 冪等性（`Idempotency-Key`）

- `POST` エンドポイントは `Idempotency-Key` ヘッダ（最大128文字）を受け付ける。
- 同一ユーザー・同一キーで再送された場合、**新規作成せずに最初のレスポンスを返す**。
- 実装は `allocations.idempotency_key` の部分ユニークインデックス
  `UNIQUE (user_id, idempotency_key)` によって担保する。
- 処理中の並行再送に対しては、Redis上の短期ロック（60秒）で二重実行を防ぎ、
  ロック中の再送には`409 request_in_progress`を返す。
- ネットワーク断による二重登録（給料の二重計上）を防ぐため、
  ドキュメントで`Idempotency-Key`の利用を強く推奨する。

---

## 6.7 エラー応答（RFC 9457 Problem Details）

```json
{
  "type": "https://example.com/problems/insufficient-scope",
  "title": "Insufficient scope",
  "status": 403,
  "detail": "この操作には allocations:write スコープが必要です。",
  "instance": "/public/v1/allocations",
  "code": "insufficient_scope",
  "required_scopes": ["allocations:write"],
  "request_id": "0190f3c2-1a2b-7c3d-8e4f-5a6b7c8d9e0f"
}
```

`type` / `title` / `status` / `detail` / `instance` はRFC 9457の標準メンバー。
`code` / `request_id` などは拡張メンバー。

| ステータス | `code` | 発生条件 |
| --- | --- | --- |
| 400 | `invalid_request` | JSONの構文エラー、必須ヘッダの欠落 |
| 401 | `unauthorized` | キーの欠落・不正・失効・期限切れ |
| 403 | `insufficient_scope` | スコープ不足 |
| 403 | `ip_not_allowed` | IP許可リスト外からのアクセス |
| 403 | `account_inactive` | キー所有ユーザーが無効・未確認 |
| 404 | `not_found` | 対象が存在しない、または他ユーザーのリソース（存在を秘匿するため404で統一） |
| 409 | `version_conflict` | 楽観的ロックの競合 |
| 409 | `request_in_progress` | 同一冪等キーの処理が進行中 |
| 413 | `payload_too_large` | ボディサイズ超過 |
| 422 | `validation_error` | 値の検証エラー（割合合計が100%でない等）。`errors[]`に項目別の詳細を含む |
| 429 | `rate_limit_exceeded` | レート制限超過 |
| 500 | `internal_error` | サーバー内部エラー（詳細は返さず`request_id`のみ） |
| 503 | `service_unavailable` | 依存サービスの障害・メンテナンス |

**422のレスポンス例**

```json
{
  "type": "https://example.com/problems/validation-error",
  "title": "Validation error",
  "status": 422,
  "detail": "入力値が不正です。",
  "code": "validation_error",
  "errors": [
    { "field": "salary_amount", "code": "out_of_range",
      "message": "0以上1000000000以下の整数を指定してください。" },
    { "field": "items", "code": "ratio_sum_mismatch",
      "message": "割合の合計は10000bp（100%）である必要があります。現在: 9800bp" }
  ],
  "request_id": "0190f3c2-..."
}
```

**他ユーザーのリソースIDを指定した場合は403ではなく404を返す**。
403を返すと「そのIDのリソースは存在する」という情報が漏れるため。

---

## 6.8 APIドキュメント

| 項目 | 決定 |
| --- | --- |
| 仕様形式 | **OpenAPI 3.1** |
| 生成方法 | FastAPIの実装（Pydanticスキーマ + ルータ定義）から**自動生成**する。手書きの仕様書は保持しない |
| 配布 | `GET /public/v1/openapi.json`。リポジトリにもスナップショットをコミットし、差分をレビュー可能にする |
| 対話的ドキュメント | Swagger UI（`/public/v1/docs`）と Redoc（`/public/v1/redoc`）の両方を提供 |
| 内部APIの扱い | 内部APIのOpenAPIは本番環境で公開しない（`docs_url=None`） |
| 乖離の防止 | CIで「実装から生成した仕様」と「コミットされた仕様」を比較し、差分があれば失敗させる（NFR-M04） |

### ドキュメントに必ず含める内容

1. **クイックスタート** — キーの発行手順、最初のcurlリクエスト、期待されるレスポンス。
2. **認証** — ヘッダ形式、キーの取り扱い上の注意（クライアントサイドに埋め込まない旨の警告）。
3. **スコープ一覧** — 各エンドポイントに必要なスコープの対応表。
4. **レート制限** — 上限値、ヘッダの読み方、429時の推奨リトライ戦略（指数バックオフ）。
5. **エラーコード一覧** — 6.7の表と対処方法。
6. **金額と割合の扱い** — 円単位の整数であること、bp表記、端数処理が最大剰余法であること。
7. **冪等性** — `Idempotency-Key`の使い方と、給料の二重登録を防ぐ重要性。
8. **バージョニングと廃止方針** — 6.9。
9. **サンプルコード** — curl / Python / JavaScript の3種。
10. **変更履歴（CHANGELOG）** — 追加・変更・非推奨を日付付きで記録。

### セキュリティ上の注意書き（ドキュメント冒頭に明記）

- APIキーはサーバーサイドでのみ使用し、ブラウザやモバイルアプリに埋め込まないこと。
- キーはリポジトリにコミットせず、環境変数やシークレット管理で扱うこと。
- 漏洩が疑われる場合は直ちにローテーションすること（手順へのリンク）。

---

## 6.9 バージョニングと互換性ポリシー

| 分類 | 例 | 扱い |
| --- | --- | --- |
| 後方互換の変更 | レスポンスへのフィールド追加、任意パラメータの追加、新規エンドポイント | 予告なく実施可。クライアントは**未知のフィールドを無視する**実装にすべき旨をドキュメントに明記 |
| 破壊的変更 | フィールドの削除・改名、型変更、必須パラメータの追加、エラーコードの意味変更 | 新バージョン（`/public/v1` → `/public/v2`）を発行 |
| 非推奨化 | 旧バージョンの廃止 | 廃止予定日を告知し、最低**6か月**の移行期間を設ける |

- 非推奨のエンドポイントには `Deprecation` ヘッダと `Sunset` ヘッダ（RFC 8594）を付与する。
- 廃止予定は、対象APIを利用しているキーの所有者へメールで個別通知する。
- 新旧2バージョンまでを同時にサポートする。

---

## 6.10 公開API固有の非機能要件

| ID | 要件 |
| --- | --- |
| PA-01 | 認証・スコープ検証・レート制限のオーバーヘッドは合計10ms以内（Redisキャッシュヒット時） |
| PA-02 | 参照系は p95 で300ms以内、`calculate` は p95 で200ms以内 |
| PA-03 | 公開APIの障害が内部API（Web画面）へ波及しないこと。DB接続プールを分離し、公開API側の同時実行数に上限を設ける |
| PA-04 | 全リクエストが`api_request_logs`に記録されること（記録失敗はリクエスト自体を失敗させない） |
| PA-05 | OpenAPI仕様と実装の乖離をCIで検出できること |
| PA-06 | 公開APIのエンドポイント追加時に、必要スコープの宣言を強制する（未宣言のエンドポイントはテストで検出して失敗させる） |

PA-06の実装方針: 公開APIルータに登録された全ルートを走査し、
スコープ宣言のない（かつ明示的に「不要」とマークされていない）ルートが存在したら
テストを失敗させる。認可の付け忘れという最も危険なミスを構造的に防ぐ。

---

## 6.11 フェーズ5での確定事項

1. レート制限の最終的な閾値（初期値は6.6の表）。
2. APIキーの有効期限の既定値（無期限を既定とするか、365日を既定とするか）。
3. 異常検知の通知条件としきい値。
4. サンドボックス環境（`hbk_test_`キー）を提供するかどうか。
5. Webhook（振り分け確定時に外部へ通知）の要否 — 現時点ではスコープ外。
