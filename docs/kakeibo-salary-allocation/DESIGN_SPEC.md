# 家計簿アプリ：給料自動振り分け機能 設計書

対象機能: 「給料を入力すると設定済みカテゴリーへ自動的に%配分する家計簿アプリ」のコア機能
本書のフェーズ: **設計フェーズのみ**（実装コードは含まない。次フェーズ「コア振り分けロジック実装」でそのまま着手できる粒度を目標とする）

---

## 0. 前提条件（未確定事項の明示）

以下は本セッション時点で未確定であり、本書では断定せず前提を明示したうえで設計する。

| # | 未確定事項 | 本書での扱い |
|---|---|---|
| P-1 | プラットフォーム（Web/PWA・ネイティブモバイル・デスクトップ等） | 「ローカル完結」を第一候補としつつ、Web(PWA)を主眼に置いて設計するが、永続化層を抽象化することでどのプラットフォームでも成立する構造とする（セクション4参照） |
| P-2 | データ永続化方式（ローカルストレージ／IndexedDB／バックエンドDB） | セクション4で3方式を比較し第一候補を提示するが、最終決定は次フェーズ以降に委ねる |
| P-3 | 円未満・多通貨対応 | 対象外。日本円(JPY)・円単位（整数）のみを扱う前提で設計する |
| P-4 | マルチユーザー／家族共有 | 対象外（単一ユーザー・単一端末を想定）。将来拡張候補として言及するに留める |
| P-5 | 給与明細API連携・OCR等の自動入力 | 対象外。ユーザーによる手取り額の手入力のみを扱う |

---

## セクション1: 要件定義書

### 1.1 スコープ（画面構成）

想定画面は以下4画面。

1. **給料入力画面**（Salary Input）
2. **振り分け設定画面**（Allocation Settings）
3. **結果画面**（Result）
4. **金額調整画面**（Amount Adjustment）

### 1.2 必須機能（優先順位付き）

優先順位は「ユーザー要求文中の①〜⑥の順」を実装検証順としても踏襲する。すべて必須（MUST）だが、①〜③が無いと最小限の価値提供ができず、④〜⑥が無いと実運用に耐えないため、①→⑥の順で積み上げる想定。

| 優先度 | ID | 機能名 | 概要 | 主な対象画面 | 受入基準（Acceptance Criteria） |
|---|---|---|---|---|---|
| 1 | MUST-1 | 手取り給料の入力 | ユーザーが手取り給料額（円）を入力し、フローの起点とする | ①給料入力画面 | 1円以上100,000,000円以下の整数のみ許可。0円・負値・非数値は入力エラーとし次へ進めない。対象年月（YYYY-MM）を選択でき既定値は当月 |
| 2 | MUST-2 | カテゴリーへの%自動振り分け | 設定済みカテゴリー×割合(%)に基づき入力給与額を自動計算し金額へ変換する | ①→③（内部計算） | Σ(各カテゴリーの丸め後金額) = 入力給与額 が常に厳密一致する（端数処理は1.4節 EC-02・付録A参照） |
| 3 | MUST-3 | 割合(%)と金額(円)の同時表示 | 結果画面の各カテゴリー行で割合と金額を常に同時表示する | ③結果画面／④金額調整画面 | 一覧の各行に「ratio（小数第1位まで）」と「amount（3桁区切り円）」が同時表示される。どちらか一方のみの表示状態は存在しない |
| 4 | MUST-4 | 手動調整＋モード選択 | 個別カテゴリーの金額を手入力で上書きでき、反映方法を「残額自動調整」「差額警告表示」の2モードから選択できる | ④金額調整画面 | モード切替スイッチが常時表示され、切替は即座に計算結果へ反映される。残額自動調整時は合計が常に給与額と一致。差額警告表示時は不一致額をバナー表示（確定は可能） |
| 5 | MUST-5 | カテゴリー／割合の自由編集・追加・削除 | カテゴリーの名称・割合(%)を追加／変更／削除できる | ②振り分け設定画面 | 追加時は既定ratio=0%で作成。削除時、残り1件を下回る削除は不可（削除ボタンdisabled）。名称重複・空文字は保存不可 |
| 6 | MUST-6 | 振り分けルールのデフォルト保持 | ②で保存した設定は永続化され、次回起動時に既定値として自動適用される | ②振り分け設定画面→(次回起動時)①給料入力画面 | アプリ再起動後も設定が復元され、新しい給与額に対して②を経由せず即座に③結果画面へ遷移できる |

