# 家計簿アプリ「給与自動配分機能」設計書

対象機能: 手取り給料を入力すると、設定済みカテゴリー(生活費・貯金・投資・娯楽費・予備費など)へ自動的に%配分する機能。
本書のスコープ: **設計フェーズのみ**。次フェーズ(コア配分ロジック実装)にそのまま着手できる粒度で、要件・データモデル・画面遷移・技術スタックを定義する。

---

## セクション1: 要件定義書

### 1.0 前提条件

未確定事項は断定せず、以下を「設計上の仮の前提」として明示する。実装フェーズ着手前に確定させること。

| # | 項目 | 状態 | 本書での扱い |
|---|---|---|---|
| A1 | プラットフォーム | 未確定(Web/PWA・ネイティブモバイル・デスクトップ等) | 永続化方式(ローカルストレージ/IndexedDB)がブラウザAPIである都合上、**モバイル対応Webアプリ(PWA)を暫定の主軸プラットフォームと仮定**する。ネイティブアプリを選定した場合の読み替えはセクション4で補足する |
| A2 | データ永続化方式 | 未確定(ローカル完結/バックエンドDB) | **ローカル完結を第一候補**とし、代替案(バックエンドDB)を明示する(セクション4) |
| A3 | ユーザー数/認証 | 未確定 | ローカル完結前提のためMVPでは単一ユーザー・認証なしを仮定。バックエンドDB案を採る場合は認証基盤が別途必要 |
| A4 | 通貨/税制 | 未確定 | 日本円(JPY)、手取り額(税・社会保険料控除後)を前提とし、整数円のみを扱う(小数点以下の円は発生させない) |
| A5 | オフライン要件 | 未確定 | 家計データの性質上、オフラインで完結して使えることを望ましい特性として設計する |

### 1.1 必須機能一覧(優先順位付き)

「次フェーズ=コア配分ロジック実装」にとって依存関係が浅い順・実装インパクトが大きい順に優先度を付与する。

| 優先度 | ID | 機能 | 対応する画面 | 備考 |
|---|---|---|---|---|
| P0 | FR-05 | カテゴリー・割合の自由な編集/追加/削除 | 振り分け設定画面 | 配分エンジンが読み込む「元データ」。これが無いと他機能が成立しないため最優先 |
| P0 | FR-01 | 手取り給料の入力 | 給料入力画面 | 配分計算のトリガーとなる入力 |
| P0 | FR-02 | カテゴリーへの%自動振り分け | 給料入力画面→結果画面 | コア計算ロジック本体(セクション1.4で疑似コード定義) |
| P0 | FR-03 | 割合(%)と金額(円)の同時表示 | 結果画面・金額調整画面 | 計算結果の可視化。FR-02の直接的な出力検証にもなる |
| P1 | FR-06 | 振り分けルールのデフォルト保持(次回引き継ぎ) | 振り分け設定画面⇄永続化層 | FR-05で編集した内容を次回起動時にも引き継ぐ永続化要件 |
| P1 | FR-04 | 手動調整+「残額自動調整」/「差額警告表示」切替 | 金額調整画面 | FR-02/FR-03の後工程。ロジックはやや複雑なため次点優先度 |

各機能の要件詳細:

- **FR-01 手取り給料の入力**: 対象年月(既定=当月)と手取り額(円、整数)を入力できる。
- **FR-02 カテゴリーへの%自動振り分け**: 登録済みカテゴリーの割合(%)に基づき、手取り額を各カテゴリーへ自動按分する。端数は最大剰余法で処理し、合計が手取り額と完全一致することを保証する。
- **FR-03 割合(%)と金額(円)の同時表示**: 結果画面・金額調整画面のいずれでも、各カテゴリーについて「割合%」と「金額円」を常に併記する。手動調整後は実効割合(amount÷手取り額×100)を再計算して表示する。
- **FR-04 手動調整**: 結果に対しカテゴリーごとの金額を直接編集できる。編集時の挙動をユーザーが選択できる:
  - **残額自動調整モード**: 編集していない他カテゴリーへ残額を割合比で自動再配分し、常に合計=手取り額を維持する。
  - **差額警告表示モード**: 他カテゴリーは変更せず、合計と手取り額の差額(過不足)を警告表示する。
- **FR-05 カテゴリー・割合の自由編集**: カテゴリーの名称・割合(%)・並び順を追加/編集/削除できる。保存時に合計=100%であることを検証する。
- **FR-06 デフォルト保持**: FR-05で保存した内容(カテゴリー構成+割合)は永続化され、次回アプリ起動時・次回給料入力時に自動的に読み込まれる。

### 1.2 任意機能一覧(優先順位付き)

依存関係(月次履歴が前月比較・予算対比の前提データになる)を踏まえて優先順位を付与する。

