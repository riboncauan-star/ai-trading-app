# 2. データモデル定義

給料自動振り分け家計簿アプリ / フェーズ0成果物

対象DBMS: **PostgreSQL 16**。型はPostgreSQLの型名で記述する。

---

## 2.1 全体像（ER図）

```mermaid
erDiagram
    users ||--o{ categories : "所有"
    users ||--o{ allocation_rules : "所有"
    users ||--o{ allocations : "所有"
    users ||--o{ api_keys : "発行"
    users ||--o{ refresh_tokens : "保持"
    users ||--o{ email_verification_tokens : "保持"
    users ||--o{ password_reset_tokens : "保持"
    users ||--o{ budgets : "設定"

    allocation_rules ||--|{ allocation_rule_items : "構成"
    categories ||--o{ allocation_rule_items : "参照"

    allocations ||--|{ allocation_items : "構成"
    allocation_rules ||--o{ allocations : "適用元"
    categories ||--o{ allocation_items : "参照"

    allocation_items ||--o{ allocation_adjustments : "調整履歴"
    allocations ||--o{ allocation_adjustments : "調整履歴"

    api_keys ||--o{ api_request_logs : "記録"
    api_keys ||--o{ allocations : "作成元"

    categories ||--o{ budgets : "対象"
```

### エンティティ一覧

| # | テーブル | 役割 | 導入フェーズ |
| --- | --- | --- | --- |
| 1 | `users` | ユーザーアカウントと認証情報 | 1 |
| 2 | `email_verification_tokens` | メールアドレス確認トークン | 1 |
| 3 | `password_reset_tokens` | パスワードリセットトークン | 1 |
| 4 | `refresh_tokens` | 端末単位のセッション（リフレッシュトークン） | 1 |
| 5 | `categories` | 配分先カテゴリー | 1 |
| 6 | `allocation_rules` | 振り分けルール（ヘッダ） | 2 |
| 7 | `allocation_rule_items` | 振り分けルール明細（カテゴリー×割合） | 2 |
| 8 | `allocations` | 振り分け実行結果（給料1件分） | 2 |
| 9 | `allocation_items` | 振り分け明細（カテゴリー単位の配分額） | 2 |
| 10 | `allocation_adjustments` | 手動調整の履歴 | 4 |
| 11 | `api_keys` | 公開API用のAPIキー | 5 |
| 12 | `api_request_logs` | 公開APIのリクエスト監査ログ | 5 |
| 13 | `audit_logs` | セキュリティ関連イベントの監査ログ | 1 |
| 14 | `budgets` | カテゴリー別の月次予算（任意機能） | 6 |

---

## 2.2 共通設計方針

| 方針 | 内容 |
| --- | --- |
| 主キー | `UUID`（UUIDv7をアプリ側で生成）。ログ系のみ`BIGSERIAL`。 |
| タイムスタンプ | `TIMESTAMPTZ`。DB既定値は`now()`。全てUTCで保存。 |
| 論理削除 | ユーザーが参照する主要マスタ（`categories`、`allocation_rules`）は`archived_at`による論理削除。履歴の整合性を保つため物理削除しない。 |
| 楽観的ロック | マルチデバイス同時編集を検出するため、更新対象テーブルに`version INT NOT NULL DEFAULT 1`を持たせる。更新時に`WHERE version = :expected`し、0行更新なら409を返す。 |
| 金額 | `BIGINT`（円単位の整数）。`NUMERIC`や浮動小数点は使わない。 |
| 割合 | `INTEGER`（bp単位。`10000` = 100%）。 |
| 所有者スコープ | ユーザーデータを持つ全テーブルに`user_id`を保持し、全クエリで必ず条件に含める（IDOR対策）。 |
| カスケード | ユーザー削除時は関連データを`ON DELETE CASCADE`で削除。履歴の参照元（カテゴリー等）は`RESTRICT`または`SET NULL`とし、スナップショット列で表示可能性を担保する。 |
| 文字列長 | 業務上の上限は`CHECK`制約で明示する（アプリ層のバリデーションと二重化）。 |

---

## 2.3 users

