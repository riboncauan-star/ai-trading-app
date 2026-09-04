# 5. バックエンドアーキテクチャ設計

給料自動振り分け家計簿アプリ / フェーズ0成果物

---

## 5.1 技術スタックの選定

| 層 | 採用技術 | 選定理由 |
| --- | --- | --- |
| バックエンド言語 | Python 3.12 | 既存リポジトリがPython資産（Streamlitアプリ）を持ち、CIもPython前提で整備済み。チームの学習コストが最小 |
| Webフレームワーク | FastAPI | Pydanticによる型付きバリデーションが金額・割合の厳密な検証に適合し、**OpenAPI 3.1仕様を実装から自動生成できる**（F-906 / NFR-M04を構造的に満たす）。ASGIで非同期I/Oに対応 |
| バリデーション | Pydantic v2 | 型注釈からの厳格な検証。整数の範囲制約、カスタムバリデータの記述が容易 |
| ORM | SQLAlchemy 2.0（async） | 明示的なトランザクション制御と生SQLへの逃げ道の両立。楽観的ロックの実装が容易 |
| マイグレーション | Alembic | SQLAlchemyと統合。前方・後方の移行手順を明示できる |
| DB | **PostgreSQL 16** | 5.2参照 |
| キャッシュ / レート制限 | **Redis 7** | 5.3参照 |
| ASGIサーバー | Uvicorn（Gunicornワーカー管理） | FastAPIの標準構成 |
| 認証 | 自前実装（`argon2-cffi` + `PyJWT`） | 要件がメール/パスワードのみで外部IdPが不要。依存を増やさず、[04](./04-auth-design.md) の設計を正確に実装できる |
| フロントエンド | React 18 + TypeScript + Vite | コンポーネント単位のレスポンシブ実装と型安全なAPIクライアント生成（OpenAPIから）に適する |
| フロントエンド状態管理 | TanStack Query | サーバー状態のキャッシュ・再取得・無効化を標準化でき、マルチデバイス同期の再取得要件（F-804）に直結する |
| グラフ | Recharts | ドーナツグラフの実装が簡潔で、レスポンシブ対応が容易 |
| テスト | pytest / pytest-asyncio / httpx / Testcontainers | 実DBに対する結合テストを含めて自動化する |
| Lint / 型 | Ruff / mypy（バックエンド）、ESLint / TypeScript（フロントエンド） | CIで強制 |

### 検討したが採用しなかった選択肢

| 候補 | 不採用の理由 |
| --- | --- |
| Django + DRF | 管理画面や多機能なORMは本要件に対して過剰。OpenAPI生成もFastAPIほど自然ではない |
| Node.js（NestJS等） | 技術的には妥当だが、既存リポジトリのPython資産とCI構成から乖離し、運用言語が2つになる |
| Streamlitの拡張 | 現在のリポジトリはStreamlitだが、Streamlitは公開API提供・認証・マルチデバイスセッション管理に適さない。本アプリは独立した構成とする |
| Firebase / Supabase（BaaS） | 認証とDBは短時間で用意できるが、公開APIのAPIキー発行・スコープ・レート制限を自前で作る必要があり、結局サーバー実装が要る。また振り分け計算をサーバー側の単一ロジックに集約しづらい |

---

## 5.2 データベース選定: PostgreSQL 16

| 観点 | 内容 |
| --- | --- |
| トランザクション | 「明細の一括更新 + ヘッダ合計の再計算 + 調整履歴の記録」を単一トランザクションで原子的に処理する必要があり、強いACID保証が必須（NFR-A03） |
| 整合性制約 | `CHECK`制約（金額の範囲、割合0〜10000bp）、部分ユニークインデックス（`WHERE archived_at IS NULL`、`WHERE is_default = true`）、遅延制約トリガ（割合合計=10000bp）を宣言的に表現でき、アプリのバグがデータを壊すのを防げる |
| 型 | `CITEXT`（大文字小文字非依存のメール）、`INET`（IPアドレス）、`TEXT[]`（スコープ）、`JSONB`（ルールスナップショット）を標準で利用できる |
| JSONB | ルールのスナップショットや再配分の内訳を、正規化しすぎずに保持できる |
| 運用 | マネージドサービスが広く提供され、PITRバックアップが容易（NFR-A02） |

