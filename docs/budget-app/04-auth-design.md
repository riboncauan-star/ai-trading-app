# 4. 認証設計（メール / パスワード方式）

給料自動振り分け家計簿アプリ / フェーズ0成果物

個人の財務データを扱うため、認証は本アプリで最もリスクの高い領域である。
本書は方式と根拠を確定させ、実装フェーズ（フェーズ1）が判断に迷わない粒度で記述する。

---

## 4.1 方式サマリ

| 項目 | 決定 |
| --- | --- |
| 識別子 | メールアドレス（`CITEXT`、小文字正規化） |
| 認証情報 | パスワード（ユーザー入力） |
| パスワードハッシュ | **Argon2id**（フォールバック: bcrypt cost 12） |
| セッション方式 | 短命アクセストークン（JWT） + 不透明リフレッシュトークン |
| アクセストークン | JWT（HS256）、有効期限 **15分**、メモリ保持 |
| リフレッシュトークン | 256bit乱数、有効期限 **30日**、HttpOnly Cookie、**ローテーションあり** |
| リフレッシュトークン絶対期限 | 系列（family）の初回発行から **90日** |
| 再利用検知 | あり（使用済みトークンの再提示で系列全体を失効） |
| メール確認 | 必須（トークン有効期限24時間） |
| パスワードリセット | 必須（トークン有効期限30分、単回使用） |
| 多要素認証 | 初回リリースではスコープ外（設計上の拡張余地のみ確保） |
| ソーシャルログイン | スコープ外 |

---

## 4.2 パスワードポリシー

### 4.2.1 入力要件

| 項目 | 決定 | 根拠 |
| --- | --- | --- |
| 最小長 | 10文字 | NIST SP 800-63B は8文字以上を要求。財務データを扱うため10文字に強化 |
| 最大長 | 128文字 | パスフレーズを許容しつつ、ハッシュ計算のDoSを防ぐ上限 |
| 文字種の強制 | **課さない** | 記号や数字の強制は覚えにくく予測可能なパターン（`Password1!`）を誘発する。長さと流出チェックで担保する |
| 正規化 | Unicode NFKC、前後の空白を除去（内部の空白は保持） | 端末による入力差異の吸収 |
| 禁止パスワード | 流出パスワードリスト（Have I Been Pwned の k-Anonymity APIまたはローカルの上位10万件リスト）に一致するものを拒否 | 使い回しによる侵害を防ぐ |
| メールアドレス類似の禁止 | メールアドレスのローカル部と一致するパスワードを拒否 | 推測容易性の排除 |
| 定期変更の強制 | **行わない** | NIST SP 800-63B は定期変更の強制を非推奨としている |
| 強度表示 | zxcvbn 系ライブラリでスコアを表示（拒否はしない） | 利用者の判断を助ける |

**流出チェックの実装方針**: Have I Been Pwned の Range API（パスワードのSHA-1先頭5文字のみを送信する
k-Anonymityモデル）を用いる。外部通信が失敗した場合は**チェックをスキップして登録を継続**する
（可用性を優先）。オフライン運用が必要な場合はローカルのブルームフィルタに切り替える。

### 4.2.2 パスワード保存方式

**採用アルゴリズム: Argon2id**

| 観点 | 内容 |
| --- | --- |
| 選定理由 | Password Hashing Competition の優勝方式であり、OWASPの第一推奨。GPU/ASICによる並列総当たりに対しメモリハードで耐性がある。Argon2i（サイドチャネル耐性）とArgon2d（GPU耐性）の双方の特性を併せ持つ`id`版を選ぶ |
| ライブラリ | `argon2-cffi`（Pythonの事実上の標準実装） |
| ソルト | ライブラリが生成する16バイトのランダム値（ハッシュ文字列に内包） |
| 保存形式 | PHC文字列形式をそのまま`users.password_hash`に保存（例: `$argon2id$v=19$m=19456,t=2,p=1$<salt>$<hash>`）。アルゴリズムとパラメータが値に内包されるため、将来のパラメータ変更と共存できる |
| ペッパー | 初回リリースでは**使用しない**。鍵管理（KMS等）の運用が伴わない状態で導入すると、鍵紛失時に全ユーザーがログイン不能になるリスクの方が大きいため。将来KMSを導入する際に再検討する |
| フォールバック | Argon2idが利用できない環境（依存の都合等）に備え、bcrypt（cost 12、72バイト超過対策として事前にSHA-256でダイジェスト化）を代替として設計上許容する。`users.password_algo`列で識別する |