ユーザーアカウント。認証情報を含む。

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | UUIDv7 |
| `email` | `CITEXT` | NOT NULL, UNIQUE | 大文字小文字を区別しない。保存前にトリム＋小文字化して正規化 |
| `password_hash` | `TEXT` | NOT NULL | PHC文字列形式（例: `$argon2id$v=19$m=...`）。アルゴリズムとパラメータを内包する |
| `password_algo` | `TEXT` | NOT NULL, DEFAULT `'argon2id'`, CHECK IN (`'argon2id'`,`'bcrypt'`) | 段階的な移行のために保持 |
| `password_changed_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | 変更時に全セッションを失効させる判定に使用 |
| `display_name` | `TEXT` | NULL, CHECK `char_length <= 50` | 表示名 |
| `status` | `TEXT` | NOT NULL, DEFAULT `'pending_verification'`, CHECK IN (`'pending_verification'`,`'active'`,`'locked'`,`'deleted'`) | アカウント状態 |
| `email_verified_at` | `TIMESTAMPTZ` | NULL | メール確認完了日時 |
| `timezone` | `TEXT` | NOT NULL, DEFAULT `'Asia/Tokyo'` | IANAタイムゾーン名。対象月の判定に使用 |
| `currency` | `CHAR(3)` | NOT NULL, DEFAULT `'JPY'`, CHECK = `'JPY'` | 現状JPY固定。将来拡張用に列だけ確保 |
| `failed_login_count` | `INTEGER` | NOT NULL, DEFAULT `0` | 連続ログイン失敗回数。成功時に0へリセット |
| `locked_until` | `TIMESTAMPTZ` | NULL | 一時ロックの解除時刻 |
| `last_login_at` | `TIMESTAMPTZ` | NULL | 最終ログイン日時 |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | 更新時にトリガで更新 |
| `deleted_at` | `TIMESTAMPTZ` | NULL | 退会日時（論理削除） |

**インデックス**

- `UNIQUE (email)`（`CITEXT`により大文字小文字非依存）
- `INDEX (status) WHERE deleted_at IS NULL`

**業務ルール**

- `status = 'pending_verification'` の間はログイン可能だが、データ作成系APIは403とする（フェーズ1で最終決定）。
- `deleted_at` が設定されたユーザーは、同一メールアドレスでの再登録を許可するため`email`を
  `deleted+{id}@…` 形式へ書き換える（メールアドレスのUNIQUE制約と両立させるため）。

---

## 2.4 email_verification_tokens

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `token_hash` | `BYTEA` | NOT NULL, UNIQUE | 平文トークンのSHA-256。平文は保存しない |
| `expires_at` | `TIMESTAMPTZ` | NOT NULL | 発行から24時間 |
| `used_at` | `TIMESTAMPTZ` | NULL | 使用済み日時。一度のみ有効 |
| `requested_ip` | `INET` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**: `INDEX (user_id)`、`INDEX (expires_at)`（期限切れの定期削除用）

---

## 2.5 password_reset_tokens

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `token_hash` | `BYTEA` | NOT NULL, UNIQUE | 平文トークンのSHA-256 |
| `expires_at` | `TIMESTAMPTZ` | NOT NULL | 発行から30分 |
| `used_at` | `TIMESTAMPTZ` | NULL | 使用済み日時。一度のみ有効 |
| `requested_ip` | `INET` | NULL | 発行要求元IP |
| `requested_user_agent` | `TEXT` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**業務ルール**: 新しいトークンを発行した時点で、同一ユーザーの未使用トークンは全て無効化する。

---

## 2.6 refresh_tokens（セッション）

端末ごとのログインセッションを表す。リフレッシュトークンのローテーションと再利用検知に対応する。

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `token_hash` | `BYTEA` | NOT NULL, UNIQUE | 平文トークンのSHA-256 |
| `family_id` | `UUID` | NOT NULL | ローテーション系列の識別子。1端末＝1系列 |
| `parent_id` | `UUID` | NULL, FK → `refresh_tokens(id)` | ローテーション元 |
| `device_label` | `TEXT` | NULL, CHECK `char_length <= 80` | User-Agentから推定した表示名（例: `iPhone / Safari`） |
| `user_agent` | `TEXT` | NULL | |
| `ip_address` | `INET` | NULL | 最終使用元IP |
| `issued_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `expires_at` | `TIMESTAMPTZ` | NOT NULL | 発行から30日 |
| `absolute_expires_at` | `TIMESTAMPTZ` | NOT NULL | 系列の絶対期限（最初の発行から90日） |
| `last_used_at` | `TIMESTAMPTZ` | NULL | |
| `rotated_at` | `TIMESTAMPTZ` | NULL | 後継トークン発行日時 |
| `revoked_at` | `TIMESTAMPTZ` | NULL | 失効日時 |
| `revoked_reason` | `TEXT` | NULL, CHECK IN (`'logout'`,`'logout_all'`,`'rotated'`,`'reuse_detected'`,`'password_changed'`,`'expired'`,`'admin'`) | |

