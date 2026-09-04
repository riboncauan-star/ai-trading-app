# Phase 0: 家計簿アプリ要件定義・データモデル・アーキテクチャ設計

対象: 給料を入力すると、設定済みカテゴリーへ自動的に%配分するWeb家計簿アプリ。

前提:

- WebアプリとしてPC/スマートフォン双方のブラウザから利用する。
- メールアドレス/パスワードによる個人アカウント認証を必須とする。
- ユーザーIDに紐づくクラウドDB保存によりマルチデバイス同期を実現する。
- 他アプリから給料登録・振り分け計算・カテゴリー管理を呼び出せる公開APIを提供する。
- 金額は原則JPY整数、割合はbasis point(`ratio_bp`, 1bp=0.01%, 100%=10000bp)で保存する。
- ハッシュアルゴリズムの具体パラメータ値、レート制限値など運用依存の数値は次フェーズで検証して決定する。

---

## 1. 要件定義書

### 1.1 必須機能(P0)

1. **ユーザーアカウント登録**
   - メールアドレスとパスワードでユーザー登録できる。
   - メールアドレスは一意、大小文字差分を吸収した正規化値で保存する。
   - 登録直後にデフォルトカテゴリーとデフォルト振り分けルールを作成する。

2. **ログイン/ログアウト/セッション管理**
   - 登録済みユーザーが複数端末からログインできる。
   - ログアウト時は当該端末のリフレッシュトークンを失効する。
   - パスワードは平文保存せず、安全なハッシュのみ保存する。

3. **手取り給料の入力**
   - ユーザーが手取り給料額、対象年月、メモを入力できる。
   - 金額は0より大きいJPY整数として検証する。
   - 入力後、既定の振り分けルールを使って配分結果を生成する。

4. **カテゴリーへの%自動振り分け**
   - 生活費・貯金・投資・娯楽費・予備費などのカテゴリーに、設定済み割合で自動配分する。
   - 割合は`ratio_bp`で保存し、画面では%表示する。
   - 計算結果は金額(円)と割合(%)を同時に表示する。

5. **カテゴリーと割合の編集/追加/削除**
   - ユーザーごとにカテゴリー名、表示順、色、アーカイブ状態を管理できる。
   - ルール上の割合を編集できる。
   - 削除済みカテゴリーを過去履歴から参照できるよう、物理削除ではなくアーカイブを基本とする。

6. **振り分けルールのデフォルト保持**
   - ユーザーごとに1つの既定ルールを保持する。
   - 新しい給料入力時は既定ルールを初期値として使う。
   - ルール変更後も過去の配分結果は当時のスナップショットを保持する。

7. **手動調整**
   - 配分後の各カテゴリー金額を手動で調整できる。
   - 調整モードは以下を選べる。
     - `auto_adjust_remaining`: 残額を指定カテゴリーへ自動調整する。
     - `warn_difference`: 合計差額を警告表示し、ユーザーが修正するまで確定を止める。
   - 調整履歴を保存し、いつ・どのカテゴリーを・どの金額に変更したか追跡できる。

8. **4画面のレスポンシブWeb UI**
   - 画面1: 給料入力
   - 画面2: 振り分け設定
   - 画面3: 結果表示
   - 画面4: 金額調整
   - PCでは複数カラム、スマートフォンでは単一カラムを基本とする。

9. **マルチデバイス同期**
   - すべての主要データはクラウドDBに保存し、ユーザーIDでアクセス制御する。
   - 同一アカウントでログインした複数端末から同一カテゴリー、ルール、履歴にアクセスできる。
   - 更新時は`updated_at`と楽観ロック用`version`を使い、競合を検出する。

10. **公開API提供**
    - 外部アプリがAPIキーで認証し、給料登録・振り分け結果取得・カテゴリー設定取得/更新を呼び出せる。
    - 公開APIは内部Web APIとパス、認証、レート制限、レスポンス形式を分離する。
    - 公開APIはOpenAPIで仕様化し、Swagger UIまたは同等の閲覧手段を提供する。

11. **通信とアクセス制御**
    - 本番環境ではHTTPS必須。
    - すべての内部APIは認証済みユーザーの`user_id`でデータスコープを制限する。
    - 公開APIはAPIキーの所有ユーザー、スコープ、失効状態、レート制限を検証する。