### 1.3 任意機能（優先順位付き）

依存関係（月次履歴が無いと前月比較は成立しない）と実装独立性を踏まえた推奨順。

| 優先度 | ID | 機能名 | 概要 | 依存 |
|---|---|---|---|---|
| 1 | OPT-1 | 月次履歴保存 | ③で確定した結果を年月単位でスナップショット保存する | なし（基盤機能） |
| 2 | OPT-2 | 前月比較 | 直近確定履歴と当月結果をカテゴリー別に差分表示する | OPT-1 |
| 3 | OPT-3 | 予算対比 | カテゴリーごとに予算上限額を設定し、実績との差分・達成率を表示する | なし（独立） |
| 4 | OPT-4 | 円グラフ視覚化 | カテゴリー別配分を円グラフで表示する（Category.colorを利用） | なし（独立、UI強化） |

### 1.4 画面別データフロー（明文化）

#### ① 給料入力画面
- **入力**: 起動時に永続化済み `AllocationSettings` を読み込む（存在確認のみ、画面には非表示）。
- **ユーザー操作**: 手取り額（`amount`）を数値入力。対象年月（`targetMonth`、既定=当月）を選択。「次へ」をタップ。
- **処理**: `SalaryInput` オブジェクトを生成（この時点では未永続化・セッション上のみ）。
- **分岐と遷移**:
  - `AllocationSettings.categories` が0件、または `Σratio ≠ 100` の場合 → **②振り分け設定画面** へ遷移（`SalaryInput` をコンテキストとして渡す）。
  - 上記を満たす有効な設定が存在する場合 → その場で `AllocationResult` を計算し、**③結果画面** へ遷移（`SalaryInput` + `AllocationResult` を渡す）。
- **書き込み**: なし（`SalaryInput` は③で確定するまで永続化しない。ただし任意機能OPT-1有効時は③確定時に初めて書き込む）。

#### ② 振り分け設定画面
- **入力**: 既存の `AllocationSettings`（初回は既定プリセット5カテゴリー：生活費50%／貯金20%／投資10%／娯楽費10%／予備費10%）。①から遷移した場合は保留中の `SalaryInput` も併せて保持。
- **ユーザー操作**: カテゴリーの追加（名称・割合・任意で色/アイコン）、編集（名称変更、割合変更＝スライダーまたは数値入力、0.1%刻み）、削除（並び替えは任意）。画面上部に「合計: XX.X% / 100%」を常時表示。
- **バリデーション**: `Σratio = 100.0` かつ カテゴリー数 ≥ 1 を満たすまで「保存」ボタンはdisabled。
- **処理**: 保存操作で `AllocationSettings` を上書き永続化（`updatedAt` 更新）。これが MUST-6（デフォルト保持）の実体。
- **遷移**: 保留中の `SalaryInput` があれば `AllocationResult` を計算して**③結果画面**へ。無ければ呼び出し元（③からの「配分ルールを編集」等）へ戻る。
- **書き込み**: `AllocationSettings`（カテゴリー配列全体）を永続化。

#### ③ 結果画面
- **入力**: `SalaryInput` + `AllocationResult`（各カテゴリーの `ratio` と `amount` を含む）。
- **表示**: 各カテゴリー行に割合(%)と金額(円)を同時表示（MUST-3）。合計金額・給与額との一致確認。（任意: 円グラフ、前月比較、予算対比）
- **ユーザー操作と遷移**:
  - 「内訳を編集」→ **④金額調整画面**（`AllocationResult` を渡す）。
  - 「配分ルールを編集」→ **②振り分け設定画面**（`AllocationSettings` を渡す）。
  - 「確定する」→ `AllocationResult.status` を `CONFIRMED`（または警告付きなら `CONFIRMED_WITH_WARNING`）に更新。任意機能OPT-1が有効なら `MonthlyHistory` を書き込み、①へ戻り次回入力を待つ。
- **書き込み**: 「確定する」操作時のみ。`SalaryInput`／`AllocationResult` を永続化（履歴機能を使わない場合は直近1件のみ保持でも可）。