**代替の不採用理由**: MySQLは部分ユニークインデックスと遅延制約を持たず、
同等の保証をアプリ層に寄せる必要がある。MongoDB等のドキュメントDBは
金額を扱う複数テーブル更新の原子性と制約表現で不利。SQLiteはマルチデバイス同期の
同時書き込み要件に対して並行性が不足する。

### 接続とトランザクション方針

- 接続プール: SQLAlchemyの`async_engine`（`pool_size=10`, `max_overflow=10` を初期値、負荷試験で調整）。
- リクエストスコープで1セッションを払い出し、レスポンス送出時にクローズする。
- 書き込み系ユースケースは**サービス層のメソッド単位でトランザクション境界を持つ**。
  ルータでのコミットは行わない。
- 金額を更新するユースケースでは、対象の`allocations`行を`SELECT ... FOR UPDATE`で取得してから
  明細を更新し、同一デバイスからの並行リクエストによる読み書き競合を防ぐ。

---

## 5.3 Redisの用途

| 用途 | キー例 | TTL |
| --- | --- | --- |
| 公開APIのレート制限（トークンバケット） | `rl:apikey:<key_id>:min` / `:day` | 60秒 / 86400秒 |
| 認証系のレート制限 | `rl:login:email:<sha256>` / `rl:login:ip:<ip>` | 900秒 |
| APIキー検証結果のキャッシュ | `apikey:<sha256(key)>` | 60秒 |
| `api_keys.last_used_at` のバッファ | `apikey:lastused:<key_id>` | 300秒（バッチでDB反映） |
| 冪等性キーの短期ロック | `idem:<user_id>:<key>` | 60秒 |

Redisが停止した場合の縮退方針:

- **レート制限**: フェイルクローズ（429を返す）ではなく、**フェイルオープン**とする。
  ただしその間はIP単位のプロキシ側制限に依拠し、監視アラートを発報する。
  レート制限は不正利用対策であり、正当な利用者の可用性を優先する。
- **APIキー検証キャッシュ**: キャッシュミスとして扱い、DBへ直接問い合わせる（正しさに影響しない）。
- **認証レート制限**: DB上の`failed_login_count` / `locked_until`が独立して機能するため、
  アカウントロックの保護は維持される。

---

## 5.4 レイヤ構成

```
リクエスト
   │
   ├─ ミドルウェア（相関ID付与 / 構造化ログ / セキュリティヘッダ / CORS）
   │
   ├─ ルータ層（内部API または 公開API）
   │     ・HTTPの関心事のみ（パス、ステータス、ヘッダ）
   │     ・Pydanticスキーマによる入出力の検証
   │     ・認証依存（JWT検証 or APIキー検証）を注入
   │
   ├─ サービス層（ドメインユースケース）
   │     ・トランザクション境界
   │     ・認可（user_idスコープの強制）
   │     ・ドメインモジュールの呼び出し
   │
   ├─ ドメイン層（純粋ロジック / I/Oなし）
   │     ・allocation_engine: 割合からの配分計算（最大剰余法）
   │     ・adjustment_engine: 手動調整と再配分 / 差額算出
   │     ・純関数として実装し、DBもHTTPも知らない
   │
   └─ リポジトリ層（永続化）
         ・SQLAlchemyのクエリを集約
         ・user_idによる絞り込みをここで必ず適用
```

### ディレクトリ構成（案）

既存のStreamlitアプリ（`app.py` / `app.html`）には手を加えず、新規ディレクトリに構築する。