### 1.2 必須に近い機能(P1)

1. **パスワードリセット**
   - メール/パスワード方式ではアカウント復旧手段として必要。
   - MVP初期公開前までに実装する。
   - リセットトークンはDBにハッシュ化して保存し、短時間で期限切れにする。

2. **メール確認**
   - 不正登録やAPIキー悪用を抑制するため推奨。
   - フェーズ1では設計・DBカラムを用意し、MVP公開前までに有効化する。

3. **APIキー管理画面**
   - ユーザーがAPIキーを発行、名称変更、スコープ変更、失効できる。
   - APIキーの秘密値は発行時のみ表示する。

4. **監査ログ**
   - ログイン、APIキー発行/失効、公開API経由の書き込み、カテゴリー/ルール変更を記録する。

### 1.3 任意機能(P2)

1. **月次履歴保存**
   - 対象年月ごとの給料入力と配分結果を一覧化する。

2. **前月比較**
   - カテゴリーごとの前月差額、割合差分を表示する。

3. **予算対比**
   - カテゴリー別予算を設定し、配分額との乖離を表示する。

4. **CSVエクスポート**
   - 入力履歴と配分結果をCSVとして出力する。

5. **通知**
   - 給料入力日、配分未確定、差額警告のリマインドをメール等で通知する。

### 1.4 エッジケースと方針

| ケース | 方針 |
| --- | --- |
| 割合合計が100%未満 | 設定画面で不足分を表示する。給料入力時は不足分を`unallocated_amount_jpy`として結果に保持し、確定前に警告する。 |
| 割合合計が100%超過 | 設定保存時に原則エラー。下書き保存は許可しても、既定ルール化と計算実行は不可。 |
| カテゴリー割合が0% | 許可する。金額は0円、表示対象には残す。 |
| 給料額が0円以下 | 入力エラー。 |
| 小数円が発生する配分 | 各項目の理論値を計算後、円未満を切り捨て、残りの端数円を表示順または最大小数余り順に配布する。最終的に合計が給料額と一致するよう補正する。 |
| `ratio_bp`で表せない小数% | 入力UIは0.01%刻みを基本とし、それ以下の精度は受け付けない。 |
| 手動調整合計が給料額未満 | `auto_adjust_remaining`では調整対象カテゴリーに不足分を加算。`warn_difference`では差額警告を表示し確定不可。 |
| 手動調整合計が給料額超過 | `auto_adjust_remaining`では調整対象カテゴリーから超過分を減算。ただし負数になる場合はエラー。`warn_difference`では確定不可。 |
| カテゴリー削除後の履歴参照 | 過去結果にはカテゴリー名・色・割合のスナップショットを保持する。 |
| 複数端末で同時編集 | `version`による楽観ロック。古い`version`での更新は409 Conflictとし、最新データ再取得を促す。 |
| APIキー漏洩 | キー失効、キーprefixで検索、監査ログ確認、公開APIのみ即時遮断できる設計にする。 |

---

## 2. データモデル定義

### 2.1 共通方針

- DBはPostgreSQLを想定する。
- IDはUUIDを基本とする。
- 時刻は`TIMESTAMPTZ`でUTC保存する。
- ユーザーデータは必ず`user_id`を持ち、アプリケーション層とDBインデックスでスコープを分離する。
- 金額は`INTEGER`または`BIGINT`のJPY整数で保存する。
- 割合は`INTEGER ratio_bp`で保存し、`0 <= ratio_bp <= 10000`を制約とする。
- 論理削除が必要な主要テーブルは`archived_at`または`revoked_at`を持つ。

### 2.2 `users`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `email` | VARCHAR(254) | 表示用メールアドレス |
| `email_normalized` | VARCHAR(254) | UNIQUE, lower/trim正規化 |
| `password_hash` | TEXT | Argon2idまたはbcryptのハッシュ。平文保存禁止 |
| `password_hash_algorithm` | VARCHAR(32) | 例: `argon2id`, `bcrypt` |
| `email_verified_at` | TIMESTAMPTZ NULL | メール確認完了時刻 |
| `last_login_at` | TIMESTAMPTZ NULL | 最終ログイン |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |
| `disabled_at` | TIMESTAMPTZ NULL | アカウント停止 |
| `version` | INTEGER | 楽観ロック用 |