**インデックス**

- `UNIQUE (token_hash)`
- `INDEX (user_id) WHERE revoked_at IS NULL`
- `INDEX (family_id)`
- `INDEX (expires_at)`

**業務ルール**

- 既に`rotated_at`が設定されたトークンが再提示された場合、**再利用攻撃**とみなし
  同一`family_id`の全トークンを`reuse_detected`で失効させる。
- `password_changed_at`より前に発行されたトークンは無効として扱う。

---

## 2.7 categories

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | 所有者 |
| `name` | `TEXT` | NOT NULL, CHECK `char_length BETWEEN 1 AND 30` | カテゴリー名 |
| `color` | `TEXT` | NOT NULL, DEFAULT `'#5EB2FF'`, CHECK 正規表現 `^#[0-9A-Fa-f]{6}$` | グラフ・バッジ表示色 |
| `icon` | `TEXT` | NULL, CHECK `char_length <= 40` | アイコン識別子 |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | 表示順（昇順） |
| `is_system` | `BOOLEAN` | NOT NULL, DEFAULT `false` | 初期生成カテゴリーか |
| `version` | `INTEGER` | NOT NULL, DEFAULT `1` | 楽観的ロック |
| `archived_at` | `TIMESTAMPTZ` | NULL | 論理削除日時 |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**

- `UNIQUE (user_id, name) WHERE archived_at IS NULL` — 有効なカテゴリー名はユーザー内で一意
- `INDEX (user_id, sort_order) WHERE archived_at IS NULL`

**初期生成カテゴリー（F-507）**

| 順 | 名称 | 既定割合 | 色 |
| --- | --- | --- | --- |
| 1 | 生活費 | 50.00%（5000bp） | `#5EB2FF` |
| 2 | 貯金 | 20.00%（2000bp） | `#35D08F` |
| 3 | 投資 | 10.00%（1000bp） | `#D4AF37` |
| 4 | 娯楽費 | 10.00%（1000bp） | `#FF6678` |
| 5 | 予備費 | 10.00%（1000bp） | `#A99B77` |
| 6 | その他 | 0.00%（0bp） | `#8E8E93` |

合計 = 10000bp（100%）。

---

## 2.8 allocation_rules

振り分けルールのヘッダ。デフォルトルールの保持（F-602）を担う。

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `name` | `TEXT` | NOT NULL, CHECK `char_length BETWEEN 1 AND 50` | ルール名 |
| `is_default` | `BOOLEAN` | NOT NULL, DEFAULT `false` | デフォルトルールか |
| `default_adjustment_mode` | `TEXT` | NOT NULL, DEFAULT `'auto_balance'`, CHECK IN (`'auto_balance'`,`'warn_only'`) | 調整モードの既定値 |
| `rounding_strategy` | `TEXT` | NOT NULL, DEFAULT `'largest_remainder'`, CHECK IN (`'largest_remainder'`,`'remainder_to_category'`) | 端数処理方式 |
| `remainder_category_id` | `UUID` | NULL, FK → `categories(id)` ON DELETE SET NULL | `remainder_to_category`時の端数受けカテゴリー |
| `version` | `INTEGER` | NOT NULL, DEFAULT `1` | 楽観的ロック |
| `archived_at` | `TIMESTAMPTZ` | NULL | 論理削除 |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**

- `UNIQUE (user_id) WHERE is_default = true AND archived_at IS NULL` — デフォルトはユーザーごとに常に1件
- `INDEX (user_id) WHERE archived_at IS NULL`