```
backend/
  app/
    main.py                    # ASGIアプリ組み立て（内部/公開サブアプリのマウント）
    core/
      config.py                # 環境変数による設定（Pydantic Settings）
      security.py              # ハッシュ化・トークン生成・定数時間比較
      logging.py               # 構造化ログ設定
      errors.py                # 例外定義とハンドラ（RFC 9457変換を含む）
    db/
      session.py               # エンジン・セッション管理
      models/                  # SQLAlchemyモデル
      migrations/              # Alembic
    domain/
      allocation_engine.py     # 配分計算（純関数・I/Oなし）
      adjustment_engine.py     # 調整・再配分（純関数・I/Oなし）
      money.py                 # 円整数とbpの変換・検証
    services/
      auth_service.py
      category_service.py
      rule_service.py
      allocation_service.py
      api_key_service.py
      report_service.py
    repositories/
    api/
      internal/                # /api/v1
        deps.py                # 現在ユーザーの解決（JWT）
        routers/
      public/                  # /public/v1
        deps.py                # APIキー検証・スコープ検証・レート制限
        routers/
        schemas.py             # 公開API専用の入出力スキーマ（内部と分離）
  tests/
    unit/                      # ドメイン層（DB不要）
    integration/               # API + 実DB
frontend/
  src/
    api/                       # OpenAPIから生成した型付きクライアント
    features/
      auth/ salary/ rules/ result/ adjust/ history/ settings/
    components/                # 共通UI（ボタン、入力、金額表示、グラフ）
    hooks/
    styles/
```

---

## 5.5 内部API / 公開API の分離方針

**結論: 同一プロセス内で、独立した2つのASGIサブアプリケーションとしてマウントする。**

```python
# backend/app/main.py（構成イメージ）
app = FastAPI()                       # ルート。ヘルスチェックと共通ミドルウェア
app.mount("/api/v1", internal_app)    # 自社フロントエンド専用
app.mount("/public/v1", public_app)   # 外部アプリ向け
```

### なぜ分離するのか

| 理由 | 内容 |
| --- | --- |
| 認証方式が異なる | 内部はJWT + Cookie、公開はAPIキー。1つのルータで両方を受け付けると、認証分岐の抜けが権限昇格に直結する |
| 適用すべき制御が異なる | 公開APIにはスコープ検証・レート制限・監査ログが必須。内部APIにはCSRF対策が必須。ミドルウェアの適用単位を分けることで「付け忘れ」を構造的に防ぐ |
| 互換性の責任が異なる | 公開APIは外部アプリとの契約であり、破壊的変更にはバージョンアップと移行期間が要る。内部APIはフロントエンドと同時デプロイできるため自由に変更できる |
| 公開範囲が異なる | 内部APIのスキーマ（内部IDや管理用フィールドを含む）を外部に露出させない。公開APIは専用のスキーマで応答を組み立てる |
| ドキュメントが異なる | OpenAPI仕様を公開APIのみ外部公開できる。内部APIのドキュメントは本番で無効化する |

### なぜ別プロセス（別サービス）に分けないのか

初期段階では、公開APIは内部APIと同じドメインロジック・同じDBを使い、
トラフィックも小さい。プロセスを分けると、共有コードの配布、デプロイ、
スキーマ移行の同期といった運用コストが先に発生する。
サブアプリとして分離しておけば、必要になった時点で**そのままモジュールを切り出して
別サービス化できる**（ドメイン層とサービス層がHTTPに依存していないため）。

分離の判断基準（将来）: 公開APIのトラフィックが内部APIを上回る、
または公開APIの障害が本体UIに波及するリスクが顕在化した時点で別デプロイに切り出す。

### 適用されるミドルウェア / 依存関係の対比

| 制御 | 内部API `/api/v1` | 公開API `/public/v1` |
| --- | --- | --- |
| 認証 | JWT（`Authorization: Bearer <jwt>`） | APIキー（`Authorization: Bearer hbk_live_...`） |
| セッションCookie | 使用する（リフレッシュのみ） | **使用しない** |
| CSRF対策 | 適用（Cookie利用エンドポイント） | 不要（Cookieを使わない） |
| スコープ検証 | なし（ユーザー本人の全権限） | **あり**（エンドポイントごとに必須スコープを宣言） |
| レート制限 | 認証系のみ | **全エンドポイント**（APIキー単位） |
| CORS | 自社オリジンのみ、`credentials: true` | `*` 許可、`credentials` なし |
| 監査ログ | 認証・APIキー操作のみ | **全リクエスト**（`api_request_logs`） |
| エラー形式 | アプリ独自のJSONエラー | **RFC 9457 `application/problem+json`** |
| 冪等性キー | 不要 | 書き込み系で対応 |
| OpenAPI公開 | 本番では無効化 | `/public/v1/openapi.json` で公開 |
| バージョニング | フロントエンドと同時更新のため実質不要 | パスにバージョンを持ち、廃止時は移行期間を設ける |