| 優先度 | 機能 | 依存 | 概要 |
|---|---|---|---|
| P2 | 円グラフ視覚化 | FR-02/FR-03の結果のみで実装可能(依存なし) | 結果画面でカテゴリー別配分を円グラフ表示。少額カテゴリーは「その他」に集約(EC-11参照) |
| P2 | 月次履歴保存 | 結果画面の「確定」操作 | 年月ごとにAllocationResultをMonthlyRecordとしてスナップショット保存 |
| P3 | 前月比較 | 月次履歴保存 | 直前月のMonthlyRecordと当月配分を比較し、カテゴリー別の増減(%・円)を表示 |
| P3 | 予算対比 | 月次履歴保存 + CategoryBudget(カテゴリー別予算)の追加設定 | カテゴリーごとに設定した目標予算と実際の配分額を比較表示 |

### 1.3 画面別 要件・データフロー定義

各画面につき「目的 / 入出力項目 / ユーザー操作 / データフロー(読み書きするエンティティ) / 遷移先」を明文化する。エンティティ名はセクション2のデータモデル定義と一致させている。

#### 1.3.1 給料入力画面

- **目的**: 当月の手取り額を入力し、配分計算のトリガーとする。
- **表示項目**: 対象年月(既定=当月、編集可)、手取り額入力欄、現行の配分ルールのプレビュー(カテゴリー名+割合%の一覧、「編集する」導線)。
- **ユーザー操作**: 手取り額を入力 → 「次へ(配分する)」を押下。または「配分ルールを編集」で振り分け設定画面へ。
- **データフロー**:
  1. 画面表示時に `Category` 一覧を永続化層から読み込む。0件の場合は振り分け設定画面へ強制遷移する(EC-3)。
  2. `AppSettings.lastYearMonth` を読み込み、対象年月の初期値に用いる。
  3. ユーザー入力を `SalaryEntry { yearMonth, netAmount }` として生成する(この時点ではメモリ上のドラフト、または軽量に永続化)。
  4. 「次へ」押下時、`SalaryEntry` と `Category[]` を配分計算エンジン(1.4節)に渡し、`AllocationResult`(status=DRAFT)を生成する。
  5. `AppSettings.lastYearMonth` を今回入力の年月で更新する。
  6. 生成した `AllocationResult` を結果画面へ引き渡して遷移する。
- **遷移先**: 結果画面(正常系)/ 振り分け設定画面(カテゴリー0件、または「編集」導線)。

#### 1.3.2 振り分け設定画面

- **目的**: カテゴリーとその割合(%)を自由に編集・追加・削除し、次回以降のデフォルト配分ルールとして保存する。
- **表示項目**: カテゴリー一覧(名称・割合%・並び順・削除ボタン)、割合合計の即時表示(100%との差分をハイライト)、「カテゴリーを追加」ボタン、「保存」ボタン。
- **ユーザー操作**: カテゴリー名/割合の編集、追加、削除、並び替え → 「保存」。
- **データフロー**:
  1. 画面表示時に永続化層から `Category[]` を読み込む(初回起動時は既定カテゴリーを自動生成: 生活費50%・貯金20%・投資10%・娯楽費10%・予備費10%)。
  2. 編集操作はすべてメモリ上のドラフト `Category[]` に対して行い、リアルタイムに合計割合を再計算して表示する(EC-1)。
  3. 「保存」押下時、以下を検証:
     - カテゴリー数 ≥ 1(EC-3)
     - 名称の非空・重複なし(EC-7)
     - 割合合計 = 100.0(浮動小数点誤差回避のため `round(ratio*10)` の合計 = 1000 で判定)(EC-1, EC-10)
     - 検証NGの場合は保存をブロックし、差分(過不足%)とエラー箇所を表示。「残りをX%として均等割り」等の自動調整ショートカットを提供する。
  4. 検証OKの場合、`Category[]` を永続化層へ upsert し、`updatedAt` を更新する(= FR-06のデフォルト保持を実現)。
  5. 保存後、既に `SalaryEntry`(当月の入力)が存在する場合は配分計算を再実行し結果画面へ、存在しない場合は給料入力画面へ遷移する。
- **遷移先**: 結果画面(給料入力済みの場合)/ 給料入力画面(未入力の場合)。

#### 1.3.3 結果画面