#### ④ 金額調整画面
- **入力**: 現在の `AllocationResult`（`items`）、給与総額、調整モード（既定値は `AllocationSettings.defaultAdjustmentMode`）。
- **ユーザー操作**: モード切替スイッチ（残額自動調整 ⇔ 差額警告表示）。各カテゴリー行の金額（または割合）をインライン編集。「リセット」で②の比率から再計算した初期値へ戻す。
- **処理（モード別）**:
  - **残額自動調整**: 編集対象カテゴリー以外へ、現在の比率重みに応じて差分を比例按分（floor後、最大剰余方式で端数配分）。合計は常に給与額と一致するよう維持（アルゴリズム詳細は付録A）。
  - **差額警告表示**: 編集対象カテゴリーの金額のみ更新し、他は変更しない。`discrepancy = 給与額 − Σamount` を算出し非0であれば警告バナーを表示（確定はブロックしない）。
- **確定**: 「確定」操作で `AllocationResultItem` を更新し③へ戻る。その際「この調整を今後のデフォルト配分比率にも反映しますか？」を確認し、Yesなら `AllocationSettings.categories[].ratio` を `amount / salary * 100` から再計算・正規化して保存する（差額分は最大比率カテゴリーで吸収し `Σratio=100.0` を保証）。
- **書き込み**: セッション内の `AllocationResult`（③へ戻る際に確定書き込み）。デフォルト反映を選んだ場合のみ `AllocationSettings` も更新。

### 1.5 非機能要件・リスク

- **データ消失リスク**: 「ローカル完結」を採る場合、ブラウザキャッシュ削除やアプリアンインストールで `AllocationSettings`／履歴が失われ得る。対策として将来的にJSONエクスポート／インポート機能の追加を推奨（本フェーズのスコープ外、設計メモとして記録）。
- **入力の即時性**: 給与入力から結果表示までの計算はクライアントローカルで完結し、通信待ちを発生させない（体感速度要件）。
- **金額の正確性**: 丸め誤差により1円単位の齟齬を生じさせない（MUST-2の受入基準、付録A参照）。

### 1.6 エッジケース一覧と対処方針

| ID | エッジケース | 発生条件 | 対処方針 | 影響エンティティ |
|---|---|---|---|---|
| EC-01 | 割合合計 ≠ 100% | ②でカテゴリー追加/編集/削除後、`Σratio` が100からずれる | 画面上部に合計値をリアルタイム表示（100超過/未満で色分け）。「保存」ボタンをdisabled化し理由をツールチップ表示。実装推奨: 「残りを自動計算」ボタンで不足/超過分を指定カテゴリー（例: 最後に編集した行）へ自動吸収 | Category, AllocationSettings |
| EC-02 | 端数処理（円未満の剰余円） | `salary × ratio / 100` が整数にならない | **最大剰余方式（Largest Remainder Method）**を採用: 全カテゴリーをfloorした上で、端数（小数部）が大きい順に1円ずつ配分し `Σamount = salary` を厳密に保証。同点は `sortOrder` 昇順で優先（付録A参照） | AllocationResultItem |
| EC-03 | カテゴリー0件 | 初回起動（未設定）／既存カテゴリーを全削除しようとした場合 | 初回はプリセット5カテゴリー（生活費/貯金/投資/娯楽費/予備費、合計100%）を自動投入し実質0件を回避。既存カテゴリーが1件のみの場合は削除ボタンをdisabled化し「最低1カテゴリーが必要です」と表示 | AllocationSettings, Category |
| EC-04 | 手動調整時の丸め誤差 | ④で残額自動調整モードにより他カテゴリーへ比例按分する際の端数 | EC-02と同一の最大剰余方式を、按分対象の残額プール（`salary − 編集後金額`）に対して再適用する | AllocationResultItem |
| EC-05 | 残額自動調整で他カテゴリーが0円未満になり得る | 編集対象カテゴリーへ給与のほぼ全額を投入した場合 | 各カテゴリーの金額を0円で下限クランプ。それでも按分しきれない差額が残る場合は自動的にdiscrepancyとして扱い、警告バナーを表示（残額自動調整モードでも解消不能な場合のフォールバック） | AllocationResultItem, AllocationResult |
| EC-06 | 差額警告表示のまま確定 | ④で差額が残ったまま「確定」を押下 | 確定は許可するが `AllocationResult.status = CONFIRMED_WITH_WARNING` として記録し、③結果画面にも警告インジケータを残す（後から履歴で判別可能にする） | AllocationResult |
| EC-07 | 給与入力値が0円・負値・上限超過 | ①での入力値異常 | 数値入力欄で負符号を受け付けない実装＋バリデーションで `1 ≤ amount ≤ 100,000,000` を強制。範囲外はインラインエラーとし「次へ」をdisabled化 | SalaryInput |
| EC-08 | カテゴリー名の重複・空文字 | ②での名称編集/追加時 | 保存時に同一 `AllocationSettings` 内でtrim後の名称重複・空文字をチェックしエラー表示、保存不可 | Category |
| EC-09 | 保存済みデフォルト設定が破損／存在しない | 永続化データの読み込み失敗、スキーマ不整合 | 読み込み失敗時はプリセット5カテゴリーへフォールバックし、「初期設定を復元しました」の通知バナーを表示。`AppMeta.schemaVersion` によるマイグレーション判定を実装 | AllocationSettings, AppMeta |
| EC-10 | カテゴリーの割合を0%に設定 | ②であるカテゴリーのratioを意図的に0にする | 許可する（削除ではなく「一時的に配分ゼロ」として残す運用ニーズを想定）。結果画面には¥0として表示し、非表示にはしない | Category, AllocationResultItem |
| EC-11 | 循環小数となる割合（例: 1/3=33.33…%） | ratio入力は0.1%刻みのため正確な1/3等が表現不可 | 仕様として0.1%単位の近似値（例: 33.3%/33.3%/33.4%）を許容することを明記。実装推奨: 最後に編集されたカテゴリーへ端数(0.1%単位)を自動吸収し合計100%を維持するUI補助 | Category |
| EC-12 | 同一年月への月次履歴の再確定（任意機能） | 同じ `yearMonth` で複数回「確定する」を実行 | `yearMonth` を一意制約とし、既存レコードがある場合は「◯年◯月のデータは既に保存されています。上書きしますか？」の確認ダイアログを表示し、Yesで上書き保存 | MonthlyHistory |