**パラメータ（メモリコスト・時間コスト・並列度）**

フェーズ0では**具体値を確定しない**。理由は、適切な値が実行環境のCPU/メモリに依存し、
机上で決めると過剰（応答遅延）または過少（強度不足）になるため。

- **出発点**: OWASPが推奨するベースラインの一つである `m=19456 KiB (19MiB), t=2, p=1` を初期値とする。
- **確定手順（フェーズ1で実施）**: 本番相当のインスタンス上でハッシュ1回あたりの所要時間を実測し、
  **250ms以内**に収まる範囲で最もメモリコストが大きい設定を採用する。
  併せて、想定同時ログイン数 × メモリコストがインスタンスのメモリを圧迫しないことを確認する。
- パラメータは設定ファイル（環境変数）で外部化し、コード変更なしに変更できるようにする。

**パラメータ更新時の再ハッシュ**

ログイン成功時に、保存されているハッシュのパラメータが現行設定より弱い場合、
その場で平文パスワードから新パラメータでハッシュし直して更新する
（`argon2-cffi` の `check_needs_rehash` を使用）。これによりユーザー操作なしに段階的な強化ができる。

### 4.2.3 パスワード検証時の共通ルール

- パスワード比較は必ずライブラリの検証関数を用い、文字列の`==`比較を行わない。
- 存在しないメールアドレスに対するログイン試行でも、**ダミーのハッシュ検証を実行**して
  応答時間を揃える（ユーザー列挙のタイミング攻撃対策）。
- 認証失敗の応答は、原因（メール未登録 / パスワード相違）を区別しない統一メッセージとする。

---

## 4.3 トークン管理

### 4.3.1 全体像

```mermaid
flowchart LR
    L[ログイン成功] --> AT[アクセストークン<br/>JWT / 15分<br/>メモリ保持]
    L --> RT[リフレッシュトークン<br/>不透明 / 30日<br/>HttpOnly Cookie]
    AT -- 期限切れ --> RF[POST /auth/refresh]
    RT --> RF
    RF --> AT2[新アクセストークン]
    RF --> RT2[新リフレッシュトークン<br/>旧トークンは rotated 済みに]
    RT2 -. 旧トークンが再提示された .-> RD[系列全体を失効<br/>reuse_detected]
```

### 4.3.2 アクセストークン

| 項目 | 決定 |
| --- | --- |
| 形式 | JWT |
| 署名アルゴリズム | HS256（単一サービス構成のため対称鍵で十分）。将来サービスを分割する場合はRS256へ移行 |
| 有効期限 | **15分** |
| 保存場所 | ブラウザのメモリ（JavaScript変数）。`localStorage` / `sessionStorage` には保存しない（XSSでの持ち出し防止） |
| 失効 | 短命であるため個別の失効リストは持たない。即時失効が必要な場合はリフレッシュトークンを失効させ、最大15分で全アクセスが止まる |
| 鍵ローテーション | `kid`ヘッダで鍵IDを識別し、旧鍵を検証専用として一定期間併存させる |

**クレーム構成**

| クレーム | 内容 |
| --- | --- |
| `iss` | `https://<アプリのドメイン>` |
| `aud` | `internal-api` |
| `sub` | `users.id`（UUID） |
| `sid` | セッションID（`refresh_tokens.family_id`）。セッション一覧との対応付けに使用 |
| `iat` / `exp` | 発行時刻 / 有効期限（15分後） |
| `jti` | トークン固有ID |
| `pwd_at` | `users.password_changed_at` のUNIX秒。この値がDBの現在値より古ければ無効と判定する |
| `typ` | `access` |