### 2.3 `refresh_tokens`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `token_hash` | TEXT | リフレッシュトークンのハッシュ |
| `device_label` | VARCHAR(120) NULL | ユーザーエージェント等から生成する端末名 |
| `user_agent` | TEXT NULL | ログイン時UA |
| `ip_address_hash` | TEXT NULL | IPを直接保存しない場合のハッシュ |
| `expires_at` | TIMESTAMPTZ | 期限 |
| `rotated_at` | TIMESTAMPTZ NULL | ローテーション済み時刻 |
| `revoked_at` | TIMESTAMPTZ NULL | 失効時刻 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |

### 2.4 `password_reset_tokens`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `token_hash` | TEXT | リセットトークンのハッシュ |
| `expires_at` | TIMESTAMPTZ | 短時間の期限 |
| `used_at` | TIMESTAMPTZ NULL | 使用済み時刻 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |

### 2.5 `categories`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `name` | VARCHAR(80) | ユーザー内でアーカイブ前カテゴリは重複不可 |
| `description` | TEXT NULL | 任意説明 |
| `color` | VARCHAR(16) | UI表示色。例: `#2f80ed` |
| `display_order` | INTEGER | 表示順 |
| `is_default` | BOOLEAN | 初期生成カテゴリか |
| `archived_at` | TIMESTAMPTZ NULL | 論理削除 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |
| `version` | INTEGER | 楽観ロック用 |

### 2.6 `allocation_rules`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `name` | VARCHAR(100) | 例: `標準ルール` |
| `is_default` | BOOLEAN | ユーザーごとにTRUEは1件まで |
| `total_ratio_bp` | INTEGER | 明細合計。通常10000 |
| `status` | VARCHAR(20) | `draft`, `active`, `archived` |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |
| `version` | INTEGER | 楽観ロック用 |

制約:

- `active`かつ`is_default=true`のルールはユーザーごとに1件。
- `active`ルールは`total_ratio_bp = 10000`を満たすこと。

### 2.7 `allocation_rule_items`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `rule_id` | UUID | FK `allocation_rules.id`, INDEX |
| `category_id` | UUID | FK `categories.id` |
| `ratio_bp` | INTEGER | 0から10000 |
| `display_order` | INTEGER | ルール内表示順 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |

制約:

- `(rule_id, category_id)`はUNIQUE。
- 同一ルール内の`ratio_bp`合計はアプリケーション層で検証し、DBトリガーまたは保存処理で`allocation_rules.total_ratio_bp`へ反映する。

### 2.8 `salary_entries`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `target_month` | DATE | 対象年月。月初日で保存 |
| `net_salary_jpy` | INTEGER | 1以上 |
| `memo` | TEXT NULL | 任意メモ |
| `source` | VARCHAR(20) | `web`, `public_api` |
| `created_by_api_key_id` | UUID NULL | FK `api_keys.id` |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |
| `version` | INTEGER | 楽観ロック用 |

### 2.9 `allocation_results`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `salary_entry_id` | UUID | FK `salary_entries.id`, UNIQUE |
| `rule_id` | UUID | FK `allocation_rules.id` |
| `rule_snapshot` | JSONB | 計算時のルール名・カテゴリ・割合 |
| `total_amount_jpy` | INTEGER | 給料額 |
| `allocated_amount_jpy` | INTEGER | 配分済み合計 |
| `unallocated_amount_jpy` | INTEGER | 未配分額 |
| `rounding_remainder_jpy` | INTEGER | 端数補正額 |
| `status` | VARCHAR(20) | `calculated`, `adjusting`, `confirmed` |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |
| `version` | INTEGER | 楽観ロック用 |

### 2.10 `allocation_result_items`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `allocation_result_id` | UUID | FK `allocation_results.id`, INDEX |
| `category_id` | UUID NULL | 現在のカテゴリ参照。削除済みでもNULL許容 |
| `category_snapshot` | JSONB | 名前・色・表示順のスナップショット |
| `ratio_bp` | INTEGER | 計算時割合 |
| `calculated_amount_jpy` | INTEGER | 自動計算額 |
| `adjusted_amount_jpy` | INTEGER NULL | 手動調整後金額 |
| `final_amount_jpy` | INTEGER | 表示/確定に使う金額 |
| `rounding_delta_jpy` | INTEGER | 端数配布による差分 |
| `display_order` | INTEGER | 表示順 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |

### 2.11 `adjustment_histories`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `allocation_result_id` | UUID | FK `allocation_results.id`, INDEX |
| `mode` | VARCHAR(32) | `auto_adjust_remaining`, `warn_difference` |
| `target_category_id` | UUID NULL | 自動調整先カテゴリ |
| `before_total_jpy` | INTEGER | 調整前合計 |
| `after_total_jpy` | INTEGER | 調整後合計 |
| `difference_jpy` | INTEGER | 給料額との差額 |
| `changes` | JSONB | カテゴリ別変更内容 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |

### 2.12 `api_clients`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `name` | VARCHAR(100) | 外部アプリ名 |
| `description` | TEXT NULL | 任意説明 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |
| `updated_at` | TIMESTAMPTZ | 更新時刻 |
| `archived_at` | TIMESTAMPTZ NULL | 論理削除 |

### 2.13 `api_keys`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `api_client_id` | UUID | FK `api_clients.id`, INDEX |
| `name` | VARCHAR(100) | キー名 |
| `key_prefix` | VARCHAR(16) | 画面表示・検索用。秘密値全体は保存しない |
| `key_hash` | TEXT | APIキー秘密値のハッシュ |
| `scopes` | TEXT[] | 例: `salary:write`, `allocations:read`, `categories:write` |
| `last_used_at` | TIMESTAMPTZ NULL | 最終利用 |
| `expires_at` | TIMESTAMPTZ NULL | 任意期限 |
| `revoked_at` | TIMESTAMPTZ NULL | 失効 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |

### 2.14 `api_key_usage_logs`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `api_key_id` | UUID | FK `api_keys.id`, INDEX |
| `user_id` | UUID | FK `users.id`, INDEX |
| `request_id` | UUID | 追跡ID |
| `method` | VARCHAR(8) | HTTPメソッド |
| `path` | TEXT | 呼び出しパス |
| `status_code` | INTEGER | レスポンスステータス |
| `ip_address_hash` | TEXT NULL | IPハッシュ |
| `user_agent` | TEXT NULL | 呼び出し元UA |
| `created_at` | TIMESTAMPTZ | 作成時刻 |

### 2.15 `audit_logs`

| フィールド | 型 | 制約/説明 |
| --- | --- | --- |
| `id` | UUID | PK |
| `user_id` | UUID | FK `users.id`, INDEX |
| `actor_type` | VARCHAR(20) | `user`, `api_key`, `system` |
| `actor_id` | UUID NULL | ユーザーIDまたはAPIキーID |
| `action` | VARCHAR(80) | 例: `category.updated`, `api_key.revoked` |
| `resource_type` | VARCHAR(80) | 対象種別 |
| `resource_id` | UUID NULL | 対象ID |
| `metadata` | JSONB | 差分や補足 |
| `created_at` | TIMESTAMPTZ | 作成時刻 |

---

## 3. 画面遷移図とクライアント-サーバー通信フロー・外部API呼び出しフロー

### 3.1 画面遷移図

```mermaid
flowchart TD
  Start[未ログイン] --> Login[ログイン]
  Start --> Signup[ユーザー登録]
  Signup --> SalaryInput[画面1: 給料入力]
  Login --> SalaryInput
  SalaryInput --> RuleSettings[画面2: 振り分け設定]
  RuleSettings --> SalaryInput
  SalaryInput --> Result[画面3: 結果表示]
  Result --> Adjustment[画面4: 金額調整]
  Adjustment --> Result
  Result --> SalaryInput
  RuleSettings --> ApiKeySettings[APIキー管理]
  ApiKeySettings --> RuleSettings
```

### 3.2 4画面の責務

| 画面 | 主な操作 | 主なAPI |
| --- | --- | --- |
| 給料入力 | 対象年月、手取り給料、メモ入力。既定ルールで計算実行 | `GET /api/internal/me/default-rule`, `POST /api/internal/salary-entries` |
| 振り分け設定 | カテゴリーCRUD、割合編集、既定ルール保存 | `GET/POST/PATCH /api/internal/categories`, `GET/PATCH /api/internal/allocation-rules/{id}` |
| 結果表示 | 自動配分結果、割合/金額、未配分/端数情報確認 | `GET /api/internal/allocation-results/{id}` |
| 金額調整 | 金額編集、調整モード選択、確定 | `POST /api/internal/allocation-results/{id}/adjustments`, `POST /api/internal/allocation-results/{id}/confirm` |