---

## セクション2: データモデル定義

### 2.1 エンティティ関連図（概要）

```mermaid
erDiagram
    ALLOCATION_SETTINGS ||--o{ CATEGORY : "contains"
    ALLOCATION_SETTINGS ||--o{ ALLOCATION_RESULT : "used to calculate"
    SALARY_INPUT ||--|| ALLOCATION_RESULT : "produces"
    ALLOCATION_RESULT ||--|{ ALLOCATION_RESULT_ITEM : "has"
    CATEGORY ||--o{ ALLOCATION_RESULT_ITEM : "snapshot referenced by"
    ALLOCATION_RESULT ||--o| MONTHLY_HISTORY : "confirmed into"
    CATEGORY ||--o{ BUDGET_PLAN : "targeted by"
```

### 2.2 Category（カテゴリー）

`AllocationSettings.categories` 配下の子エンティティ。

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| categoryId | string (UUID v4) | 必須 | 一意（主キー） | カテゴリー識別子 |
| settingsId | string (UUID) | 必須 | FK → AllocationSettings.settingsId | 所属する設定セット |
| name | string | 必須 | 1文字以上15文字以内。同一settings内でtrim後の重複不可 | カテゴリー名（例: 生活費、貯金、投資、娯楽費、予備費） |
| ratio | number | 必須 | **0以上100以下、小数第1位まで（0.1%刻み）。同一settings内の全Category.ratioの合計＝100.0** | 配分割合(%)。※実装時は浮動小数点誤差回避のため内部的にパーミル（0〜1000の整数）表現を推奨（表示時のみ/10して1桁小数表示） |
| color | string | 任意 | 正規表現 `^#[0-9A-Fa-f]{6}$` | 円グラフ等の表示色。未指定時は固定パレットから`sortOrder`に応じ自動割当 |
| icon | string | 任意 | 最大20文字（絵文字1文字 or アイコンキー） | カテゴリーアイコン |
| sortOrder | number (int) | 必須 | 0以上の整数。同一settings内で一意 | 表示順、および端数配分の同順位優先度（EC-02参照）に使用 |
| isPreset | boolean | 必須 | 既定値 false | 初期プリセット5カテゴリーは true で生成 |
| createdAt | string (ISO8601) | 必須 | 例: `2026-09-04T00:00:00+09:00` | 作成日時 |
| updatedAt | string (ISO8601) | 必須 | | 更新日時 |

### 2.3 AllocationSettings（振り分け設定／デフォルトルール）

