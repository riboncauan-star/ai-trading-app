# 家計簿 自動振り分けアプリ — バックエンド（フェーズ1: 認証・API基盤）

給料を入力すると設定済みカテゴリーへ自動で%配分する家計簿アプリの、内部向け API とデータベース基盤。
このフェーズでは認証（メール/パスワード）、マルチデバイス同期を支えるセッション管理、
および後続フェーズが乗るデータモデルまでを実装している。

ルート直下の Streamlit アプリ（`app.py`）とは独立したプロジェクトで、
Python パッケージ名の衝突を避けるためこの `backend/` ディレクトリに配置している。

## 技術スタック

| 領域 | 採用 |
| --- | --- |
| Web フレームワーク | FastAPI |
| ORM | SQLAlchemy 2.0（async） |
| マイグレーション | Alembic |
| DB | PostgreSQL（本番） / SQLite（テスト） |
| パスワードハッシュ | Argon2id（argon2-cffi） |
| トークン | JWT アクセストークン + 不透明リフレッシュトークン |

## セットアップ

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env   # JWT_SECRET_KEY と DATABASE_URL を必ず変更する
alembic upgrade head
uvicorn app.main:app --reload
```

API ドキュメント（Swagger UI）は `http://localhost:8000/docs`。

## テスト

```bash
cd backend
pytest
```

テストは共有インメモリ SQLite 上で動き、外部サービスに依存しない。

## エンドポイント（フェーズ1）

| メソッド | パス | 認証 | 説明 |
| --- | --- | --- | --- |
| GET | `/health` | 不要 | ヘルスチェック |
| POST | `/api/v1/auth/register` | 不要 | ユーザー登録（デフォルト振り分けルールも作成） |
| POST | `/api/v1/auth/login` | 不要 | ログイン |
| POST | `/api/v1/auth/refresh` | リフレッシュトークン | トークン更新（ローテーション） |
| POST | `/api/v1/auth/logout` | 必要 | ログアウト（`all_devices` で全端末） |
| POST | `/api/v1/auth/password/forgot` | 不要 | リセットトークン発行 |
| POST | `/api/v1/auth/password/reset` | 不要 | パスワード再設定 |
| POST | `/api/v1/auth/password/change` | 必要 | パスワード変更 |
| GET | `/api/v1/me` | 必要 | ログイン中ユーザー |
| GET | `/api/v1/me/sessions` | 必要 | ログイン中の端末一覧 |
| DELETE | `/api/v1/me/sessions/{id}` | 必要 | 指定端末のセッション失効 |
| GET | `/api/v1/rules/default` | 必要 | デフォルト振り分けルール |

## セキュリティ設計の要点

- パスワードは Argon2id でハッシュ化し、平文は保存もログ出力もしない。
  ハッシュパラメータを引き上げた場合、次回ログイン時に自動で再ハッシュする。
- リフレッシュトークンは不透明な乱数で、DB には SHA-256 ダイジェストのみを保存する。
- リフレッシュのたびにトークンをローテーションし、直前の 1 世代を照合用に保持する。
  失効済みトークンが再提示された場合は漏えいの兆候とみなし、当該ユーザーの全セッションを失効させる。
- アクセストークンはセッション ID を含み、ログアウト・パスワード変更で即座に無効化される
  （短命トークンの期限切れを待たない）。
- ログイン失敗の連続でアカウントを一時ロックする。失敗理由はメールアドレスの
  登録有無を推測できないよう共通のメッセージに統一している。
- パスワードリセットのレスポンスは、メールアドレスの登録有無にかかわらず同一。
- 全エンドポイントがユーザー境界（`user_id` スコープ）を強制する。

## 未確定事項・引き継ぎ

- Argon2id の各パラメータとトークン TTL は暫定値。本番相当環境でのベンチマーク後に確定する。
- メール送信基盤は未導入。`PasswordResetNotifier` は既定ではログ出力のみで、
  実際の送信実装に差し替える必要がある。
- レート制限は現状ログイン試行のロックアウトのみ。公開 API 向けの本格的な
  レート制限（Redis ベース）はフェーズ5で実装する。
- 公開 API（`/public/v1`）は未実装。`api_clients` / `api_keys` テーブルと
  APIキー生成ユーティリティのみ先行して用意してある。