### 3.3 クライアント-サーバー通信フロー

```mermaid
sequenceDiagram
  participant Browser as Webブラウザ
  participant InternalAPI as 内部API(/api/internal)
  participant DB as PostgreSQL

  Browser->>InternalAPI: POST /api/internal/auth/login
  InternalAPI->>DB: email_normalizedでユーザー取得
  InternalAPI->>InternalAPI: パスワードハッシュ検証
  InternalAPI->>DB: refresh_tokens作成
  InternalAPI-->>Browser: Access Token + HttpOnly Refresh Cookie

  Browser->>InternalAPI: GET /api/internal/me/default-rule
  InternalAPI->>DB: user_idで既定ルール/カテゴリ取得
  InternalAPI-->>Browser: 既定ルール

  Browser->>InternalAPI: POST /api/internal/salary-entries
  InternalAPI->>DB: salary_entries作成
  InternalAPI->>InternalAPI: ratio_bpから配分計算・端数補正
  InternalAPI->>DB: allocation_results/items保存
  InternalAPI-->>Browser: allocation_result_id

  Browser->>InternalAPI: POST /api/internal/allocation-results/{id}/adjustments
  InternalAPI->>DB: version確認
  InternalAPI->>InternalAPI: 調整モードに応じて差額処理
  InternalAPI->>DB: items更新 + adjustment_histories作成
  InternalAPI-->>Browser: 更新済み配分結果
```

### 3.4 外部API呼び出しフロー

```mermaid
sequenceDiagram
  participant ExternalApp as 外部アプリ
  participant PublicAPI as 公開API(/api/public/v1)
  participant RateLimiter as レート制限
  participant DB as PostgreSQL

  ExternalApp->>PublicAPI: Authorization: Bearer bga_live_xxx
  PublicAPI->>DB: key_prefixでAPIキー候補取得
  PublicAPI->>PublicAPI: key_hash検証・revoked/expires/scopes確認
  PublicAPI->>RateLimiter: APIキー単位/IP単位の制限確認
  RateLimiter-->>PublicAPI: 許可
  PublicAPI->>DB: user_idスコープでデータ操作
  PublicAPI->>DB: api_key_usage_logs/audit_logs保存
  PublicAPI-->>ExternalApp: JSONレスポンス + X-Request-Id
```

---

## 4. 認証設計

### 4.1 メール/パスワード登録

- 入力:
  - `email`: RFC準拠のメール形式、正規化後ユニーク。
  - `password`: 長さ・推測困難性を検証。具体的な最小長と複雑性ルールはフェーズ1でUXと安全性を見て決定する。
- 保存:
  - `password_hash`にArgon2idを第一候補として保存する。
  - 実行環境やライブラリ制約でArgon2idが難しい場合はbcryptを採用する。
  - Argon2idのメモリ/反復/並列度、bcrypt costはフェーズ1でベンチマークして決定する。
- 初期データ:
  - 登録完了時に標準カテゴリーと標準振り分けルールを同一トランザクションで作成する。

### 4.2 ログインセッション/トークン管理

- Webブラウザ向け:
  - 短命のAccess Tokenで内部APIを認可する。
  - Refresh TokenはHttpOnly, Secure, SameSite=LaxまたはStrictのCookieで保持する。
  - Access Tokenの有効期限、Refresh Tokenの有効期限はフェーズ1で決定する。方針としてAccess Tokenは短時間、Refresh Tokenは端末継続利用に耐える期間とする。
  - Refresh TokenはDBにハッシュ保存し、再発行時にローテーションする。
  - トークン盗難疑いがある場合はユーザー単位または端末単位で失効できるようにする。
- CSRF:
  - CookieベースのRefresh Tokenを使うため、リフレッシュ/ログアウト等の状態変更エンドポイントにはCSRF対策を入れる。
  - Access TokenをAuthorizationヘッダーで送る場合も、Cookieを伴うエンドポイントはCSRF対象として扱う。
- ログアウト:
  - 現端末ログアウトは該当`refresh_tokens.revoked_at`を設定する。
  - 全端末ログアウトはユーザーの未失効Refresh Tokenを一括失効する。

