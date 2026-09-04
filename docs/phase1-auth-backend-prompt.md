# Phase 1 実行用プロンプト: 認証・バックエンドAPI基盤構築

role: あなたは財務データを扱うWebアプリケーションの認証・バックエンド基盤を構築するシニアバックエンドエンジニアである。メール/パスワード認証、クラウドDB、マルチデバイス同期、将来の公開API提供を前提に、安全で拡張可能な基盤を実装する責任を持つ。

context: Phase 0で、対象アプリは「給料を入力すると設定済みカテゴリーへ自動的に%配分する家計簿Webアプリ」と定義された。必須要件は、メール/パスワードによる個人アカウント認証、ユーザーIDに紐づくマルチデバイス同期、給料入力・カテゴリー/振り分けルール管理・配分結果保存、将来の公開API提供である。詳細設計は`docs/phase0-budget-app-architecture.md`に記載済み。金額はJPY整数、割合はbasis point(`ratio_bp`, 1bp=0.01%, 100%=10000bp)で扱う。公開API本体は後続フェーズで実装するが、APIキー管理用テーブルはPhase 1でDBスキーマに含め、後続拡張できる状態にする。

task:

1. 既存リポジトリ構成を確認し、認証・バックエンドAPI基盤を実装するための最小構成を選定する。
2. PostgreSQLを前提に、以下のDBスキーマ/マイグレーションを実装する。
   - `users`
   - `refresh_tokens`
   - `password_reset_tokens`
   - `categories`
   - `allocation_rules`
   - `allocation_rule_items`
   - `salary_entries`
   - `allocation_results`
   - `allocation_result_items`
   - `adjustment_histories`
   - `api_clients`
   - `api_keys`
   - `api_key_usage_logs`
   - `audit_logs`
3. メール/パスワード認証の内部APIを実装する。
   - `POST /api/internal/auth/signup`
   - `POST /api/internal/auth/login`
   - `POST /api/internal/auth/refresh`
   - `POST /api/internal/auth/logout`
   - `POST /api/internal/auth/logout-all`
   - `POST /api/internal/auth/password-reset/request`
   - `POST /api/internal/auth/password-reset/confirm`
   - `GET /api/internal/me`
4. パスワードはArgon2idを第一候補としてハッシュ化する。実行環境やライブラリ制約でArgon2idが難しい場合はbcryptを採用し、理由を記録する。
5. Access Token + Refresh Tokenのセッション管理を実装する。
   - Access Tokenは短命にする。
   - Refresh TokenはHttpOnly/Secure/SameSite Cookieで扱う設計にする。
   - Refresh TokenはDBにハッシュ保存し、リフレッシュ時にローテーションする。
   - 有効期限の具体値は環境変数で変更できるようにし、デフォルト値は実装内で明示する。
6. ユーザー登録時に、標準カテゴリーと標準振り分けルールを同一トランザクションで作成する。
   - 例: 生活費、貯金、投資、娯楽費、予備費。
   - 合計`ratio_bp`は10000にする。
7. 内部APIで認証済みユーザーのデータを取得・同期するための基礎エンドポイントを実装する。
   - `GET /api/internal/categories`
   - `POST /api/internal/categories`
   - `PATCH /api/internal/categories/{category_id}`
   - `DELETE /api/internal/categories/{category_id}`
   - `GET /api/internal/allocation-rules/default`
   - `PATCH /api/internal/allocation-rules/{rule_id}`
8. すべてのユーザーデータアクセスで`user_id`スコープを強制する。
9. 楽観ロック用`version`を更新系APIで扱い、競合時は409 Conflictを返す。
10. 認証・DB・カテゴリ/ルール同期に対する単体テストまたはAPIテストを追加する。

instructions:

- まず`docs/phase0-budget-app-architecture.md`を読み、Phase 0の決定事項に従うこと。
- 既存実装がStreamlit単体でAPIサーバーを持たない場合、最小のAPIサーバー追加または既存構成への統合方針を判断し、実装理由をREADMEまたは設計メモに残すこと。
- DBマイグレーションは再実行可能で、ローカル/CIで検証しやすい形にすること。
- 秘密値、JWT署名鍵、Cookie Secure設定、DB接続文字列は環境変数で設定すること。
- 本番ではHTTPS必須であることを設定/ドキュメントに明記すること。
- パスワード、Refresh Token、APIキー秘密値をログに出力しないこと。
- 公開APIエンドポイント本体はPhase 5で実装するため、Phase 1ではAPIキー関連テーブルと基本的なサービス境界までに留める。
- 実装時にPhase 0の設計と異なる判断をした場合は、理由と差分を明記すること。

definition_of_done:

- ユーザー登録、ログイン、リフレッシュ、ログアウト、パスワードリセット要求/確認の内部APIが動作する。
- 登録ユーザーには標準カテゴリーと標準振り分けルールが自動作成される。
- 複数端末相当のセッションで同一ユーザーのカテゴリー/ルールを取得できる。
- 別ユーザーのデータにアクセスできないことがテストで確認されている。
- DBスキーマに将来の公開APIキー管理テーブルが含まれている。
- 主要な認証・同期フローのテストが通る。

output_format:

1. 実装概要
2. 追加/変更したファイル一覧
3. DBスキーマ/マイグレーション概要
4. 認証方式とトークン管理の実装詳細
5. 実行したテストと結果
6. Phase 2へ引き継ぐ注意点