### 共有される部分

ドメイン層とサービス層は**両方の入口から共有される**。
これが本設計の中心的な意図であり、「Web画面で計算した結果」と
「公開API経由で計算した結果」が一致することを実装上保証する（NFR-M01）。

```mermaid
flowchart TD
    IN["内部APIルータ<br/>/api/v1/allocations"] --> SVC
    PUB["公開APIルータ<br/>/public/v1/allocations"] --> SVC
    SVC[allocation_service] --> ENG[domain/allocation_engine<br/>純関数・I/Oなし]
    SVC --> REPO[repositories]
    REPO --> PG[(PostgreSQL)]
```

---

## 5.6 ドメイン層の設計

### 5.6.1 振り分け計算エンジン

```python
# backend/app/domain/allocation_engine.py（シグネチャ案）

@dataclass(frozen=True)
class RuleItem:
    category_id: UUID
    ratio_bp: int          # 0..10000
    sort_order: int

@dataclass(frozen=True)
class AllocatedItem:
    category_id: UUID
    ratio_bp: int
    amount: int            # 円

def calculate(
    salary_amount: int,
    items: Sequence[RuleItem],
    strategy: RoundingStrategy = RoundingStrategy.LARGEST_REMAINDER,
    remainder_category_id: UUID | None = None,
) -> list[AllocatedItem]:
    """割合から配分額を算出する。

    事後条件: sum(result.amount) == salary_amount を常に満たす。
    """
```

**最大剰余法のアルゴリズム**

1. 各カテゴリーについて `base = (salary * ratio_bp) // 10000`、`remainder = (salary * ratio_bp) % 10000` を求める。
2. `base` の合計と `salary` の差 `leftover` を求める（`leftover` は 0以上、カテゴリー数未満）。
3. `remainder` の降順、同値の場合は `sort_order` 昇順、さらに同値なら `category_id` 昇順で並べ、
   先頭から `leftover` 件に1円ずつ加算する。
4. 結果の合計が `salary` に一致することをアサートする。

すべて整数演算のみで行い、浮動小数点を経由しない。並び順のタイブレークを
`sort_order` → `category_id` まで定めることで、同一入力に対する結果の決定性を保証する（F-203）。

`strategy = REMAINDER_TO_CATEGORY` の場合は、手順3の代わりに`leftover`全額を
指定カテゴリーへ加算する。

### 5.6.2 調整エンジン

```python
# backend/app/domain/adjustment_engine.py（シグネチャ案）

@dataclass(frozen=True)
class AdjustmentResult:
    items: list[AdjustedItem]     # 全明細（変更されなかった行も含む）
    allocated_total: int
    difference_amount: int        # salary - allocated_total
    redistribution: list[Redistribution]
    warning: AdjustmentWarning | None

def apply_manual_adjustment(
    salary_amount: int,
    items: Sequence[AdjustedItem],
    target_item_id: UUID,
    new_amount: int,
    mode: AdjustmentMode,          # AUTO_BALANCE | WARN_ONLY
) -> AdjustmentResult:
```

**`AUTO_BALANCE`（残額自動調整）の手順**

1. 対象行を`new_amount`に更新し、`is_manually_adjusted = True`、`is_locked = True` とする。
2. 再配分対象＝ロックされていない他の全行を集める。
3. 対象が空なら、再配分できないので差額として残し、`warning = NO_UNLOCKED_TARGET` を返す。
4. 差分 `delta = new_amount - old_amount` を、再配分対象の**現在額の比率**で按分する
   （現在額の合計が0の場合は均等按分）。按分にも最大剰余法を用い、1円のズレも出さない。
5. 按分の結果が負になる行は`0`にクランプする。クランプで配りきれなかった分は
   残りの行へ再帰的に配る。全行が0になっても配りきれない場合は差額として残し、
   `warning = CANNOT_ABSORB` を返す。