### 4.3 パスワードリセット

- 要否: 必須に近いP1。メール/パスワード方式であるため、MVP公開前までに実装する。
- フロー:
  1. ユーザーがメールアドレスを入力する。
  2. 存在有無を画面上で明かさず、常に同じ成功メッセージを返す。
  3. 該当ユーザーがいればランダムなリセットトークンを生成し、DBにはハッシュのみ保存する。
  4. メール内リンクから新パスワードを設定する。
  5. 使用済みトークンを`used_at`で無効化し、既存Refresh Tokenを全失効する。
- リセットトークンの期限値はフェーズ1で決定する。

### 4.4 公開API認証

- 外部アプリ向け公開APIはAPIキー方式を採用する。
- 理由:
  - 本アプリの公開APIはまずユーザー自身または信頼済み外部アプリが個人データへアクセスする用途が中心。
  - OAuth2は第三者アプリの認可同意・リダイレクト・スコープ管理が必要で、初期MVPには実装負荷が高い。
  - APIキーでもスコープ、期限、失効、利用ログ、レート制限を組み合わせれば初期要件を満たせる。
- 将来、第三者マーケットプレイス型の連携やユーザー同意画面が必要になった場合はOAuth2 Authorization Code + PKCEへ拡張する。
- APIキーは発行時のみ平文表示し、DBにはハッシュとprefixのみ保存する。

### 4.5 アクセス制御

- 内部API:
  - Access Tokenの`sub`を`user_id`として扱う。
  - すべてのクエリに`user_id`条件を含める。
- 公開API:
  - APIキーから`user_id`と`scopes`を解決する。
  - エンドポイントごとに必要スコープを検証する。
  - 書き込み系は監査ログに記録する。
- 通信:
  - 本番HTTPS必須。
  - HSTS、Secure Cookie、CORSの明示許可を本番設定に含める。

---

## 5. バックエンドアーキテクチャ設計

### 5.1 推奨構成

```mermaid
flowchart LR
  Web[Responsive Web UI] --> Internal[Internal API]
  External[External Apps] --> Public[Public API v1]
  Internal --> Domain[Domain Services]
  Public --> Domain
  Domain --> DB[(PostgreSQL)]
  Domain --> Mail[Email Provider]
  Public --> Limit[Rate Limiter]
  Internal --> Audit[Audit Logger]
  Public --> Audit
```

### 5.2 技術選定方針

| 項目 | 推奨 | 理由 |
| --- | --- | --- |
| フロントエンド | レスポンシブWeb UI | PC/スマホの同一コードで4画面を実装できる |
| バックエンド | REST APIサーバー | 内部Web APIと公開APIを明確に分離しやすい |
| DB | PostgreSQL | ユーザー別データ、履歴、JSONBスナップショット、トランザクションに適する |
| 認証 | メール/パスワード + Access/Refresh Token | マルチデバイス利用とセッション失効管理に適する |
| 公開API | APIキー + OpenAPI | 初期MVPで外部アプリ連携を実現しやすい |
| レート制限 | Redis等の外部ストア、またはDB/インメモリから開始 | 本番では複数インスタンス共有が必要 |

具体フレームワークはフェーズ1で既存リポジトリの実装方針に合わせて決める。現リポジトリがStreamlit単体構成の場合、認証・公開API・DBを本格実装する段階ではAPIサーバーを追加するか、アプリ基盤をWebフレームワークへ移行する判断が必要になる。

### 5.3 レイヤー分離

- Presentation/API層
  - リクエスト検証、認証、認可、レスポンス整形。
  - `/api/internal/*`と`/api/public/v1/*`を別ルーターとして分ける。
- Domain Service層
  - 給料登録、配分計算、端数補正、手動調整、ルール検証。
  - 内部APIと公開APIの両方から再利用する。
- Repository層
  - PostgreSQLアクセス。
  - 必ず`user_id`スコープを含むメソッドにする。
- Security層
  - パスワードハッシュ、トークン発行/検証、APIキー検証、レート制限。
- Audit層
  - 監査ログ、API利用ログ、セキュリティイベント記録。

### 5.4 内部API/公開API分離方針