- **目的**: 配分計算結果を「割合%」と「金額円」で同時に一覧表示し、確認・以降のアクションへの起点とする。
- **表示項目**: カテゴリー別の割合%・金額円の一覧(合計行含む)、(任意)円グラフ、(任意)前月比較、(任意)予算対比、「金額を調整する」ボタン、(任意機能有効時)「確定して保存」ボタン。
- **ユーザー操作**: 内容確認 → 「金額を調整する」(FR-04へ) / 「配分ルールを編集」/ 「給料を入力し直す」/ (任意)「確定して保存」。
- **データフロー**:
  1. 給料入力画面または金額調整画面から渡された `AllocationResult`(`items: AllocationResultItem[]`)を表示する。
  2. (任意機能)円グラフは `items` の `amount`・`categoryName`・`color` から描画する。
  3. (任意機能)前月比較は、`yearMonth - 1` に対応する `MonthlyRecord` を検索し、カテゴリーIDをキーに差分(%・円)を算出する。該当履歴がなければ比較セクションは非表示。
  4. (任意機能)予算対比は `CategoryBudget`(categoryIdごとの目標額)と `items[].amount` の差分を算出する。
  5. 「金額を調整する」押下時、現在の `AllocationResult` を金額調整画面へ渡す。
  6. (任意機能)「確定して保存」押下時、`AllocationResult.status` を `CONFIRMED` にし、`MonthlyRecord { yearMonth, netAmount, items }` として永続化層へ upsert する(同一年月は上書き)。
- **遷移先**: 金額調整画面 / 振り分け設定画面 / 給料入力画面。

#### 1.3.4 金額調整画面

- **目的**: 配分結果の金額をカテゴリー単位で手動調整する。調整時の挙動(残額自動調整/差額警告表示)をユーザーが選択できる。
- **表示項目**: 調整モードの切替(トグル/ラジオ、既定値は `AppSettings.defaultAdjustmentMode`)、カテゴリー別の金額編集欄(割合%は編集不可・自動再計算表示)、差額警告バナー(差額警告表示モード時、差額≠0の場合)、「確定」「キャンセル」ボタン。
- **ユーザー操作**: モード選択 → 任意カテゴリーの金額を編集 → 「確定」または「キャンセル」。
- **データフロー**:
  1. 結果画面から渡された `AllocationResult`(ドラフト)を受け取る。`adjustmentMode` の初期値は `AppSettings.defaultAdjustmentMode`。
  2. カテゴリーの金額編集イベントごとに、対象 `AllocationResultItem.isManuallyAdjusted = true` とし、以下いずれかのロジック(1.4節で疑似コード定義)を適用する:
     - **残額自動調整モード**: 未編集(`isManuallyAdjusted=false`)カテゴリー群へ、残額(手取り額−編集済み合計)を各カテゴリーの割合比で再配分する(端数は最大剰余法)。全カテゴリーが編集済みで再配分対象が無い場合は差額警告表示にフォールバックする(EC-4)。編集済み合計だけで手取り額を超過する場合はエラー表示に切替える(EC-5)。
     - **差額警告表示モード**: 他カテゴリーは変更せず、`差額 = 手取り額 − 全item合計` をリアルタイム表示する。差額≠0のまま「確定」を押した場合は確認ダイアログ(「差額◯円がありますが保存しますか?」)を表示し、明示的な同意を得てから確定する。
  3. 各 `AllocationResultItem.ratio` を `amount ÷ 手取り額 × 100` で再計算し、FR-03(%と円の同時表示)を常に満たす。
  4. 「確定」押下時、更新済み `AllocationResult` を結果画面へ返す。**この調整はあくまで当月のドラフトに対する変更であり、`Category`(永続化されたデフォルト配分ルール)には影響しない**(明示的な設計方針)。
  5. 「キャンセル」押下時、編集を破棄し結果画面遷移時点の `AllocationResult` に戻す。
- **遷移先**: 結果画面のみ(確定/キャンセルいずれも同じ遷移先、内容が異なる)。

### 1.4 コア配分ロジック仕様(次フェーズ実装用)

#### 1.4.1 初期配分(最大剰余法 / Largest Remainder Method)

割合(%)に基づく金額按分では端数が発生するため、以下のアルゴリズムで「合計=手取り額」を保証する(EC-2対応)。

```
function allocate(netAmount: int, categories: Category[]): AllocationResultItem[]
    // 前提: sum(categories.ratio) == 100.0 (振り分け設定画面で保証済み)
    items = []
    for c in categories:
        rawAmount = netAmount * (c.ratio / 100)
        flooredAmount = floor(rawAmount)
        remainder = rawAmount - flooredAmount
        items.push({ categoryId: c.id, categoryName: c.name, ratio: c.ratio,
                      amount: flooredAmount, remainder, isManuallyAdjusted: false })

    distributed = sum(items.amount)
    deficit = netAmount - distributed   // 0 <= deficit < categories.length を保証

    sortedByRemainderDesc = items
        .sortBy(item => item.remainder, DESC)
        .thenBy(item => category(item.categoryId).sortOrder, ASC)  // タイブレーク

    for i in 0..deficit-1:
        sortedByRemainderDesc[i].amount += 1

    return items  // sum(items.amount) === netAmount が保証される
```

#### 1.4.2 手動調整: 残額自動調整モード