**業務ルール**

- 新しいルールをデフォルトに設定する操作は、同一トランザクション内で
  既存デフォルトの解除 → 新規設定 の順に行う。
- デフォルトルールはアーカイブできない（別のルールをデフォルトにしてから実行する）。
- `rounding_strategy = 'remainder_to_category'` の場合、`remainder_category_id` は NOT NULL 相当（アプリ層で検証）。

---

## 2.9 allocation_rule_items

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `rule_id` | `UUID` | NOT NULL, FK → `allocation_rules(id)` ON DELETE CASCADE | |
| `category_id` | `UUID` | NOT NULL, FK → `categories(id)` ON DELETE RESTRICT | |
| `ratio_bp` | `INTEGER` | NOT NULL, CHECK `BETWEEN 0 AND 10000` | 割合（bp） |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | 端数配分の決定性のためにも使用 |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**

- `UNIQUE (rule_id, category_id)` — 同一ルール内で同一カテゴリーの重複を禁止
- `INDEX (category_id)`

**業務ルール（重要）**

- **1ルール内の`ratio_bp`の合計は必ず`10000`であること。**
  実装は次の二重化で担保する。
  1. アプリ層（サービス）でルール保存トランザクション内に検証し、違反時は`422`を返す。
  2. DB層で遅延制約（`CONSTRAINT TRIGGER ... DEFERRABLE INITIALLY DEFERRED`）により
     コミット時に合計を再検証する。明細を1行ずつ更新する過程では一時的に100%を外れるため、
     即時制約ではなく遅延制約とする。
- カテゴリーの論理削除時、そのカテゴリーを参照する有効なルール明細が存在する場合は、
  「ルールから外してから削除する」か「削除と同時に割合を他へ寄せる」かをユーザーに選択させる
  （詳細は [07-edge-cases.md](./07-edge-cases.md) EC-05）。

---

## 2.10 allocations

給料入力1件に対する振り分け結果。過去の結果が後からのルール変更に影響されないよう、
適用時点のルール内容をJSONBスナップショットとして保持する。

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `rule_id` | `UUID` | NULL, FK → `allocation_rules(id)` ON DELETE SET NULL | 適用元ルール（削除後もNULLで履歴は残る） |
| `rule_snapshot` | `JSONB` | NOT NULL | 適用時点のルール内容（後述のスキーマ） |
| `salary_amount` | `BIGINT` | NOT NULL, CHECK `BETWEEN 0 AND 1000000000` | 手取り給料額（円） |
| `allocated_total` | `BIGINT` | NOT NULL, CHECK `>= 0` | 明細の`adjusted_amount`合計 |
| `difference_amount` | `BIGINT` | NOT NULL, DEFAULT `0` | `salary_amount - allocated_total`。0以外は差額あり |
| `adjustment_mode` | `TEXT` | NOT NULL, CHECK IN (`'auto_balance'`,`'warn_only'`) | この振り分けに適用中の調整モード |
| `status` | `TEXT` | NOT NULL, DEFAULT `'draft'`, CHECK IN (`'draft'`,`'confirmed'`) | 下書き / 確定 |
| `period_year_month` | `CHAR(7)` | NOT NULL, CHECK 正規表現 `^\d{4}-(0[1-9]\|1[0-2])$` | 対象月。ユーザータイムゾーン基準 |
| `source` | `TEXT` | NOT NULL, DEFAULT `'web'`, CHECK IN (`'web'`,`'public_api'`) | 作成経路 |
| `api_key_id` | `UUID` | NULL, FK → `api_keys(id)` ON DELETE SET NULL | 公開API経由の場合の発信元キー |
| `idempotency_key` | `TEXT` | NULL, CHECK `char_length <= 128` | 公開APIの冪等性キー |
| `memo` | `TEXT` | NULL, CHECK `char_length <= 200` | |
| `version` | `INTEGER` | NOT NULL, DEFAULT `1` | 楽観的ロック |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `confirmed_at` | `TIMESTAMPTZ` | NULL | 確定日時 |

**インデックス**

- `INDEX (user_id, period_year_month DESC, created_at DESC)` — 履歴一覧・前月比較用
- `UNIQUE (user_id, idempotency_key) WHERE idempotency_key IS NOT NULL`
- `INDEX (api_key_id) WHERE api_key_id IS NOT NULL`