`email` や `display_name` などの個人情報はクレームに含めない（トークンはBase64で誰でも読めるため）。

### 4.3.3 リフレッシュトークン

| 項目 | 決定 |
| --- | --- |
| 形式 | **不透明トークン**（JWTではない）。`secrets.token_urlsafe(32)` による256bitの乱数 |
| JWTを使わない理由 | 「サーバー側で確実に失効させられること」が必須要件であり、状態をDBに持つ不透明トークンが適する |
| 保存（サーバー） | SHA-256ハッシュを`refresh_tokens.token_hash`に保存。平文は保存しない。高エントロピーの乱数であるため、パスワードと異なり低速ハッシュは不要（総当たり不可能） |
| 保存（クライアント） | Cookie。属性は下表 |
| 有効期限 | 発行から **30日**。ローテーションのたびにスライド更新 |
| 絶対期限 | 系列の初回発行から **90日**。これを超えると再ログインが必要 |
| ローテーション | リフレッシュのたびに新トークンを発行し、旧トークンを`rotated_at`付きで無効化する |
| 再利用検知 | `rotated_at` が設定済みのトークンが再提示された場合、同一`family_id`の全トークンを`reuse_detected`で失効させ、監査ログに記録する |

**Cookie属性**

| 属性 | 値 | 理由 |
| --- | --- | --- |
| 名前 | `__Host-refresh_token` | `__Host-` 接頭辞によりサブドメインからの上書きを防ぐ |
| `HttpOnly` | あり | JavaScriptから読めなくし、XSSでの持ち出しを防ぐ |
| `Secure` | あり | HTTPS接続でのみ送信 |
| `SameSite` | `Lax` | CSRF耐性を確保しつつ、通常のリンク遷移を阻害しない |
| `Path` | `/api/v1/auth` | 認証系エンドポイント以外には送信させない |
| `Max-Age` | 2,592,000（30日） | 有効期限と一致させる |

### 4.3.4 マルチデバイスとセッション管理

- **1端末 = 1つの`family_id`**。端末ごとに独立した系列を持ち、片方のログアウトが他方に影響しない（F-704）。
- 設定画面でセッション一覧を表示する（F-707）。表示項目は端末ラベル（User-Agentから推定）、
  最終使用日時、最終使用IPの国・地域、現在のセッションかどうか。
- 個別ログアウト（該当`family_id`を失効）と全端末ログアウト（ユーザーの全系列を失効）を提供する。
- **パスワード変更時は、操作した端末を除く全セッションを失効させる**。
  併せて`users.password_changed_at`を更新し、発行済みアクセストークンも`pwd_at`クレームの照合で無効化する。

### 4.3.5 CSRF対策

リフレッシュトークンをCookieで送るため、Cookieが自動送信されるエンドポイントにはCSRF対策が必要。

- 方式: **Double Submit Cookie**。ログイン時にランダムなCSRFトークンを
  `csrf_token` Cookie（HttpOnlyでない、`SameSite=Lax`、`Secure`）としてセットする。
- クライアントは状態変更リクエストに`X-CSRF-Token`ヘッダで同じ値を付与し、
  サーバーはCookieの値とヘッダの値を定数時間比較する。
- 対象は `POST /api/v1/auth/refresh` と `POST /api/v1/auth/logout*`（Cookieのみで成立し得る操作）。
  その他の内部APIは`Authorization`ヘッダ必須のため、Cookieだけでは実行できず本質的にCSRF耐性がある。
- `Origin` / `Referer` ヘッダの検証も併用する。
- **公開API（`/public/v1`）はCookieを一切使用しないため、CSRF対策の対象外**。

---

## 4.4 認証フロー詳細