```
function onAmountEditedAutoBalance(items: AllocationResultItem[], editedCategoryId, newAmount, netAmount):
    edited = items.find(i => i.categoryId == editedCategoryId)
    edited.amount = clamp(newAmount, 0, netAmount)
    edited.isManuallyAdjusted = true

    locked = items.filter(i => i.isManuallyAdjusted)
    unlocked = items.filter(i => !i.isManuallyAdjusted)
    lockedTotal = sum(locked.amount)
    remaining = netAmount - lockedTotal

    if unlocked.length == 0:
        return { status: "FALLBACK_TO_WARNING", diff: remaining }   // EC-4

    if remaining < 0:
        return { status: "ERROR_OVER_ALLOCATED", diff: remaining }  // EC-5

    unlockedRatioSum = sum(unlocked.ratio)
    for i in unlocked:
        i.rawAmount = remaining * (i.ratio / unlockedRatioSum)
    applyLargestRemainderMethod(unlocked, remaining)  // 1.4.1と同一ロジックを再利用

    recomputeEffectiveRatios(items, netAmount)  // item.ratio = item.amount / netAmount * 100
    return { status: "OK", items }
```

#### 1.4.3 手動調整: 差額警告表示モード

```
function onAmountEditedWarningMode(items: AllocationResultItem[], editedCategoryId, newAmount, netAmount):
    edited = items.find(i => i.categoryId == editedCategoryId)
    edited.amount = max(0, newAmount)
    edited.isManuallyAdjusted = true
    recomputeEffectiveRatios(items, netAmount)

    diff = netAmount - sum(items.amount)  // diff > 0: 配分不足 / diff < 0: 超過
    return { status: diff == 0 ? "BALANCED" : "WARNING", diff, items }
    // diff != 0 の場合、UI側は警告バナーを表示し、
    // 「確定」時に確認ダイアログを挟んでから保存する
```

### 1.5 エッジケース一覧と対処方針

| # | エッジケース | 発生画面 | 対処方針 |
|---|---|---|---|
| EC-1 | 割合合計が100%にならない(保存時) | 振り分け設定画面 | 保存時に合計を検証し100%でなければ保存不可。差分(±X%)を明示し、「残りをX%として均等割り/最終カテゴリーに加算」等の自動調整ショートカットを提供する |
| EC-2 | 割合→金額換算時の端数処理 | 給料入力→結果画面(初期配分計算時) | 最大剰余法を採用(1.4.1)。切り捨て後の差額を小数部が大きい順に1円ずつ追加配分し、合計=手取り額を厳密に保証する |
| EC-3 | カテゴリーが0件 | 振り分け設定画面/給料入力画面 | 初回起動時は既定カテゴリー(生活費50%・貯金20%・投資10%・娯楽費10%・予備費10%)を自動生成。ユーザーが最後の1件を削除しようとした場合は削除をブロックし警告表示 |
| EC-4 | 手動調整時の丸め誤差・全カテゴリーロック状態 | 金額調整画面 | 残額自動調整も1.4.1と同じ最大剰余法で再配分し1円単位のズレを排除。調整対象(未ロック)カテゴリーが0件の場合は自動調整不能なため、モードに関わらず差額警告表示にフォールバックする(1.4.2) |
| EC-5 | 手動調整で編集済み(ロック)カテゴリーの合計だけで手取り額を超過 | 金額調整画面 | 残額自動調整モード: 残額がマイナスになる場合はエラー表示に切替え「確定」をブロック。差額警告モード: 差額(マイナス)を赤字表示し、確定前に確認を要求 |
| EC-6 | 給料入力値が不正(0円・負数・非数値・桁溢れ) | 給料入力画面 | クライアント側バリデーション。0以下は「1円以上を入力してください」、上限(例: 100,000,000円)超過は警告、数値以外は入力自体を受け付けない(`inputmode="numeric"`、正規表現検証) |
| EC-7 | カテゴリー名の重複・空文字 | 振り分け設定画面 | 保存時に同一名称の重複をチェックしエラー表示。空文字・空白のみは保存不可(必須項目) |
| EC-8 | カテゴリー削除後も過去の月次履歴に参照が残る | 振り分け設定画面 | `MonthlyRecordItem`/`AllocationResultItem` にカテゴリー名・割合・金額を非正規化スナップショットとして保持するため、元カテゴリー削除後も履歴表示に影響しない |
| EC-9 | 永続化層の容量超過・ブラウザによるデータ消去 | 全画面(永続化層共通) | 書き込み失敗を検知しユーザーに通知。将来的にJSON形式のエクスポート/インポート機能を提供しデータ消失リスクを緩和する(拡張候補) |
| EC-10 | 割合に小数を許容するか(例: 3分割で33.3/33.3/33.4) | 振り分け設定画面 | 小数第1位まで許容(0.1%刻み)。浮動小数点誤差を避けるため、合計判定は `round(ratio*10)` の総和が1000になるかで行う |
| EC-11 | 円グラフでカテゴリー数が多い/割合が極小(任意機能) | 結果画面 | 割合が閾値(例: 3%)未満のカテゴリーは「その他」にまとめて描画するルールを設ける(詳細は実装フェーズで確定) |
| EC-12 | 同一年月の給料入力・確定を再度行う(上書き) | 給料入力画面/結果画面 | `SalaryEntry.yearMonth` と `MonthlyRecord.yearMonth` は実質一意運用とし、再入力・再確定時は既存データを上書きする旨を確認ダイアログで明示する |