| 観点 | 内部API | 公開API |
| --- | --- | --- |
| パス | `/api/internal/*` | `/api/public/v1/*` |
| 認証 | WebログインのAccess Token | APIキー |
| レスポンス | UI都合の集約レスポンス可 | OpenAPIで安定化したレスポンス |
| 互換性 | フロントと同時変更可 | バージョン互換を維持 |
| レート制限 | ユーザー単位の緩い制御 | APIキー/IP単位の厳格制御 |
| CORS | 自社Web originのみ | 原則サーバー間利用。必要originのみ許可 |
| 監査 | 重要操作中心 | すべての書き込みと認証失敗を記録 |

### 5.5 配分計算サービス

入力:

- `net_salary_jpy`
- `allocation_rule_items[]`
- `rounding_strategy`

処理:

1. `total_ratio_bp`を検証する。
2. 各カテゴリの理論値を`net_salary_jpy * ratio_bp / 10000`で計算する。
3. 円未満を切り捨てた値を一旦`calculated_amount_jpy`にする。
4. 切り捨て合計と給料額との差分を端数として扱う。
5. 端数を最大小数余り順、同点時`display_order`順で1円ずつ配布する。
6. `allocation_results`と`allocation_result_items`へスナップショット保存する。

`total_ratio_bp != 10000`の場合:

- `total_ratio_bp < 10000`: 未配分額を許容するか、確定前警告にする。MVPでは警告し、ユーザーが予備費等に配分する動線を出す。
- `total_ratio_bp > 10000`: 計算実行を拒否する。

---

## 6. 公開API設計方針

### 6.1 バージョニング

- 初期公開パスは`/api/public/v1`。
- 後方互換のない変更は`/api/public/v2`を追加し、v1を一定期間維持する。
- レスポンスには`X-Request-Id`を含める。

### 6.2 認証方式

- `Authorization: Bearer <api_key>`を基本とする。
- APIキー形式例: `bga_live_<random>`。
  - `bga`: budget allocationの識別prefix。
  - `live`: 本番キー。将来`test`キーを追加可能。
  - ランダム部の長さと生成方式はフェーズ1で決定するが、暗号論的乱数を使う。
- DBには`key_prefix`と`key_hash`のみ保存する。
- 失効済み、期限切れ、スコープ不足は401/403で返す。

### 6.3 スコープ

| スコープ | 権限 |
| --- | --- |
| `salary:read` | 給料入力の参照 |
| `salary:write` | 給料入力の作成/更新 |
| `allocations:read` | 配分結果の参照 |
| `allocations:write` | 調整/確定 |
| `categories:read` | カテゴリーとルール参照 |
| `categories:write` | カテゴリーとルール更新 |
| `api_keys:manage` | APIキー管理。外部公開APIには原則付与しない |

### 6.4 エンドポイント一覧案

#### 認証確認

| Method | Path | Scope | 説明 |
| --- | --- | --- | --- |
| GET | `/api/public/v1/me` | なし | APIキーの所有ユーザー、許可スコープ、制限状態を返す |

#### カテゴリー

| Method | Path | Scope | 説明 |
| --- | --- | --- | --- |
| GET | `/api/public/v1/categories` | `categories:read` | カテゴリー一覧 |
| POST | `/api/public/v1/categories` | `categories:write` | カテゴリー作成 |
| PATCH | `/api/public/v1/categories/{category_id}` | `categories:write` | カテゴリー更新 |
| DELETE | `/api/public/v1/categories/{category_id}` | `categories:write` | カテゴリーをアーカイブ |

#### 振り分けルール

| Method | Path | Scope | 説明 |
| --- | --- | --- | --- |
| GET | `/api/public/v1/allocation-rules` | `categories:read` | ルール一覧 |
| GET | `/api/public/v1/allocation-rules/default` | `categories:read` | 既定ルール取得 |
| POST | `/api/public/v1/allocation-rules` | `categories:write` | ルール作成 |
| PATCH | `/api/public/v1/allocation-rules/{rule_id}` | `categories:write` | ルール更新 |
| POST | `/api/public/v1/allocation-rules/{rule_id}/set-default` | `categories:write` | 既定ルール化 |

#### 給料入力・配分結果