### 4.4.1 新規登録とメール確認

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant A as APIサーバー
    participant D as PostgreSQL
    participant M as メール配信

    U->>A: POST /api/v1/auth/signup {email, password, display_name?}
    A->>A: メール形式検証 / パスワードポリシー検証 / 流出チェック
    A->>D: SELECT users WHERE email = :email
    alt 既に登録済み
        A->>M: 「登録済みです。ログインまたは再設定をご利用ください」メール送信
        A-->>U: 201 Created（登録済みかどうかを応答で区別しない）
    else 新規
        A->>A: Argon2idでハッシュ化
        A->>D: BEGIN
        A->>D: INSERT users（status='pending_verification'）
        A->>D: INSERT categories（初期6件）
        A->>D: INSERT allocation_rules（デフォルトルール）+ rule_items
        A->>D: INSERT email_verification_tokens（有効期限24時間）
        A->>D: INSERT audit_logs（user.signup）
        A->>D: COMMIT
        A->>M: 確認メール送信（トークン付きURL）
        A-->>U: 201 Created
    end

    U->>A: POST /api/v1/auth/verify-email {token}
    A->>D: SHA-256照合 / 期限・使用済みを確認
    A->>D: UPDATE users SET status='active', email_verified_at=now()
    A->>D: UPDATE email_verification_tokens SET used_at=now()
    A-->>U: 200 OK（続けてログイン画面へ）
```

**設計上の要点**

- **ユーザー列挙の防止**: 既存メールでの登録要求でも成功応答（201）を返し、
  代わりに「既に登録されています」という内容のメールを本人宛に送る。
- **初期データの同時作成**: 登録と同じトランザクションで初期カテゴリー6件とデフォルトルールを作成する（F-507）。
  これにより新規ユーザーは初回ログイン直後から給料入力を実行できる。
- 未確認状態（`pending_verification`）でもログインは可能とし、
  データ作成系APIのみ403で制限する。これによりメールが届かない場合の離脱を減らしつつ、
  未確認アドレスでのデータ蓄積を防ぐ。

### 4.4.2 ログイン

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant A as APIサーバー
    participant R as Redis
    participant D as PostgreSQL

    U->>A: POST /api/v1/auth/login {email, password}
    A->>R: レート制限確認（IP単位 / メールアドレス単位）
    alt 上限超過
        A-->>U: 429 + Retry-After
    else
        A->>D: SELECT users WHERE email = :email
        alt ユーザーなし
            A->>A: ダミーハッシュを検証（応答時間を揃える）
            A-->>U: 401（統一メッセージ）
        else locked_until > now()
            A-->>U: 423 Locked（解除予定時刻を提示）
        else
            A->>A: Argon2id 検証
            alt 不一致
                A->>D: failed_login_count += 1（閾値超過で locked_until を設定）
                A->>D: INSERT audit_logs（auth.login_failed）
                A-->>U: 401（統一メッセージ）
            else 一致
                A->>A: 必要ならパラメータ更新のため再ハッシュ
                A->>D: failed_login_count=0 / last_login_at=now()
                A->>D: INSERT refresh_tokens（新しい family_id）
                A->>D: INSERT audit_logs（auth.login_succeeded）
                A-->>U: 200 {access_token, expires_in:900, user}<br/>Set-Cookie: __Host-refresh_token / csrf_token
            end
        end
    end
```

### 4.4.3 トークンのリフレッシュ

```mermaid
sequenceDiagram
    autonumber
    participant B as ブラウザ
    participant A as APIサーバー
    participant D as PostgreSQL

    B->>A: POST /api/v1/auth/refresh<br/>Cookie: __Host-refresh_token / X-CSRF-Token
    A->>A: CSRFトークン照合
    A->>D: SELECT refresh_tokens WHERE token_hash = sha256(提示値)
    alt 該当なし / 期限切れ / revoked
        A-->>B: 401（Cookieを削除させる）
    else rotated_at IS NOT NULL（使用済みの再提示）
        A->>D: UPDATE 同一 family_id の全件 SET revoked_at, reason='reuse_detected'
        A->>D: INSERT audit_logs（auth.token_reuse_detected）
        A-->>B: 401（全端末で再ログインが必要になる）
    else 有効
        A->>A: users.password_changed_at と発行時刻を照合
        A->>D: BEGIN
        A->>D: INSERT refresh_tokens（同一 family_id / parent_id=旧ID）
        A->>D: UPDATE 旧トークン SET rotated_at = now()
        A->>D: COMMIT
        A-->>B: 200 {access_token} + Set-Cookie: 新リフレッシュトークン
    end
```