---

## セクション2: データモデル定義

### 2.0 エンティティ一覧

| No | エンティティ | 概要 | 永続化要否 | 分類 |
|---|---|---|---|---|
| 1 | `Category` | 配分カテゴリーと割合。**現行のデフォルト配分ルールそのもの** | 必須(常時永続化) | 必須機能(FR-05/FR-06) |
| 2 | `SalaryEntry` | 当月の手取り給料入力 | 任意(セッションで十分だが、履歴機能実装時は永続化推奨) | 必須機能(FR-01) |
| 3 | `AllocationResult` | 配分計算・手動調整のドラフト結果 | 任意(セッション/一時データ) | 必須機能(FR-02〜04) |
| 4 | `AllocationResultItem` | 配分結果のカテゴリー別明細(`AllocationResult`に内包) | `AllocationResult`に内包 | 必須機能 |
| 5 | `AppSettings` | アプリ全体設定(調整モード既定値、直近入力年月など) | 必須(常時永続化・シングルトン) | 必須機能(FR-06の拡張) |
| 6 | `MonthlyRecord` | 月次確定履歴 | 必須(機能有効時) | 任意機能(月次履歴保存) |
| 7 | `MonthlyRecordItem` | 月次履歴のカテゴリー別明細(`MonthlyRecord`に内包) | `MonthlyRecord`に内包 | 任意機能 |
| 8 | `CategoryBudget` | カテゴリー別の月次予算目標額 | 必須(機能有効時) | 任意機能(予算対比) |

### 2.1 Category

配分カテゴリーと割合の集合が、そのまま「振り分けルールのデフォルト」となる(FR-06)。

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| id | string (UUID v4) | ○ | 一意 | カテゴリー識別子 |
| name | string | ○ | 1〜20文字。**同一Category集合内で重複不可**。空文字不可 | カテゴリー名(例: 生活費) |
| ratio | number | ○ | **0以上100以下(小数第1位まで、0.1刻み)。全Categoryの合計 = 100.0(集合制約)** | 配分割合(%) |
| color | string | - | CSSカラーコード(例: `#4CAF50`)。未指定時は`sortOrder`に応じたパレットから自動割当 | 表示色(円グラフ等の任意機能用) |
| sortOrder | number (int) | ○ | 0以上の整数。Category集合内で一意 | 表示順 |
| isDeletable | boolean | ○ | 既定 `true` | 予備費等、削除不可カテゴリーを設ける場合の拡張フラグ(MVPでは全件`true`でも可) |
| createdAt | string (ISO8601) | ○ | - | 作成日時 |
| updatedAt | string (ISO8601) | ○ | - | 更新日時 |

**集合制約(テーブル単体のフィールド制約では表現できないもの)**
- `Category` の件数は **1件以上**(0件不可。EC-3)。
- 全 `Category.ratio` の合計は常に **100.0**。内部比較は浮動小数点誤差回避のため `round(ratio * 10)` の総和が `1000` になるかで判定する。

### 2.2 SalaryEntry

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| id | string (UUID) | ○ | 一意 | 給料入力セッションID |
| yearMonth | string | ○ | `YYYY-MM` 形式(正規表現 `^\d{4}-(0[1-9]|1[0-2])$`) | 対象年月 |
| netAmount | number (int) | ○ | 1以上 100,000,000以下(円) | 手取り額 |
| createdAt | string (ISO8601) | ○ | - | 入力日時 |

### 2.3 AllocationResult

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| id | string (UUID) | ○ | 一意 | 計算結果ID |
| salaryEntryId | string (UUID) | ○ | `SalaryEntry.id` 参照 | 元となった給料入力 |
| netAmount | number (int) | ○ | `SalaryEntry.netAmount` と一致(検算用の非正規化コピー) | 手取り額 |
| items | `AllocationResultItem[]` | ○ | 要素数1以上。`Category` 件数と一致 | カテゴリー別内訳 |
| adjustmentMode | string (enum) | ○ | `"AUTO_BALANCE"` \| `"WARNING"`。既定値は `AppSettings.defaultAdjustmentMode` を継承 | 金額調整画面で選択中の調整モード |
| status | string (enum) | ○ | `"DRAFT"` \| `"CONFIRMED"` | DRAFT=編集中、CONFIRMED=確定保存(`MonthlyRecord`化)済み |
| roundingAdjustedCategoryIds | string[] | ○ | `Category.id` の配列。0件以上 | 端数処理(最大剰余法)で+1円補正されたカテゴリーの記録(監査用) |
| createdAt | string (ISO8601) | ○ | - | 作成日時 |
| updatedAt | string (ISO8601) | ○ | - | 更新日時 |