MVPではシングルトン（常に1レコードのみ存在）として扱う。

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| settingsId | string (UUID) | 必須 | 主キー | 将来の複数プロファイル対応を見据えUUID化（MVPでは実質固定1件） |
| categories | Category[] | 必須 | **要素数1以上（0件不可）。`Σcategories[].ratio = 100.0`** | 配分カテゴリー一覧 |
| defaultAdjustmentMode | enum | 必須 | `'AUTO_ADJUST_REMAINDER'` \| `'SHOW_WARNING'`。既定値 `'AUTO_ADJUST_REMAINDER'` | ④画面を開いた際の初期選択モード |
| roundingUnit | number (int) | 必須 | 既定値 1（円）。将来 10円/100円単位対応のための拡張フィールド。MVPでは1固定 | 丸め処理の最小単位 |
| roundingMethod | enum | 必須 | `'LARGEST_REMAINDER'`（MVP唯一の値、将来拡張用にenum化） | 端数配分アルゴリズム（付録A参照） |
| schemaVersion | number (int) | 必須 | 初期値 1 | データ移行管理用 |
| createdAt / updatedAt | string (ISO8601) | 必須 | | 作成・更新日時 |

### 2.4 SalaryInput（給与入力）

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| salaryInputId | string (UUID) | 必須 | 主キー | |
| amount | number (int) | 必須 | **1以上100,000,000以下（円）。小数不可、負値不可** | 手取り給料額（上限は暫定値、要件確定時に見直し可） |
| targetMonth | string | 必須 | 形式 `"YYYY-MM"` | 対象年月。既定値は入力時点の年月、変更可 |
| createdAt | string (ISO8601) | 必須 | | 入力日時 |

### 2.5 AllocationResult（振り分け結果・ヘッダ）

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| resultId | string (UUID) | 必須 | 主キー | |
| salaryInputId | string (UUID) | 必須 | FK → SalaryInput.salaryInputId | |
| settingsSnapshotId | string (UUID) | 必須 | 計算時点の AllocationSettings.settingsId への参照 | 設定変更後も計算根拠を追跡可能にする |
| items | AllocationResultItem[] | 必須 | 要素数1以上 | カテゴリー別内訳 |
| totalSalary | number (int) | 必須 | SalaryInput.amount の複製（非正規化） | 検算・表示用 |
| totalAllocated | number (int) | 必須 | `Σitems[].amount` | |
| discrepancy | number (int) | 必須 | `totalSalary − totalAllocated`。0が正常値 | 非0は差額警告状態（EC-06） |
| adjustmentMode | enum | 必須 | `'AUTO_ADJUST_REMAINDER'` \| `'SHOW_WARNING'` | この結果確定時に採用されていたモード |
| status | enum | 必須 | `'CALCULATED'` \| `'MANUALLY_ADJUSTED'` \| `'CONFIRMED'` \| `'CONFIRMED_WITH_WARNING'` | 状態遷移: CALCULATED→(任意)MANUALLY_ADJUSTED→CONFIRMED/CONFIRMED_WITH_WARNING |
| createdAt / updatedAt | string (ISO8601) | 必須 | | |

### 2.6 AllocationResultItem（振り分け結果明細）

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| itemId | string (UUID) | 必須 | 主キー | |
| resultId | string (UUID) | 必須 | FK → AllocationResult.resultId | |
| categoryId | string (UUID) | 必須（ソフト参照） | FK → Category.categoryId。参照先が後で削除されてもレコードは残す（ダングリング許容） | |
| categoryName | string | 必須 | 計算時点の Category.name のスナップショット | カテゴリー削除後も履歴表示を保つため非正規化 |
| ratio | number | 必須 | 0以上100以下、小数第1位まで | 表示用。手動調整後は `amount / totalSalary × 100` から逆算表示する場合がある |
| amount | number (int) | 必須 | 0以上（円） | |
| isManuallyAdjusted | boolean | 必須 | 既定値 false | ④で手動編集された行かどうか |
| color | string | 任意 | Categoryからのスナップショット | |
| sortOrder | number (int) | 必須 | | 表示順・端数配分優先度 |

### 2.7 MonthlyHistory（月次履歴）［任意機能 OPT-1］

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| historyId | string (UUID) | 必須 | 主キー | |
| yearMonth | string | 必須 | 形式 `"YYYY-MM"`。**一意制約**（1ヶ月1レコード、再確定は上書き確認：EC-12） | |
| resultId | string (UUID) | 必須 | FK → AllocationResult.resultId（status が CONFIRMED系のもの） | |
| salaryAmount | number (int) | 必須 | 非正規化コピー | 前月比較（OPT-2）の高速化用 |
| categorySummary | `{categoryName: string, amount: number, ratio: number}[]` | 必須 | | カテゴリー別スナップショット |
| createdAt | string (ISO8601) | 必須 | | |