**`rule_snapshot` のJSONBスキーマ**

```json
{
  "rule_id": "0190f3c2-....",
  "rule_name": "デフォルトルール",
  "rounding_strategy": "largest_remainder",
  "remainder_category_id": null,
  "captured_at": "2026-09-04T00:00:00Z",
  "items": [
    { "category_id": "0190f3c3-....", "category_name": "生活費", "ratio_bp": 5000, "sort_order": 1 },
    { "category_id": "0190f3c4-....", "category_name": "貯金",   "ratio_bp": 2000, "sort_order": 2 }
  ]
}
```

**業務ルール**

- 同一 `period_year_month` に複数件の振り分けを作成できる（ボーナスや複数回払いに対応）。
  月次集計は同月の全件を合算する。
- `difference_amount` は保存のたびに `salary_amount - SUM(allocation_items.adjusted_amount)` で再計算する（アプリ層で保証）。
- `adjustment_mode = 'auto_balance'` かつ全カテゴリーがロックされていない通常状態では、
  `difference_amount` は常に `0` となる。

---

## 2.11 allocation_items

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `allocation_id` | `UUID` | NOT NULL, FK → `allocations(id)` ON DELETE CASCADE | |
| `category_id` | `UUID` | NULL, FK → `categories(id)` ON DELETE SET NULL | カテゴリー削除後もNULLで履歴は残る |
| `category_name_snapshot` | `TEXT` | NOT NULL | 適用時点のカテゴリー名（表示用） |
| `category_color_snapshot` | `TEXT` | NOT NULL, DEFAULT `'#8E8E93'` | 適用時点の色（グラフ用） |
| `ratio_bp` | `INTEGER` | NOT NULL, CHECK `BETWEEN 0 AND 10000` | 適用時点の割合 |
| `calculated_amount` | `BIGINT` | NOT NULL, CHECK `>= 0` | 自動計算による配分額（手動調整後も不変） |
| `adjusted_amount` | `BIGINT` | NOT NULL, CHECK `>= 0` | 最終的な配分額。未調整なら`calculated_amount`と同値 |
| `is_manually_adjusted` | `BOOLEAN` | NOT NULL, DEFAULT `false` | ユーザーが直接編集した行か |
| `is_locked` | `BOOLEAN` | NOT NULL, DEFAULT `false` | 自動再配分の対象外か |
| `sort_order` | `INTEGER` | NOT NULL, DEFAULT `0` | 表示順・端数配分の決定性に使用 |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**

- `UNIQUE (allocation_id, category_id) WHERE category_id IS NOT NULL`
- `INDEX (allocation_id, sort_order)`
- `INDEX (category_id, allocation_id)` — カテゴリー別の月次集計用

**業務ルール**

- `adjusted_amount` は負値を許さない。自動再配分で負になる場合は`0`にクランプし、
  配りきれない差分は`difference_amount`として残す（[07-edge-cases.md](./07-edge-cases.md) EC-08）。
- `is_manually_adjusted = true` になった行は、同時に `is_locked = true` とする（F-405）。
- 「自動計算値に戻す」操作（F-409）では、全行の`adjusted_amount = calculated_amount`、
  `is_manually_adjusted = false`、`is_locked = false` にリセットする。

---

## 2.12 allocation_adjustments（調整履歴）

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `allocation_id` | `UUID` | NOT NULL, FK → `allocations(id)` ON DELETE CASCADE | |
| `allocation_item_id` | `UUID` | NULL, FK → `allocation_items(id)` ON DELETE SET NULL | 直接編集された明細 |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `operation` | `TEXT` | NOT NULL, CHECK IN (`'manual_edit'`,`'lock'`,`'unlock'`,`'reset'`,`'mode_change'`,`'rebalance'`) | 操作種別 |
| `mode` | `TEXT` | NOT NULL, CHECK IN (`'auto_balance'`,`'warn_only'`) | 操作時点の調整モード |
| `before_amount` | `BIGINT` | NULL | 対象明細の変更前金額 |
| `after_amount` | `BIGINT` | NULL | 対象明細の変更後金額 |
| `delta_amount` | `BIGINT` | NULL | `after_amount - before_amount` |
| `redistribution` | `JSONB` | NOT NULL, DEFAULT `'[]'` | 自動調整で影響を受けた他明細の差分一覧 |
| `difference_after` | `BIGINT` | NOT NULL, DEFAULT `0` | 操作後の`difference_amount` |
| `actor_type` | `TEXT` | NOT NULL, DEFAULT `'user'`, CHECK IN (`'user'`,`'api_key'`) | |
| `api_key_id` | `UUID` | NULL, FK → `api_keys(id)` ON DELETE SET NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**: `INDEX (allocation_id, created_at DESC)`