**同時リフレッシュの猶予**: モバイル回線での再送などで同一トークンが二重送信されると、
正当な利用者が再利用検知で締め出される可能性がある。これを避けるため、
`rotated_at` から **10秒以内**の再提示に限り、既に発行済みの後継トークンを再返却して許容する
（10秒を超える再提示は攻撃とみなす）。

### 4.4.4 パスワードリセット

```mermaid
sequenceDiagram
    autonumber
    participant U as ユーザー
    participant A as APIサーバー
    participant D as PostgreSQL
    participant M as メール配信

    U->>A: POST /api/v1/auth/password/forgot {email}
    A->>D: SELECT users WHERE email = :email
    A->>D: UPDATE password_reset_tokens SET used_at=now() （同一ユーザーの未使用分を無効化）
    opt ユーザーが存在する場合のみ
        A->>D: INSERT password_reset_tokens（有効期限30分）
        A->>M: 再設定リンクを送信
    end
    A-->>U: 202 Accepted（存在有無にかかわらず同一応答）

    U->>A: POST /api/v1/auth/password/reset {token, new_password}
    A->>D: SHA-256照合 / 期限・使用済みを確認
    A->>A: パスワードポリシー検証 / 流出チェック
    A->>D: BEGIN
    A->>D: UPDATE users SET password_hash, password_changed_at=now()
    A->>D: UPDATE password_reset_tokens SET used_at=now()
    A->>D: UPDATE refresh_tokens SET revoked_at, reason='password_changed'（全端末）
    A->>D: INSERT audit_logs（password.reset_completed）
    A->>D: COMMIT
    A->>M: 「パスワードが変更されました」通知メール
    A-->>U: 200 OK（ログイン画面へ）
```

**要点**

- リセットトークンは**32バイトの乱数**をURLセーフBase64で表現し、SHA-256ハッシュのみを保存する。
- 有効期限は**30分**、**単回使用**。新規発行時に旧トークンを全て無効化する。
- リセット完了時は**全端末のセッションを失効**させる（アカウント奪取後の居座りを防ぐ）。
- 完了通知メールを必ず送る（本人が意図しない変更に気付けるようにする）。
- リセット要求はメールアドレス単位・IP単位でレート制限する。

### 4.4.5 パスワード変更（ログイン中）

- 現行パスワードの再入力を必須とする。
- 成功時、**操作中の端末のセッションのみ残し**、他の全セッションを失効させる。
- `users.password_changed_at`を更新し、発行済みアクセストークンを`pwd_at`クレームで無効化する。
- 完了通知メールを送信する。

---

## 4.5 ブルートフォース対策とレート制限

| 対象 | 制限 | 超過時の挙動 |
| --- | --- | --- |
| ログイン（メールアドレス単位） | 15分あたり 5回失敗 | 該当アカウントを15分ロック（`locked_until`）。以降は失敗のたびにロック時間を倍増（上限24時間） |
| ログイン（IP単位） | 15分あたり 20回失敗 | 429 + `Retry-After` |
| 新規登録（IP単位） | 1時間あたり 5回 | 429 |
| パスワードリセット要求（メールアドレス単位） | 1時間あたり 3回 | 202を返しつつメール送信を抑止 |
| パスワードリセット要求（IP単位） | 1時間あたり 10回 | 429 |
| メール確認の再送 | 1時間あたり 3回 | 429 |
| トークンリフレッシュ（IP単位） | 1分あたり 30回 | 429 |

- カウンタはRedisに保持する（キー例: `rl:login:email:<sha256(email)>`）。
  メールアドレスを平文でキーにしない。