### 2.8 BudgetPlan（予算計画）［任意機能 OPT-3］

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| budgetId | string (UUID) | 必須 | 主キー | |
| categoryId | string (UUID) | 必須 | FK → Category.categoryId | |
| budgetAmount | number (int) | 必須 | 0以上（円） | カテゴリー別の目標／上限予算 |
| yearMonth | string | 任意 | 形式 `"YYYY-MM"`。未指定時は恒常適用 | 月限定予算にも対応 |
| createdAt / updatedAt | string (ISO8601) | 必須 | | |

### 2.9 AppMeta（アプリメタ情報）

| フィールド名 | 型 | 必須 | 制約・値域 | 説明 |
|---|---|---|---|---|
| schemaVersion | number (int) | 必須 | 現行値 1 | 永続化スキーマの版数。マイグレーション判定に使用（EC-09） |
| lastOpenedAt | string (ISO8601) | 任意 | | |

---

## セクション3: 画面遷移図（Mermaid記法）

```mermaid
flowchart TD
    Start(["アプリ起動"]) --> S1["① 給料入力画面<br/>入力: 手取り額(amount)<br/>対象年月(targetMonth)"]

    S1 -->|"送信<br/>SalaryInput生成(未保存)"| D1{"AllocationSettings.categories が<br/>1件以上 かつ 合計ratio=100 か?"}

    D1 -->|"No<br/>(初回 / 全カテゴリー削除済み: EC-03)"| S2["② 振り分け設定画面<br/>カテゴリー追加/編集/削除、ratio入力"]
    D1 -->|"Yes"| CalcA["AllocationResult 計算<br/>(最大剰余方式で端数配分: EC-02)"]

    S2 -->|"合計ratio≠100% または<br/>カテゴリー0件の間は保存不可(EC-01)"| S2
    S2 -->|"保存<br/>AllocationSettings 永続化<br/>(次回デフォルトに反映 = MUST-6)"| CalcB["AllocationResult 計算"]

    CalcA --> S3
    CalcB --> S3

    S3["③ 結果画面<br/>各カテゴリーの ratio(%) と amount(円) を同時表示"]

    S3 -->|"『内訳を編集』<br/>AllocationResultを渡す"| S4["④ 金額調整画面<br/>モード: 残額自動調整 / 差額警告表示"]
    S3 -->|"『配分ルールを編集』<br/>AllocationSettingsを渡す"| S2
    S3 -->|"『確定する』<br/>(任意機能: MonthlyHistory保存, EC-12)"| Done(["確定・完了<br/>status=CONFIRMED / CONFIRMED_WITH_WARNING"])

    Done -->|"『次の給料を入力』"| S1

    S4 -->|"金額編集 + モード=残額自動調整"| Auto["他カテゴリーへ比例按分<br/>(0円下限クランプ: EC-05)<br/>(最大剰余方式で端数配分: EC-04)<br/>合計=給与額を維持"]
    S4 -->|"金額編集 + モード=差額警告表示"| Warn["discrepancy = salary − totalAllocated を算出<br/>非0なら警告バナー表示(確定は可能: EC-06)"]
    Auto --> S4
    Warn --> S4
    S4 -->|"『確定』<br/>AllocationResultItem更新<br/>(任意: AllocationSettings.ratioへも反映するか確認)"| S3
```

---

## セクション4: 技術スタック選定

### 4.1 比較対象と評価軸

前提P-1・P-2のとおりプラットフォーム／永続化方式は未確定のため、指定の3方式（ローカルストレージ／IndexedDB／バックエンドDB）を、本アプリのデータ特性（複数エンティティ・ネスト構造・件数増加・機微情報・オフライン利用）の観点で比較する。