6. `difference_amount = salary - sum(adjusted)` を算出する（通常は0）。

**`WARN_ONLY`（差額警告表示）の手順**

1. 対象行のみを更新する。他の行は一切変更しない。
2. `difference_amount = salary - sum(adjusted)` を算出する。
3. `difference_amount != 0` なら `warning = HAS_DIFFERENCE`（符号付きの差額を含む）を返す。

いずれのエンジンも**I/Oを持たない純関数**として実装するため、
DBを起動せずに網羅的な単体テストを書ける（NFR-M02のカバレッジ90%はここで達成する）。

---

## 5.7 内部APIエンドポイント一覧

認証関連は [04-auth-design.md](./04-auth-design.md) 4.7 を参照。

### カテゴリー

| メソッド | パス | 概要 |
| --- | --- | --- |
| `GET` | `/api/v1/categories` | 一覧（既定はアーカイブ除外。`?include_archived=true`で含める） |
| `POST` | `/api/v1/categories` | 作成 |
| `GET` | `/api/v1/categories/{id}` | 取得 |
| `PATCH` | `/api/v1/categories/{id}` | 更新（`If-Match`必須） |
| `DELETE` | `/api/v1/categories/{id}` | アーカイブ（論理削除）。`?reassign_ratio_to={id}`で割合の移譲先を指定 |
| `POST` | `/api/v1/categories/reorder` | 並び順の一括更新 |

### 振り分けルール

| メソッド | パス | 概要 |
| --- | --- | --- |
| `GET` | `/api/v1/allocation-rules` | 一覧 |
| `POST` | `/api/v1/allocation-rules` | 作成（明細込み。合計10000bpを検証） |
| `GET` | `/api/v1/allocation-rules/default` | デフォルトルールの取得 |
| `GET` | `/api/v1/allocation-rules/{id}` | 取得 |
| `PUT` | `/api/v1/allocation-rules/{id}` | 更新（明細を丸ごと置換、`If-Match`必須） |
| `POST` | `/api/v1/allocation-rules/{id}/default` | デフォルトに設定 |
| `DELETE` | `/api/v1/allocation-rules/{id}` | アーカイブ |

### 振り分け

| メソッド | パス | 概要 |
| --- | --- | --- |
| `POST` | `/api/v1/allocations/preview` | **保存せず**計算のみ（S-10のリアルタイム表示用） |
| `POST` | `/api/v1/allocations` | 振り分けを作成（`status='draft'`） |
| `GET` | `/api/v1/allocations` | 一覧（`?period_from=&period_to=&status=&limit=&cursor=`） |
| `GET` | `/api/v1/allocations/{id}` | 取得（明細込み） |
| `PATCH` | `/api/v1/allocations/{id}` | メモ・調整モードの更新（`If-Match`必須） |
| `PATCH` | `/api/v1/allocations/{id}/items/{item_id}` | **手動調整**（`If-Match`必須。全明細を返す） |
| `POST` | `/api/v1/allocations/{id}/items/{item_id}/lock` | ロック / 解除 |
| `POST` | `/api/v1/allocations/{id}/reset` | 自動計算値へリセット |
| `POST` | `/api/v1/allocations/{id}/confirm` | 確定（差額があれば`acknowledge_difference`必須） |
| `DELETE` | `/api/v1/allocations/{id}` | 削除 |
| `GET` | `/api/v1/allocations/{id}/adjustments` | 調整履歴 |

### APIキー管理 / レポート（任意機能）

| メソッド | パス | 概要 |
| --- | --- | --- |
| `GET` | `/api/v1/api-keys` | 一覧（平文キーは返さない） |
| `POST` | `/api/v1/api-keys` | 発行（**平文キーを一度だけ返す**） |
| `POST` | `/api/v1/api-keys/{id}/rotate` | ローテーション（新キーを発行し旧キーを失効） |
| `DELETE` | `/api/v1/api-keys/{id}` | 失効 |
| `GET` | `/api/v1/reports/monthly` | 月次集計（`?from=&to=`） |
| `GET` | `/api/v1/reports/comparison` | 前月比較（`?period=&compare_to=`） |
| `GET` | `/api/v1/budgets` | 予算一覧（`?period=`） |
| `PUT` | `/api/v1/budgets` | 予算の一括設定 |