**`redistribution` のJSONBスキーマ**

```json
[
  { "allocation_item_id": "0190...", "category_name": "娯楽費", "before": 25000, "after": 22000, "delta": -3000 },
  { "allocation_item_id": "0190...", "category_name": "予備費", "before": 25000, "after": 23000, "delta": -2000 }
]
```

---

## 2.13 api_keys（公開API利用者管理）

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | キーID。表示・失効操作に使用 |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | キーの所有ユーザー。APIキーはこのユーザーのデータのみ操作可能 |
| `name` | `TEXT` | NOT NULL, CHECK `char_length BETWEEN 1 AND 50` | 用途がわかる表示名（例: `家計ダッシュボード連携`） |
| `key_prefix` | `TEXT` | NOT NULL, CHECK `char_length <= 24` | 一覧表示用の先頭部分（例: `hbk_live_7f3a`） |
| `key_hash` | `BYTEA` | NOT NULL, UNIQUE | 平文キーのSHA-256。平文は保存しない |
| `key_last4` | `CHAR(4)` | NOT NULL | 末尾4文字（識別補助） |
| `scopes` | `TEXT[]` | NOT NULL, DEFAULT `'{}'` | 許可スコープ（[06](./06-public-api-design.md) 参照） |
| `rate_limit_per_min` | `INTEGER` | NOT NULL, DEFAULT `60`, CHECK `> 0` | 分あたり上限 |
| `rate_limit_per_day` | `INTEGER` | NOT NULL, DEFAULT `10000`, CHECK `> 0` | 日あたり上限 |
| `allowed_ips` | `INET[]` | NULL | 指定時はこのIP/CIDRからのみ許可 |
| `last_used_at` | `TIMESTAMPTZ` | NULL | 最終利用日時 |
| `last_used_ip` | `INET` | NULL | |
| `expires_at` | `TIMESTAMPTZ` | NULL | 有効期限（NULLなら無期限） |
| `revoked_at` | `TIMESTAMPTZ` | NULL | 失効日時 |
| `rotated_from_id` | `UUID` | NULL, FK → `api_keys(id)` | ローテーション元のキー |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**

- `UNIQUE (key_hash)` — 検証時はこの列だけで1回のインデックス検索を行う
- `INDEX (user_id) WHERE revoked_at IS NULL`
- `INDEX (expires_at) WHERE revoked_at IS NULL`

**業務ルール**

- 平文キーは発行レスポンスで一度だけ返し、以後は再取得できない（F-909）。
- 1ユーザーあたりの有効なキー数の上限は `10` とする。
- `last_used_at` の更新は毎リクエストのDB書き込みを避けるため、
  Redis上で最新値を保持し、5分間隔でバッチ反映する。

---

## 2.14 api_request_logs（公開APIの監査ログ）

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `BIGSERIAL` | PK | |
| `request_id` | `UUID` | NOT NULL | リクエスト相関ID（レスポンスヘッダ`X-Request-Id`と一致） |
| `api_key_id` | `UUID` | NULL, FK → `api_keys(id)` ON DELETE SET NULL | 認証失敗時はNULL |
| `user_id` | `UUID` | NULL, FK → `users(id)` ON DELETE SET NULL | |
| `method` | `TEXT` | NOT NULL | HTTPメソッド |
| `path` | `TEXT` | NOT NULL | ルートテンプレート（例: `/public/v1/allocations/{id}`）。IDの生値は含めない |
| `status_code` | `INTEGER` | NOT NULL | |
| `error_code` | `TEXT` | NULL | アプリ定義のエラーコード |
| `latency_ms` | `INTEGER` | NOT NULL | |
| `ip_address` | `INET` | NULL | |
| `user_agent` | `TEXT` | NULL | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**運用**