| 評価観点 | ローカルストレージ (localStorage) | IndexedDB | バックエンドDB (例: PostgreSQL/Firebase等 + API) |
|---|---|---|---|
| 保存容量目安 | 約5〜10MB（ブラウザ依存） | 数百MB〜数GB（端末空き容量依存） | 事実上無制限（サーバ側次第） |
| データ構造適性 | 文字列(JSON)のみ。ネスト構造は都度シリアライズ/デシリアライズが必要 | オブジェクトをそのまま構造化保存可能（配列・ネスト対応、インデックス検索可） | 任意のRDB/NoSQL構造。最も柔軟 |
| トランザクション/整合性 | なし（書込み中断でデータ破損リスク） | あり（readwriteトランザクションで複数ストア一括更新可能） | あり（RDBMSなら強整合性） |
| 読み書き方式 | 同期API（メインスレッドブロッキング） | 非同期API | 非同期API（ネットワーク経由） |
| オフライン動作 | ◎ | ◎ | ✕（ローカルキャッシュ層の併用が別途必要） |
| 実装コスト | 最小 | 中（低レベルAPIだがDexie.js等のラッパーで軽減可） | 高（サーバ構築・認証・API・ホスティング・監視が必要） |
| 通信要否（ローカル完結） | 不要 | 不要 | 必要 |
| プライバシー/セキュリティ | 通信不要で情報が端末外に出ない | 通信不要で情報が端末外に出ない | 機微な給与情報がサーバへ送信されるため、通信経路暗号化・保存時暗号化・アクセス制御を自前で担保する必要 |
| 複数端末同期 | ✕ | ✕（将来ハイブリッド化は可能） | ◎（本来の強み） |
| 将来拡張性（月次履歴/予算対比の増加データ） | △（件数増でシリアライズコスト増大） | ◎（インデックスによる年月検索等が効率的） | ◎ |
| バックアップ/エクスポート容易性 | △（手動でJSON export実装は容易だが自動バックアップは無い） | △（同上。OPFS等併用でファイル出力も可能） | ◎（サーバ側でバックアップ運用可能） |

### 4.2 第一候補: IndexedDB（ローカル完結）

**選定理由**

1. 前提P-2の「ローカル完結を第一候補」という制約に合致し、通信不要・追加インフラ不要で最速に立ち上げられる。
2. 本アプリのデータモデルは `AllocationSettings`（Category配列を内包）、複数 `AllocationResultItem` を持つ `AllocationResult`、将来の `MonthlyHistory` など「複数エンティティ・ネスト構造・件数増加」が前提であり、単一の巨大JSON文字列を毎回シリアライズする localStorage よりも、オブジェクトストア＋トランザクションで部分更新できる IndexedDB が技術的に適合する。
3. 給与という機微な個人情報を外部サーバへ送信しない設計は、プライバシー要件の観点で有利。
4. 将来「複数端末同期」等が要件化した場合も、IndexedDBをオフラインキャッシュ層として残しつつバックエンドDBを追加する「ローカルファースト＋同期」型のハイブリッド構成へ移行しやすい（4.4節の抽象化設計を前提とする）。

### 4.3 代替候補と採用条件

- **ローカルストレージ (localStorage)**: プロトタイプ／PoC段階で最速に画面を一通り動かしたい場合、またはカテゴリー数・履歴件数が極小（設定1件＋直近結果1件のみ保持）と割り切れる場合の暫定選択として妥当。4.4節のRepositoryパターンで永続化層を隠蔽しておけば、後日IndexedDBへの移行コストを最小化できる。
- **バックエンドDB**: 「複数端末での給与データ同期」「家族での共有家計簿」等の要件が確定した時点で採用を再検討する。その場合もIndexedDBはオフラインキャッシュとして併存させる設計（ローカルファースト同期アーキテクチャ、例: 変更ログ＋バックグラウンド同期）を推奨する。
- **参考（プラットフォームが変わった場合の対応物）**: ネイティブモバイル（iOS/Android）や Electron/Tauri 等のデスクトップアプリを選定した場合、IndexedDBに相当するローカル構造化ストレージとして SQLite（またはRealm等）が対応物となる。4.4節のRepositoryインターフェースを維持すれば置き換えは局所化できる。

### 4.4 次フェーズへの接続: 永続化抽象化の推奨設計

次フェーズ（コア振り分けロジック実装）が永続化方式の最終決定を待たずに着手できるよう、永続化層をインターフェースとして抽象化することを推奨する。

```typescript
interface AllocationRepository {
  getSettings(): Promise<AllocationSettings | null>;
  saveSettings(settings: AllocationSettings): Promise<void>;
  saveResult(result: AllocationResult): Promise<void>;
  getLatestResult(): Promise<AllocationResult | null>;
  // 任意機能 OPT-1/OPT-2
  listMonthlyHistory(limit?: number): Promise<MonthlyHistory[]>;
  saveMonthlyHistory(history: MonthlyHistory): Promise<void>;
  // 任意機能 OPT-3
  listBudgetPlans(): Promise<BudgetPlan[]>;
}
```