| Method | Path | Scope | 説明 |
| --- | --- | --- | --- |
| POST | `/api/public/v1/salary-entries` | `salary:write` | 給料入力を作成し、指定または既定ルールで配分結果を作成 |
| GET | `/api/public/v1/salary-entries` | `salary:read` | 給料入力一覧 |
| GET | `/api/public/v1/salary-entries/{salary_entry_id}` | `salary:read` | 給料入力詳細 |
| GET | `/api/public/v1/allocation-results/{allocation_result_id}` | `allocations:read` | 配分結果詳細 |
| POST | `/api/public/v1/allocation-results/{allocation_result_id}/adjustments` | `allocations:write` | 手動調整 |
| POST | `/api/public/v1/allocation-results/{allocation_result_id}/confirm` | `allocations:write` | 配分結果確定 |

### 6.5 主要リクエスト/レスポンス例

#### `POST /api/public/v1/salary-entries`

Request:

```json
{
  "target_month": "2026-09",
  "net_salary_jpy": 320000,
  "memo": "9月給与",
  "allocation_rule_id": null
}
```

Response:

```json
{
  "salary_entry": {
    "id": "uuid",
    "target_month": "2026-09",
    "net_salary_jpy": 320000
  },
  "allocation_result": {
    "id": "uuid",
    "status": "calculated",
    "total_amount_jpy": 320000,
    "allocated_amount_jpy": 320000,
    "unallocated_amount_jpy": 0,
    "items": [
      {
        "category_id": "uuid",
        "category_name": "生活費",
        "ratio_percent": 50.0,
        "ratio_bp": 5000,
        "final_amount_jpy": 160000
      }
    ]
  }
}
```

#### `POST /api/public/v1/allocation-results/{id}/adjustments`

Request:

```json
{
  "mode": "auto_adjust_remaining",
  "target_category_id": "uuid",
  "items": [
    {
      "category_id": "uuid",
      "adjusted_amount_jpy": 155000
    }
  ]
}
```

Response:

```json
{
  "allocation_result_id": "uuid",
  "status": "adjusting",
  "difference_jpy": 0,
  "items": [
    {
      "category_id": "uuid",
      "final_amount_jpy": 155000
    }
  ]
}
```

### 6.6 エラー形式

```json
{
  "error": {
    "code": "allocation_ratio_exceeds_100_percent",
    "message": "Allocation ratio total must not exceed 100%.",
    "request_id": "uuid",
    "details": {
      "total_ratio_bp": 10500
    }
  }
}
```

代表コード:

- `invalid_request`
- `unauthorized`
- `forbidden`
- `rate_limited`
- `not_found`
- `version_conflict`
- `allocation_ratio_exceeds_100_percent`
- `adjustment_difference_unresolved`

### 6.7 レート制限・不正利用対策

- APIキー単位、ユーザー単位、IP単位の複合レート制限を採用する。
- 具体的な閾値はフェーズ1/5で負荷見積りとユースケースを確認して決定する。
- 429レスポンスには`Retry-After`と`X-RateLimit-*`ヘッダーを返す。
- 認証失敗が短時間に連続するAPIキーprefix/IPは一時ブロック対象にする。
- 書き込み系APIは冪等性キー`Idempotency-Key`の対応を検討する。給料登録の重複を避けるため、フェーズ5では優先的に実装する。
- APIキー秘密値はログに出力しない。ログには`key_prefix`と`request_id`のみ記録する。

### 6.8 APIドキュメント形式

- OpenAPI 3.1で`openapi/public-v1.yaml`を管理する。
- Swagger UIまたはRedocで閲覧可能にする。
- 認証、スコープ、レート制限、エラー形式、サンプルコードを含める。
- 内部APIは開発者向けOpenAPIとして分離してもよいが、外部公開ドキュメントには含めない。

### 6.9 フェーズ1への引き継ぎ事項

1. 採用バックエンドフレームワークとDBマイグレーション手段を決める。
2. Argon2id/bcryptの具体パラメータを実行環境でベンチマークして決める。
3. Access/Refresh Tokenの有効期限とCookie属性を実装環境に合わせて決める。
4. PostgreSQLスキーマをマイグレーションとして実装する。
5. ユーザー登録時の初期カテゴリー・初期ルールをseed処理として実装する。
6. 内部APIの認証、ユーザー登録、ログイン、リフレッシュ、ログアウトを先に実装する。
7. 公開APIキーのDBモデルはフェーズ1で作成し、発行UI/公開API本体はフェーズ5で拡張できるようにする。