- `created_at` による月次レンジパーティション。保持期間は90日で、古いパーティションをDROP。
- リクエスト/レスポンスのボディは保存しない（財務データの二重保持を避けるため）。

---

## 2.15 audit_logs（セキュリティ監査ログ）

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `BIGSERIAL` | PK | |
| `user_id` | `UUID` | NULL, FK → `users(id)` ON DELETE SET NULL | |
| `actor_type` | `TEXT` | NOT NULL, DEFAULT `'user'`, CHECK IN (`'user'`,`'api_key'`,`'system'`) | |
| `api_key_id` | `UUID` | NULL, FK → `api_keys(id)` ON DELETE SET NULL | |
| `event_type` | `TEXT` | NOT NULL | 下表参照 |
| `target_type` | `TEXT` | NULL | 対象エンティティ種別 |
| `target_id` | `UUID` | NULL | 対象エンティティID |
| `ip_address` | `INET` | NULL | |
| `user_agent` | `TEXT` | NULL | |
| `metadata` | `JSONB` | NOT NULL, DEFAULT `'{}'` | 補足情報（秘匿値は含めない） |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**記録対象の`event_type`**

`user.signup` / `user.email_verified` / `auth.login_succeeded` / `auth.login_failed` /
`auth.locked` / `auth.logout` / `auth.logout_all` / `auth.token_reuse_detected` /
`password.reset_requested` / `password.reset_completed` / `password.changed` /
`api_key.created` / `api_key.revoked` / `api_key.rotated` / `user.deleted`

**インデックス**: `INDEX (user_id, created_at DESC)`、`INDEX (event_type, created_at DESC)`

---

## 2.16 budgets（任意機能 / フェーズ6）

| 列名 | 型 | 制約 | 説明 |
| --- | --- | --- | --- |
| `id` | `UUID` | PK | |
| `user_id` | `UUID` | NOT NULL, FK → `users(id)` ON DELETE CASCADE | |
| `category_id` | `UUID` | NOT NULL, FK → `categories(id)` ON DELETE CASCADE | |
| `period_year_month` | `CHAR(7)` | NOT NULL, CHECK 正規表現 `^\d{4}-(0[1-9]\|1[0-2])$` | 対象月 |
| `planned_amount` | `BIGINT` | NOT NULL, CHECK `>= 0` | 予算額（円） |
| `version` | `INTEGER` | NOT NULL, DEFAULT `1` | |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, DEFAULT `now()` | |

**インデックス**: `UNIQUE (user_id, category_id, period_year_month)`

---

## 2.17 マルチデバイス同期のためのデータ制御

| 論点 | 方針 |
| --- | --- |
| 同時編集の検出 | `version`列による楽観的ロック。更新APIは`If-Match: "<version>"`ヘッダ、または本文の`version`を必須とする。 |
| 競合時の応答 | `409 Conflict` + 現在のサーバー側リソースを本文に含め、クライアントが差分を提示できるようにする。 |
| 更新の原子性 | 「明細の一括更新 + ヘッダの合計再計算」は単一トランザクション内で実行する。 |
| 参照の一貫性 | 一覧取得APIは`updated_at`とETagを返し、クライアントは`If-None-Match`で304を得られる。 |
| リアルタイム性 | 初期リリースはポーリング（画面フォーカス時の再取得）で対応。WebSocket/SSEは将来拡張。 |

---

## 2.18 保持・削除ポリシー

| データ | ポリシー |
| --- | --- |
| ユーザーデータ（カテゴリー・ルール・振り分け） | 退会時に30日の猶予後、物理削除（`ON DELETE CASCADE`） |
| `refresh_tokens` | 期限切れから7日後に日次ジョブで物理削除 |
| `email_verification_tokens` / `password_reset_tokens` | 期限切れから24時間後に日次ジョブで物理削除 |
| `api_request_logs` | 90日保持（パーティションDROP） |
| `audit_logs` | 1年保持（最終的な期間はフェーズ0時点では未確定。[README](./README.md) の持ち越し事項6を参照） |