**集合制約**: `sum(items[].amount) === netAmount` を常に満たす(EC-2, EC-4, EC-5で規定するロジックにより保証)。

### 2.4 AllocationResultItem(`AllocationResult.items` に内包)

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| categoryId | string (UUID) | ○ | `Category.id` 参照 | 対象カテゴリー |
| categoryName | string | ○ | 1〜20文字(非正規化コピー) | カテゴリー名のスナップショット(EC-8対応) |
| ratio | number | ○ | 0以上100以下(小数第1位) | 実効割合(%)。手動調整後は `amount ÷ netAmount × 100` で再計算 |
| amount | number (int) | ○ | 0以上。全item合計は `AllocationResult.netAmount` と一致 | 配分金額(円) |
| isManuallyAdjusted | boolean | ○ | 既定 `false` | 金額調整画面で直接編集されたか(残額自動調整時のロック判定に使用) |

### 2.5 AppSettings(シングルトン)

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| id | string | ○ | 固定値 `"singleton"` | シングルトン識別用 |
| defaultAdjustmentMode | string (enum) | ○ | `"AUTO_BALANCE"` \| `"WARNING"`。既定値 `"WARNING"` | 金額調整画面の既定モード(意図しない自動変更を避けるため警告表示を既定とする) |
| lastYearMonth | string \| null | - | `YYYY-MM` | 直近入力年月(次回起動時の初期値) |
| roundingUnit | number (int) | ○ | 1以上。既定 `1` | 端数処理の丸め単位(円)。将来「100円単位」等への拡張余地 |
| updatedAt | string (ISO8601) | ○ | - | 更新日時 |

### 2.6 MonthlyRecord(任意機能: 月次履歴保存)

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| id | string (UUID) | ○ | 一意 | 履歴ID |
| yearMonth | string | ○ | `YYYY-MM`。**実質一意**(1ヶ月1レコード、再確定時は上書き。EC-12) | 対象年月 |
| netAmount | number (int) | ○ | 1以上 | 手取り額 |
| items | `MonthlyRecordItem[]` | ○ | 要素数1以上 | カテゴリー別内訳スナップショット |
| createdAt | string (ISO8601) | ○ | - | 作成日時 |
| updatedAt | string (ISO8601) | ○ | - | 更新日時 |

### 2.7 MonthlyRecordItem(`MonthlyRecord.items` に内包、任意機能)

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| categoryId | string (UUID) | ○ | 参照(カテゴリー削除後も保持) | 元カテゴリーID |
| categoryName | string | ○ | - | カテゴリー名スナップショット |
| ratio | number | ○ | 0以上100以下 | 割合(%)スナップショット |
| amount | number (int) | ○ | 0以上 | 金額(円)スナップショット |
| budgetAmount | number (int) \| null | - | 0以上(任意機能: 予算対比が有効な場合のみ) | `CategoryBudget` から引用した目標金額 |

### 2.8 CategoryBudget(任意機能: 予算対比)

| 属性名 | 型 | 必須 | 値域・制約 | 説明 |
|---|---|---|---|---|
| id | string (UUID) | ○ | 一意 | 予算ID |
| categoryId | string (UUID) | ○ | `Category.id` 参照。1カテゴリーにつき1件 | 対象カテゴリー |
| targetAmount | number (int) | ○ | 0以上 | 月次予算目標額(円) |
| updatedAt | string (ISO8601) | ○ | - | 更新日時 |

### 2.9 エンティティ関連図(参考)

```mermaid
erDiagram
    CATEGORY ||--o{ ALLOCATION_RESULT_ITEM : "参照(名称等は非正規化)"
    CATEGORY ||--o| CATEGORY_BUDGET : "任意: 予算設定"
    SALARY_ENTRY ||--|| ALLOCATION_RESULT : "1件の給料入力につき1件の計算結果"
    ALLOCATION_RESULT ||--|{ ALLOCATION_RESULT_ITEM : "内訳"
    MONTHLY_RECORD ||--|{ MONTHLY_RECORD_ITEM : "内訳(任意機能)"
    APP_SETTINGS ||--o{ ALLOCATION_RESULT : "defaultAdjustmentModeを初期値として提供"
```

---

## セクション3: 画面遷移図