---

## 5.8 横断的関心事

### エラー応答

内部APIの形式（公開APIはRFC 9457を用いる。[06](./06-public-api-design.md) 参照）:

```json
{
  "error": {
    "code": "validation_error",
    "message": "割合の合計が100%ではありません",
    "details": [
      { "field": "items[2].ratio_bp", "message": "合計が10000bpになるようにしてください" }
    ],
    "request_id": "0190f3c2-1a2b-7c3d-8e4f-5a6b7c8d9e0f"
  }
}
```

主なエラーコード: `validation_error`(422) / `unauthorized`(401) / `token_expired`(401) /
`forbidden`(403) / `not_found`(404) / `conflict`(409) / `rate_limited`(429) / `internal_error`(500)

### ロギングと可観測性

- 全リクエストに`X-Request-Id`（UUIDv7）を付与し、レスポンスヘッダとログに出力する。
- ログはJSON構造化。共通フィールド: `timestamp` / `level` / `request_id` / `user_id` /
  `api_key_id` / `method` / `route` / `status` / `latency_ms`。
- **金額そのものをログに出力しない**（財務データの二次流出を避ける）。エラー調査には`request_id`を用いる。
- メトリクス: リクエスト数・レイテンシ分布・エラー率・レート制限ヒット数・DB接続プール使用率。
- ヘルスチェック: `GET /healthz`（プロセス生存）、`GET /readyz`（DB / Redis疎通）。

### 設定管理

- 全設定は環境変数で注入する（Pydantic Settings）。設定ファイルに秘密情報を置かない。
- 起動時に必須の環境変数が揃っていることを検証し、欠落があれば即座に異常終了する
  （設定不備のまま起動して認証が無効化される事故を防ぐ）。

主な環境変数:

```
DATABASE_URL / REDIS_URL
JWT_SECRET_KEY / JWT_ACCESS_TOKEN_TTL_SECONDS
ARGON2_MEMORY_COST / ARGON2_TIME_COST / ARGON2_PARALLELISM
REFRESH_TOKEN_TTL_DAYS / REFRESH_TOKEN_ABSOLUTE_TTL_DAYS
MAIL_PROVIDER_API_KEY / MAIL_FROM_ADDRESS
FRONTEND_ORIGIN / PUBLIC_API_BASE_URL
PUBLIC_API_DEFAULT_RATE_LIMIT_PER_MIN / PUBLIC_API_DEFAULT_RATE_LIMIT_PER_DAY
```

### デプロイ

- バックエンドとフロントエンドをそれぞれコンテナ化する。
- リバースプロキシでTLSを終端し、HTTP→HTTPSリダイレクトとHSTSを付与する。
- マイグレーションはデプロイ前の独立したステップで実行する（アプリ起動時に自動実行しない）。
- スキーマ変更は後方互換を保つ2段階方式（列追加 → コード切替 → 旧列削除）で行い、
  ロールバック時にデータが壊れないようにする。

### テスト戦略

| 種別 | 対象 | 方法 |
| --- | --- | --- |
| 単体 | `allocation_engine` / `adjustment_engine` | 純関数のため高速に網羅。境界値（0円、1円、割合0%、100%、カテゴリー1件、50件）を必ず含める |
| プロパティベース | 配分計算 | Hypothesisで「任意の給料額と任意の割合構成に対して、配分合計 = 給料額」を検証する |
| 結合 | API + 実DB | Testcontainersで起動したPostgreSQLに対して実行。楽観的ロックの409、認可（他ユーザーのデータに404を返す）を必ず検証 |
| 契約 | 公開API | OpenAPI仕様に対するレスポンス検証。仕様変更の検知にスキーマの差分チェックをCIに組み込む |
| E2E | 4画面 + マルチデバイス | Playwright。2つのブラウザコンテキストで同一アカウントにログインし、同期と競合を検証（フェーズ4） |