- ロック中でも正しいパスワードでの認証は成功させず、`423 Locked`と解除予定時刻を返す。
- 成功ログインでカウンタをリセットする。
- 短時間に大量の失敗が発生した場合は監査ログとアラートに記録する。

---

## 4.6 セキュリティ横断事項

| 項目 | 方針 |
| --- | --- |
| 通信 | HTTPS必須。HTTPは301でHTTPSへ。`Strict-Transport-Security: max-age=31536000; includeSubDomains` |
| セキュリティヘッダ | `Content-Security-Policy`（`default-src 'self'`基調、インラインスクリプト禁止）、`X-Content-Type-Options: nosniff`、`Referrer-Policy: strict-origin-when-cross-origin`、`X-Frame-Options: DENY`、`Permissions-Policy`で不要な機能を無効化 |
| CORS | 内部APIは自社フロントエンドのオリジンのみ許可（`credentials: true`）。公開APIはCookieを使わないため`Access-Control-Allow-Origin: *`を許容し、`credentials`は許可しない |
| ログ | パスワード、トークン、APIキー、Cookieヘッダをログに出力しない。ログ出力前にマスキング処理を挟む |
| エラー応答 | 内部の例外詳細やスタックトレースをクライアントに返さない。相関のために`X-Request-Id`のみ返す |
| メール本文 | トークンURL以外の秘匿情報を含めない。リンクの有効期限を明記する |
| タイミング攻撃 | ユーザー存在判定・トークン照合はいずれも定数時間比較またはダミー処理で応答時間を平準化する |
| 依存関係 | CIで脆弱性スキャンを実行し、既知の重大脆弱性があるバージョンをブロックする |

---

## 4.7 認証関連APIエンドポイント一覧

すべて内部API（`/api/v1`）。詳細なスキーマはフェーズ1でOpenAPIとして定義する。

| メソッド | パス | 認証 | 概要 |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/signup` | 不要 | 新規登録。初期カテゴリーとデフォルトルールも作成 |
| `POST` | `/api/v1/auth/verify-email` | 不要 | メール確認トークンの検証 |
| `POST` | `/api/v1/auth/verify-email/resend` | 不要 | 確認メールの再送 |
| `POST` | `/api/v1/auth/login` | 不要 | ログイン。アクセストークンとCookieを発行 |
| `POST` | `/api/v1/auth/refresh` | Cookie + CSRF | トークンのローテーション |
| `POST` | `/api/v1/auth/logout` | 必要 | 現在の端末のセッションを失効 |
| `POST` | `/api/v1/auth/logout-all` | 必要 | 全端末のセッションを失効 |
| `POST` | `/api/v1/auth/password/forgot` | 不要 | リセットメールの送信要求 |
| `POST` | `/api/v1/auth/password/reset` | 不要（トークン） | 新パスワードの設定 |
| `PUT` | `/api/v1/auth/password` | 必要 | ログイン中のパスワード変更（現行パスワード必須） |
| `GET` | `/api/v1/auth/sessions` | 必要 | ログイン中の端末一覧 |
| `DELETE` | `/api/v1/auth/sessions/{session_id}` | 必要 | 指定端末のセッションを失効 |
| `GET` | `/api/v1/me` | 必要 | 自分のプロフィール取得 |
| `PATCH` | `/api/v1/me` | 必要 | 表示名・タイムゾーンの更新 |
| `DELETE` | `/api/v1/me` | 必要 | 退会（パスワード再入力必須） |

---

## 4.8 フェーズ1での確定事項（このドキュメントで意図的に確定しない項目）

1. **Argon2idの具体パラメータ値** — 4.2.2に記した手順で実測して確定する。
2. **メール配信サービスの選定と送信元ドメイン設定**（SPF / DKIM / DMARC）。
3. **JWT署名鍵の管理方法**（環境変数か、シークレット管理サービスか）とローテーション周期。
4. **流出パスワードチェックの実装形態**（外部API利用かローカルリスト同梱か）。
5. **未確認ユーザーに対する制限の最終仕様**（403とする対象APIの確定）。