```mermaid
flowchart TD
    Start(["アプリ起動"]) --> CheckRule{"デフォルト配分ルールは存在するか<br/>(Category 1件以上)"}
    CheckRule -->|"いいえ(初回起動 / カテゴリー0件 EC-3)"| Settings["振り分け設定画面"]
    CheckRule -->|"はい"| Input["給料入力画面"]

    Input -->|"「次へ」<br/>SalaryEntry(netAmount) + Category[] を渡す"| Calc{{"配分計算エンジン<br/>最大剰余法で按分(1.4.1)"}}
    Input -->|"「配分ルールを編集」"| Settings

    Calc -->|"AllocationResult<br/>(ratio・amount を含むitems)を生成"| Result["結果画面"]

    Settings -->|"カテゴリー追加・編集・削除<br/>ratio を変更"| Settings
    Settings -->|"「保存」<br/>合計100%を検証しCategory[]を永続化(FR-06)"| RuleStore[("Category 永続化ストレージ")]
    RuleStore -->|"SalaryEntry入力済みの場合"| Calc
    RuleStore -->|"SalaryEntry未入力の場合"| Input

    Result -->|"「金額を調整する」<br/>AllocationResult(ドラフト)を渡す"| Adjust["金額調整画面"]
    Result -->|"「配分ルールを編集」"| Settings
    Result -->|"「給料を入力し直す」"| Input
    Result -->|"「確定して保存」(任意機能)<br/>MonthlyRecordとして永続化"| HistoryStore[("MonthlyRecord 履歴ストレージ")]

    SettingsStore[("AppSettings 永続化ストレージ")] -.->|"defaultAdjustmentMode を読込"| Adjust
    Adjust -->|"モード切替<br/>残額自動調整 / 差額警告表示"| Adjust
    Adjust -->|"金額を編集<br/>isManuallyAdjusted=true (1.4.2/1.4.3)"| Adjust
    Adjust -->|"「確定」<br/>更新後 AllocationResult を返す"| Result
    Adjust -->|"「キャンセル」<br/>編集を破棄"| Result
```

**凡例**: 四角(`[ ]`)=画面、ひし形(`{ }`)=分岐条件、六角形(`{{ }}`)=処理ロジック、円柱(`[( )]`)=永続化ストレージ、破線矢印=設定値の読み込み(データの主フローではない補助的な参照)。

---

## セクション4: 技術スタック選定

### 4.0 前提条件の再確認

プラットフォーム・永続化方式はいずれも未確定である(1.0節A1/A2)。本セクションでは要求に基づき**永続化方式**(ローカルストレージ／IndexedDB／バックエンドDB)を比較対象とし、暫定的にモバイル対応Webアプリ(PWA)をプラットフォームの前提として扱う。ネイティブアプリを選択する場合の読み替えは4.4節に補足する。

### 4.1 第一候補

- **プラットフォーム**: モバイル対応Webアプリ(PWA。オフライン動作・ホーム画面追加に対応)
- **永続化方式**: **IndexedDB**(素のAPIは冗長なため、ラッパーライブラリ `Dexie.js` の利用を推奨)
- **理由の要旨**(詳細は4.3節の比較表・選定理由):
  - 家計データという機微情報を外部サーバーへ送信しない(プライバシー面で有利)。
  - `Category` / `AllocationResult` / `MonthlyRecord` 等、構造化された複数エンティティ・配列データを扱うため、単純なキー・バリューのlocalStorageより自然にマッピングできる。
  - 非同期・トランザクション対応のAPIのため、金額調整画面のような頻繁な再計算・再描画でもUIをブロックしない。
  - サーバー不要のためインフラ運用コストがゼロ。

### 4.2 代替候補

| 候補 | 想定シーン | 概要 |
|---|---|---|
| **localStorage** | 超軽量MVP・プロトタイプ、または `AppSettings` のような小規模な単一値の補助保存 | 実装コストが最も低いが、`MonthlyRecord` 等の配列データが増えるとJSON肥大化・パース負荷が課題になる |
| **バックエンドDB**(例: PostgreSQL / Firebase Firestore / Supabase) | 複数端末同期、家族での配分共有、Web/モバイル間でのデータ共有を要件化する場合 | アカウント基盤・API層・DBインフラが必要になる一方、端末をまたいだデータ利用が可能になる |

### 4.3 比較表と選定理由