`LocalStorageRepository` / `IndexedDBRepository` / `RemoteApiRepository` の3実装がこのインターフェースを満たす形とすることで、配分計算ロジック（`calculateAllocation` 等、付録A参照）はI/Oに依存しない純粋関数として実装・単体テストが可能になる。

---

## 付録A: 次フェーズ（コア振り分けロジック実装）への申し送り

### A.1 自動振り分け計算（最大剰余方式 / Largest Remainder Method）

```typescript
function calculateAllocation(
  salary: number,
  categories: Category[], // Σratio = 100 が保証されている前提
): AllocationResultItem[] {
  const raws = categories.map(c => ({ c, raw: (salary * c.ratio) / 100 }));
  const floored = raws.map(r => ({ ...r, base: Math.floor(r.raw) }));

  const allocated = floored.reduce((sum, r) => sum + r.base, 0);
  const remainder = salary - allocated; // 0 <= remainder < categories.length

  const sortedByFraction = [...floored].sort((a, b) =>
    (b.raw - b.base) - (a.raw - a.base) || a.c.sortOrder - b.c.sortOrder
  );
  for (let i = 0; i < remainder; i++) {
    sortedByFraction[i].base += 1; // 端数上位から1円ずつ配分
  }

  return sortedByFraction.map(r => ({
    categoryId: r.c.categoryId,
    categoryName: r.c.name,
    ratio: r.c.ratio,
    amount: r.base,
    isManuallyAdjusted: false,
    color: r.c.color,
    sortOrder: r.c.sortOrder,
  }));
  // 不変条件: Σamount === salary が常に成立(EC-02)
}
```

### A.2 手動調整（残額自動調整 / 差額警告表示）

```typescript
function adjustAmount(
  items: AllocationResultItem[],
  targetCategoryId: string,
  newAmount: number,
  salary: number,
  mode: 'AUTO_ADJUST_REMAINDER' | 'SHOW_WARNING',
): { items: AllocationResultItem[]; discrepancy: number } {
  const clampedNew = Math.max(0, Math.min(newAmount, salary));
  const others = items.filter(i => i.categoryId !== targetCategoryId);

  if (mode === 'SHOW_WARNING') {
    const updated = items.map(i =>
      i.categoryId === targetCategoryId
        ? { ...i, amount: clampedNew, isManuallyAdjusted: true }
        : i,
    );
    const totalAllocated = updated.reduce((s, i) => s + i.amount, 0);
    return { items: updated, discrepancy: salary - totalAllocated }; // EC-06
  }

  // AUTO_ADJUST_REMAINDER: 残額プールを他カテゴリーの現比率で按分(EC-04/EC-05)
  const remainingPool = Math.max(0, salary - clampedNew);
  const othersRatioSum = others.reduce((s, i) => s + i.ratio, 0) || 1; // 0除算防止
  const raws = others.map(o => ({ o, raw: remainingPool * (o.ratio / othersRatioSum) }));
  const floored = raws.map(r => ({ ...r, base: Math.floor(r.raw) }));
  const remainder = remainingPool - floored.reduce((s, r) => s + r.base, 0);

  const sorted = [...floored].sort((a, b) =>
    (b.raw - b.base) - (a.raw - a.base) || a.o.sortOrder - b.o.sortOrder
  );
  for (let i = 0; i < remainder; i++) sorted[i].base += 1;

  const updatedOthersById = new Map(sorted.map(r => [r.o.categoryId, { ...r.o, amount: r.base, isManuallyAdjusted: r.o.isManuallyAdjusted }]));
  const updated = items.map(i =>
    i.categoryId === targetCategoryId
      ? { ...i, amount: clampedNew, isManuallyAdjusted: true }
      : updatedOthersById.get(i.categoryId)!,
  );
  const totalAllocated = updated.reduce((s, i) => s + i.amount, 0);
  return { items: updated, discrepancy: salary - totalAllocated }; // 通常0。全カテゴリーが0円floor済みでも吸収不能な場合のみ非0(EC-05のフォールバック)
}
```

### A.3 実装時の推奨事項まとめ

- `ratio` は仕様上 `number(0〜100, 小数第1位)` として表現するが、内部計算では浮動小数点誤差を避けるためパーミル（整数0〜1000）での保持を推奨。
- `calculateAllocation` / `adjustAmount` はI/Oを持たない純粋関数とし、4.4節の `AllocationRepository` を通じて永続化層から独立させる。
- 上記2関数に対する単体テストケースは、本書1.6節のエッジケース（EC-01〜EC-12）をそのままテストケース化できる粒度で記述されている。