| 観点 | localStorage | IndexedDB | バックエンドDB |
|---|---|---|---|
| データ容量上限 | 通常5〜10MB(文字列のみ) | 数百MB〜数GB(ブラウザ/空き容量依存) | 事実上無制限(サーバー/DBプラン依存) |
| データ構造 | キー・バリュー(文字列)のみ。JSON全体をstringify/parseする必要あり | オブジェクトストア+インデックスによる構造化保存。エンティティ単位のCRUD・範囲検索が可能 | リレーショナル/ドキュメント双方対応。複雑な集計・検索が可能 |
| 読み書き方式 | 同期API(大きなJSONではUIスレッドをブロックする恐れ) | 非同期API・トランザクション対応(UIブロックなし) | 非同期API(ネットワーク経由、レイテンシあり) |
| オフライン動作 | ○ 完全対応 | ○ 完全対応 | △ 要オンライン(オフラインキャッシュの追加実装で緩和可能だが複雑) |
| 実装コスト(初期) | 低 | 中(ラッパー導入・スキーマ/マイグレーション設計が必要) | 高(API・認証・DBインフラの構築が必要) |
| 運用コスト | ゼロ | ゼロ | 発生(サーバー/DBホスティング、保守) |
| プライバシー/セキュリティ | 端末内完結、外部送信なし | 端末内完結、外部送信なし | サーバー側の暗号化・アクセス制御・認証が別途必須。機微な家計データの送信/保管リスクが増える |
| 複数端末同期 | × 不可 | × 不可(単一ブラウザに閉じる) | ○ 可能(アカウント基盤があれば端末・プラットフォーム横断で同期可能) |
| データ消失リスク | ブラウザキャッシュ削除・ストレージ逼迫時に消去されやすい | localStorageと同様のリスクはあるが容量逼迫は起きにくい | サーバー側バックアップ運用次第で低減可能 |
| 本設計のエンティティとの親和性 | 低〜中(`MonthlyRecord`等の配列データ増加でJSON肥大化・パース負荷が課題) | 高(`Category`/`AllocationResult`/`MonthlyRecord`等をオブジェクトストアへ自然にマッピング可能) | 高(ただしAPI設計・認証等の追加コンポーネントが必要) |
| 認証機能の要否 | 不要 | 不要 | 必要(ユーザー識別・データ分離のため) |
| 本アプリでの位置づけ | MVP/プロトタイプ、または小規模設定値の補助用途 | **★第一候補**: ローカル完結・オフライン・構造化データのバランスが良い | 複数端末同期・家族共有等を要件化する場合の将来候補 |

**選定理由(まとめ)**

1. 個人の家計データはプライバシー配慮が重要であり、サーバー送信を要しないローカル完結が第一候補として妥当(ユーザー要望とも一致)。
2. 本設計は `Category` / `SalaryEntry` / `AllocationResult` / `MonthlyRecord` / `CategoryBudget` など複数の構造化エンティティを扱う。localStorageの「1つの巨大JSON文字列」運用は、月次履歴が積み上がるほどパース・書き込みコストが線形に増大し、また部分書き込みができないため実装・保守性に劣る。IndexedDBはエンティティ単位のオブジェクトストアとして自然にマッピングでき、将来の任意機能(月次履歴・予算対比)拡張にも耐えやすい。
3. 認証・サーバー運用コストを避けつつ、非同期I/Oによって金額調整画面のようなインタラクティブな画面でもUIをブロックしない。
4. 将来的に複数端末同期や家族共有等の要件が確定した場合は、永続化層をリポジトリパターン(インターフェース抽象化)で実装しておくことで、`IndexedDB実装 → バックエンドDB実装` への差し替えを容易にする(ビジネスロジック側の変更を最小化)。移行時はローカルデータのJSONエクスポート→バックエンドへの一括インポートという移行パスを想定する。

### 4.4 プラットフォームがネイティブアプリだった場合の読み替え

前提(A1)が「ネイティブモバイルアプリ(iOS/Android)」に確定した場合、本セクションの比較軸は以下のように読み替える。エンティティ設計(セクション2)や配分ロジック(1.4節)には影響しない。

| Web/PWAでの候補 | ネイティブアプリでの相当技術 |
|---|---|
| localStorage | `UserDefaults`(iOS) / `SharedPreferences`(Android) — 小規模な `AppSettings` 用途に限定 |
| IndexedDB | `SQLite`(`Core Data` / `Room` / `expo-sqlite` 等の実装ライブラリ経由)、または `Realm` |
| バックエンドDB | プラットフォームに依存しない(共通のAPI/DBを介して同期) |

### 4.5 参考: 周辺スタック候補(暫定・低確度)

プラットフォーム確定後に見直すことを前提とした参考情報。

| 領域 | 候補 | 備考 |
|---|---|---|
| フロントエンド | React + TypeScript + Vite | 型安全にデータモデル(セクション2)を実装しやすい |
| IndexedDBラッパー | Dexie.js | スキーマ定義・マイグレーション・クエリが簡潔に書ける |
| 状態管理 | React Context もしくは Zustand | 画面間(4画面)でのAllocationResultドラフト共有に利用 |
| 円グラフ(任意機能) | Recharts または Chart.js | カテゴリー数が多い場合の「その他」集約表示(EC-11)に対応できるもの |
| データ入出力(拡張) | JSON export/import | EC-9(データ消失リスク)対策の将来拡張 |

---

以上、4成果物(要件定義書/データモデル定義書/画面遷移図/技術スタック選定書)およびエッジケース一覧を本書内に記載した。次フェーズでは、セクション1.4の配分ロジック疑似コードとセクション2のデータモデルを起点に、コア配分ロジック(初期配分・残額自動調整・差額警告表示)の実装に着手できる。
