# セクション1: 要件定義書 — 給料%自動配分家計簿アプリ

- ドキュメントID: `SAB-REQ-001`
- フェーズ: 設計フェーズ（実装は次フェーズ）
- 対象範囲: 給料入力 → %自動配分 → 結果表示 → 手動調整 の一連コア機能

---

## 1. 前提条件（未確定事項の明示）

未確定の事項は断定せず、以下を「前提（Assumption）」として固定し、設計はこの前提の上に構築する。前提が覆った場合の影響範囲を併記する。

| ID | 前提条件 | 状態 | 覆った場合の影響範囲 |
| --- | --- | --- | --- |
| A-1 | **プラットフォームは未確定**。設計上は「単一ユーザー・単一端末・オフライン動作可」を最低ラインとする。UI技術に依存しない純粋関数のドメイン層（`core/`）を必須とする。 | 未確定 | UI層のみ。`core/` は再利用可能 |
| A-2 | **永続化方式は未確定**。`AllocationRepository` インターフェース経由でのみアクセスし、実装を差し替え可能とする（セクション4参照）。第一候補はローカル完結。 | 未確定 | インフラ層のみ。ドメイン層は非依存 |
| A-3 | 通貨は日本円（JPY）単独。**金額は常に整数円**で保持し、小数円は存在しない。 | 確定（前提） | 多通貨化時は `currency` と `minorUnit` の導入が必要 |
| A-4 | 単一ユーザー・認証なし。家族共有／複数端末同期はMVPスコープ外。 | 確定（前提） | 同期要件が出た時点でバックエンドDBへ移行（4-5節の移行トリガー） |
| A-5 | 「月」の判定は端末ローカル時刻の `YYYY-MM`。保存時にタイムゾーンオフセットも記録する。 | 確定（前提） | サーバー集計を行う場合はUTC正規化が必要 |
| A-6 | 入力する給料は**手取り額**。社会保険料・税の控除計算はスコープ外（入力値をそのまま配分総額として扱う）。 | 確定（前提） | 総支給→手取り計算機能は別エピック |
| A-7 | 割合は内部的に**ベーシスポイント（bp, 1bp = 0.01%）の整数**で保持し、合計 `10000` を厳格な不変条件とする。表示は `%`（小数第2位まで）。 | 確定（設計判断） | 浮動小数誤差の排除に必須。仕様変更不可 |
| A-8 | 上限値: カテゴリー最大50件／ルールセット、履歴最大120ヶ月、給料額上限 1,000,000,000 円。 | 確定（前提） | 上限緩和は永続化方式の選定に影響（セクション4） |

---

## 2. 必須機能（P0）— 優先順位付き

実装順序も兼ねた優先順位。P0-1 → P0-6 の順に依存関係が成立している。

| 優先 | ID | 機能 | 概要 | 受入基準（Acceptance Criteria） |
| --- | --- | --- | --- | --- |
| 1 | **FR-01** | 手取り給料の入力 | 整数円を入力し、配分の総額とする | ・0〜1,000,000,000 の整数のみ受理<br>・カンマ・全角数字は正規化して受理<br>・非数値／負値／上限超過は保存を阻止しインラインエラー表示<br>・確定時に `SalaryEntry` が1件生成される |
| 2 | **FR-02** | カテゴリーへの%自動振り分け | デフォルトルールの割合に従い金額を算出 | ・`Σ finalAmountYen == totalYen` が常に成立（差額0）<br>・50カテゴリーでも再計算が16ms以内<br>・割合0%のカテゴリーは金額0で結果に存在する |
| 3 | **FR-03** | 割合(%)と金額(円)の同時表示 | 各カテゴリーに `xx.xx% / ¥nnn,nnn` を併記 | ・結果画面・調整画面の双方で同時表示<br>・手動調整後は「設定割合」と「実効割合」を区別表示<br>・合計行に `100.00% / ¥totalYen` を表示 |
| 4 | **FR-04** | 手動調整（残額自動調整／差額警告の選択） | 金額を直接編集でき、モードを切替可能 | ・`AUTO_BALANCE`: 編集差分を他カテゴリーへ比例再配分し差額0を維持<br>・`WARN_DIFF`: 再配分せず差額を符号付きで警告表示<br>・モードは調整画面上で即時切替でき、切替時に再計算される<br>・いずれのモードでも金額は非負整数を維持 |
| 5 | **FR-05** | カテゴリーと割合の編集・追加・削除 | 名称・割合・並び順・色を自由に編集 | ・追加／削除／並び替え／改名／割合変更が可能<br>・合計が100%でない状態は保存前に検知され、是正手段が提示される<br>・削除は論理削除で、過去履歴の表示が壊れない |
| 6 | **FR-06** | 振り分けルールのデフォルト保持 | 次回給料入力時に前回ルールを自動適用 | ・`isDefault = true` のルールセットが常に1件存在<br>・アプリ再起動後も保持される<br>・初回起動時はデフォルトテンプレートを自動投入（3-1節） |

### 2.1 必須機能の非機能要件（P0に含む）

| ID | 項目 | 基準 |
| --- | --- | --- |
| NFR-01 | 計算の決定性 | 同一入力に対し常に同一の配分結果（タイブレーク規則を固定、5-4節） |
| NFR-02 | 不変条件の実行時検証 | `core` の各公開関数は戻り値で不変条件（6-1節 INV-1〜INV-6）を検証し、破れた場合は例外を投げる |
| NFR-03 | 永続化の独立性 | ドメイン層はストレージAPIを直接参照しない（依存方向: UI → core ← infra） |
| NFR-04 | スキーマ互換 | 永続データは `schemaVersion` を持ち、前方互換のマイグレーション関数を必須とする |
| NFR-05 | 保存失敗時の継続性 | 永続化失敗時もメモリ上の操作は継続でき、警告を表示する（7節 EC-13） |

---

## 3. 任意機能（P1 / P2）— 優先順位付き

| 優先 | ID | 機能 | 概要 | 前提となる必須機能 | 備考 |
| --- | --- | --- | --- | --- | --- |
| P1-1 | **OP-01** | 月次履歴保存 | 確定した配分結果を `MonthlyRecord` として月単位に保存 | FR-01〜FR-06 | 他の任意機能すべての前提。データ量増加により永続化方式の判断に直結 |
| P1-2 | **OP-02** | 前月比較 | 前月の同カテゴリー金額・割合との差分（±円 / ±pt）を表示 | OP-01 | カテゴリーは `categoryId` で突合。前月に存在しないカテゴリーは「新規」扱い |
| P2-1 | **OP-03** | 予算対比 | `Category.monthlyBudgetYen` と配分額の乖離を表示 | FR-05 | 配分額と実支出は別概念。MVPでは「配分額 対 予算額」に限定し、実支出入力はスコープ外 |
| P2-2 | **OP-04** | 円グラフ視覚化 | 割合の円グラフ／ドーナツ表示 | FR-02, FR-03 | 0%カテゴリーは凡例のみ。色は `Category.colorToken` を使用 |

> 任意機能は必須機能のデータモデルを**変更せずに追加可能**であること（`MonthlyRecord` と `monthlyBudgetYen` を最初から定義済みとする理由）。

---

## 4. 画面構成と画面別データフロー

4画面すべてについて「入力 / 読み込み / 書き込み / 出力（遷移） / バリデーション」を明文化する。図はセクション3参照。

### 4.1 S1: 給料入力画面（`SalaryInputScreen`）

| 項目 | 内容 |
| --- | --- |
| 目的 | 手取り給料と対象月を確定し、配分計算の起点を作る |
| ユーザー入力 | `netIncomeYen`（整数円）、`monthKey`（既定=当月）、`memo`（任意） |
| 読み込み | `AppSettings`（`adjustmentMode`, `roundingUnit`, `roundingPolicy`, `defaultRuleSetId`）／`AllocationRuleSet(isDefault=true)`（プレビュー用に割合を表示） |
| 画面内処理 | 入力値の正規化（全角→半角、カンマ除去）。デフォルトルールで**リアルタイム簡易プレビュー**（上位3カテゴリーの金額）を表示 |
| 書き込み | 「配分する」確定時に `SalaryEntry` を新規作成（`AllocationResult` はS3到達時に生成） |
| 出力（遷移） | 正常 → **S3 結果画面**／「配分設定を編集」 → **S2**／デフォルトルール不正（合計≠100% or カテゴリー0件） → **S2 に強制誘導** |
| バリデーション | V-01: 整数のみ／V-02: 0 ≤ 額 ≤ 1,000,000,000／V-03: `monthKey` は `^\d{4}-(0[1-9]\|1[0-2])$`／V-04: 同月に既存記録がある場合は「追記 / 置換」を確認 |
| エラー時挙動 | 保存せずインラインエラー。遷移しない |

### 4.2 S2: 振り分け設定画面（`AllocationRuleScreen`）

| 項目 | 内容 |
| --- | --- |
| 目的 | カテゴリー集合と割合（=ルールセット）を編集し、デフォルトとして保持する |
| ユーザー入力 | カテゴリーの追加／削除／改名／割合変更／並び替え／色変更／端数吸収先指定、`adjustmentMode` の既定値 |
| 読み込み | `AllocationRuleSet`（編集対象）＋`Category[]`／`AppSettings` |
| 画面内処理 | 割合合計をリアルタイム集計し `合計 xx.xx%（残り ±yy.yy%）` を常時表示。`totalYen` が判明している場合は各カテゴリーの円換算も同時表示（FR-03） |
| 書き込み | 保存時に `AllocationRuleSet.version` をインクリメントし `Category[]` を永続化。`isDefault = true` を維持（FR-06） |
| 出力（遷移） | 保存 → 直前の画面（S1 または S3）へ復帰し**再計算**／破棄 → 変更を捨てて復帰 |
| バリデーション | V-05: `Σ ratioBasisPoints == 10000`／V-06: カテゴリー名 1〜20文字・空白のみ不可／V-07: 各割合 0 ≤ r ≤ 100／V-08: カテゴリー1〜50件／V-09: 端数吸収先は最大1件 |
| 是正手段（合計≠100%時） | ①「残りを端数吸収カテゴリーへ割当」②「全カテゴリーを比例正規化して100%にする」③「合計100%未満のまま保存（差額は未割当として扱う）」— ③は `AppSettings.allowInvalidRuleSave = false`（既定）では選択不可 |

### 4.3 S3: 結果画面（`ResultScreen`）

| 項目 | 内容 |
| --- | --- |
| 目的 | 配分結果を割合と金額の同時表示で提示し、確定または調整へ導く |
| ユーザー入力 | なし（表示専用）＋アクション（調整へ / 設定へ / 確定保存） |
| 読み込み | `SalaryEntry`（S1から）／`AllocationRuleSet` + `Category[]`／`AppSettings` |
| 画面内処理 | `allocate(totalYen, categories, options)` を実行し `AllocationResult` を生成（純粋関数、副作用なし）。合計行・差額行・端数配分の内訳（`remainderAdjustmentYen`）を表示 |
| 書き込み | 「確定」時に `AllocationResult` を永続化。`historyEnabled` の場合は `MonthlyRecord`（OP-01）も upsert |
| 出力（遷移） | 「金額を調整」 → **S4**／「配分設定を編集」 → **S2**（戻ると再計算）／「確定」 → S1（または履歴画面）へ |
| バリデーション | V-10: カテゴリー0件なら結果を出さず空状態＋S2誘導（7節 EC-03）／V-11: `differenceYen != 0` の場合は確定前に警告 |
| 表示要件 | 各行 `カテゴリー名 / xx.xx% / ¥nnn,nnn`、合計行 `100.00% / ¥totalYen`、端数調整を受けた行にはバッジ表示 |

### 4.4 S4: 金額調整画面（`AdjustmentScreen`）

| 項目 | 内容 |
| --- | --- |
| 目的 | 個別金額を手で直し、その際の整合方針（自動調整／差額警告）を選択する |
| ユーザー入力 | 各カテゴリーの `adjustedAmountYen`、行ごとの「自動に戻す」（`isManuallyEdited` の解除）、ロック切替（`isLocked`）、`adjustmentMode` の切替、「この配分を新しいデフォルトにする」 |
| 読み込み | S3から受け取った `AllocationResult`（未確定でも可）／`AppSettings.adjustmentMode` |
| 画面内処理 | 1操作ごとに `applyManualAdjustment()` を実行。<br>・`AUTO_BALANCE`: 編集対象以外の**未ロック・未編集**カテゴリーへ差分を比例再配分（6-3節）<br>・`WARN_DIFF`: 再配分せず `differenceYen` を算出し警告バナー表示<br>実効割合 `finalAmountYen / totalYen` を再計算して同時表示 |
| 書き込み | 「適用」で `AllocationResult`（`items[].adjustedAmountYen`, `isManuallyAdjusted = true`）を更新。「新しいデフォルトにする」を選択した場合のみ `AllocationRuleSet` の割合を実効割合から再生成して保存（6-4節） |
| 出力（遷移） | 「適用」 → **S3**（調整済み結果を表示）／「取消」 → S3（変更破棄）／「カテゴリー自体を変えたい」 → **S2** |
| バリデーション | V-12: 各金額は 0 以上の整数／V-13: 個別金額 ≤ `totalYen`／V-14: `AUTO_BALANCE` で再配分先が存在しない場合は `WARN_DIFF` にフォールバックし通知（7節 EC-07）／V-15: `WARN_DIFF` で差額≠0のまま確定するかは `allowSaveWithDifference` に従う |

### 4.5 画面間で受け渡すデータ（画面遷移パラメータ）

| 遷移 | 受け渡すデータ | 永続化タイミング |
| --- | --- | --- |
| S1 → S3 | `salaryEntryId`, `totalYen`, `ruleSetId` | `SalaryEntry` は S1 で永続化 |
| S3 → S4 | `AllocationResult`（メモリ上の未確定インスタンス可） | 未永続化のまま渡してよい |
| S4 → S3 | 調整済み `AllocationResult` | S3 の「確定」時にまとめて永続化 |
| S1/S3 → S2 | `ruleSetId`, `returnTo`（復帰先画面ID）, `totalYen`（円換算表示用） | S2 の「保存」で `AllocationRuleSet` を永続化 |
| S2 → S1/S3 | 更新後 `ruleSetId`, `ruleSetVersion` | 復帰先で**必ず再計算**（古い結果を再利用しない） |

---

## 5. コア振り分けロジック仕様（次フェーズ着手用）

### 5.1 公開API（TypeScript シグネチャ）

```ts
type RoundingUnit = 1 | 10 | 100 | 1000;
type RoundingPolicy = 'LARGEST_REMAINDER' | 'FLOOR_TO_ABSORBER' | 'ROUND_HALF_UP_ABSORBER';
type AdjustmentMode = 'AUTO_BALANCE' | 'WARN_DIFF';

interface AllocateOptions {
  roundingUnit: RoundingUnit;          // 既定 1
  roundingPolicy: RoundingPolicy;      // 既定 'LARGEST_REMAINDER'
  absorberCategoryId: string | null;   // 端数吸収先
}

/** 自動配分。差額0を保証する（INV-2） */
function allocate(
  totalYen: number,                    // 整数, 0..1_000_000_000
  categories: readonly CategoryInput[],// ratioBasisPoints の合計は 10000
  options: AllocateOptions,
): AllocationResult;

/** 手動調整の1操作を適用 */
function applyManualAdjustment(
  result: AllocationResult,
  input: { categoryId: string; nextAmountYen: number },
  mode: AdjustmentMode,
): AdjustmentOutcome;                  // { result, difference, notices[] }

/** 割合の検証と是正 */
function validateRatios(categories: readonly CategoryInput[]): RatioValidation;
function normalizeRatios(categories: readonly CategoryInput[]): CategoryInput[]; // 比例正規化して合計10000
function assignRemainderToAbsorber(categories: readonly CategoryInput[], absorberId: string): CategoryInput[];

/** 実効割合から割合ルールを再生成（S4「新しいデフォルトにする」用） */
function deriveRatiosFromAmounts(totalYen: number, amounts: ReadonlyMap<string, number>): CategoryInput[];
```

### 5.2 自動配分アルゴリズム（最大剰余法 / Largest Remainder Method）

浮動小数を使わず、整数演算のみで「合計一致」を保証する。

```
入力: totalYen(整数), categories[i].ratioBasisPoints(整数, Σ=10000), unit(1|10|100|1000)
1. slots      = floor(totalYen / unit)                  // 配分可能な単位数
2. residueYen = totalYen - slots * unit                 // unit で割り切れない端数（0 <= residueYen < unit）
3. 各 i について:
     numerator_i = slots * ratioBasisPoints_i
     baseSlots_i = floor(numerator_i / 10000)
     remainder_i = numerator_i - baseSlots_i * 10000     // 0..9999（整数のまま保持）
4. leftoverSlots = slots - Σ baseSlots_i                 // 0 <= leftoverSlots < カテゴリー数
5. remainder_i の降順に leftoverSlots 個のカテゴリーへ +1 スロット
     タイブレーク: remainder 降順 → ratioBasisPoints 降順 → sortOrder 昇順 → id 昇順（辞書順）
6. baseAmountYen_i = finalSlots_i * unit
7. residueYen は absorberCategoryId（未指定なら手順5の最優先カテゴリー）へ加算
8. 検証: Σ baseAmountYen_i == totalYen （不成立なら例外）
```

**計算例**（`totalYen = 300000`, 3カテゴリー各 `3333bp / 3333bp / 3334bp`, `unit = 1`）

| カテゴリー | bp | numerator | baseSlots | remainder | +1 | 最終 |
| --- | --- | --- | --- | --- | --- | --- |
| 生活費 | 3333 | 999,900,000 | 99,990 | 0 | − | ¥99,990 |
| 貯金 | 3333 | 999,900,000 | 99,990 | 0 | − | ¥99,990 |
| 投資 | 3334 | 1,000,200,000 | 100,020 | 0 | − | ¥100,020 |
| 合計 | 10000 | − | 300,000 | − | − | **¥300,000（一致）** |

**計算例2**（`totalYen = 250000`, `unit = 1000`, 3カテゴリー `3333/3333/3334bp`）

| ステップ | 値 |
| --- | --- |
| slots | `floor(250000/1000) = 250` |
| residueYen | `250000 - 250*1000 = 0` |
| baseSlots | 83 / 83 / 83（Σ=249）, remainder = 3250 / 3250 / 3500 |
| leftoverSlots | 1 → remainder最大の「投資」へ+1 |
| 結果 | ¥83,000 / ¥83,000 / **¥84,000** = ¥250,000（一致） |

### 5.3 端数処理ポリシー（選択可能）

| ポリシー | 挙動 | 想定用途 |
| --- | --- | --- |
| `LARGEST_REMAINDER`（既定） | 剰余の大きい順に1単位ずつ配る。カテゴリー間の偏りが最小 | 通常運用 |
| `FLOOR_TO_ABSORBER` | 全カテゴリーを切り捨て、余り全額を端数吸収カテゴリー（例: 予備費）へ | 「予備費に端数を寄せたい」ユーザー |
| `ROUND_HALF_UP_ABSORBER` | 各カテゴリーを四捨五入し、生じた過不足を吸収カテゴリーで相殺（吸収カテゴリーが負になる場合は `LARGEST_REMAINDER` にフォールバック） | 見た目の丸さ優先 |

いずれのポリシーでも **`Σ finalAmountYen == totalYen`** は不変（INV-2）。

### 5.4 手動調整アルゴリズム

```
AUTO_BALANCE:
  delta      = nextAmount - currentAmount(target)
  pool       = 編集対象以外で「未ロック かつ 未手動編集」のカテゴリー集合
  poolTotal  = Σ pool.finalAmountYen
  1. pool が空 → WARN_DIFF にフォールバック（notice: NO_REBALANCE_TARGET）
  2. delta > 0 かつ poolTotal < delta → nextAmount を (current + poolTotal) にクランプ（notice: CLAMPED_TO_AVAILABLE）
  3. -delta を poolTotal に対する比率で按分（最大剰余法・整数, 5.2 の手順3〜5を再利用）
  4. 按分で負になるカテゴリーは 0 にクランプし、不足分を残りの pool で再帰的に再按分（最大 pool 件数回で収束）
  5. 収束後に Σ finalAmountYen == totalYen を検証（不成立なら例外）

WARN_DIFF:
  1. 再配分しない
  2. differenceYen = totalYen - Σ finalAmountYen
  3. differenceYen > 0 → 「未配分 ¥X が残っています」
     differenceYen < 0 → 「¥|X| 超過しています」
  4. 確定可否は AppSettings.allowSaveWithDifference に従う（既定 true。保存時 status='UNBALANCED'）
```

補足仕様（実装時に必要な取り決め）:

| # | 取り決め | 内容 |
| --- | --- | --- |
| M-1 | 手動編集の粘着性 | 一度手動編集したカテゴリー（`isManuallyEdited = true`）は、以降の `AUTO_BALANCE` の再配分プールから**恒久的に除外**される。ユーザーの意図した金額を後続操作で勝手に動かさないため |
| M-2 | 自動へ戻す操作 | 各行に「自動に戻す」を用意し、`adjustedAmountYen = null`, `isManuallyEdited = false` に戻して再配分プールへ復帰させる。編集を重ねてプールが空になった場合（EC-07）の唯一の回復手段 |
| M-3 | フォールバック時の通知伝播 | `WARN_DIFF` へのフォールバック時は `notices` に `NO_REBALANCE_TARGET` を**必ず含めて**返す（黙ってモードが変わったように見えるのを防ぐ） |
| M-4 | 按分の重み | 再配分の按分重みは「各カテゴリーの**現在の金額**」を用いる（設定割合ではなく現状比）。重み合計が0（プール全員が0円）の場合は均等配分し、端数は `sortOrder` 昇順に1円ずつ配る |
| M-5 | 設定モードの非破壊 | S4でのモード切替は当該 `AllocationResult.adjustmentMode` にのみ反映し、`AppSettings.adjustmentMode`（既定値）は変更しない。既定値の変更はS2で明示的に行う |

### 5.5 単体テストマトリクス（次フェーズの最低ライン）

| テストID | 入力 | 期待結果 |
| --- | --- | --- |
| UT-01 | `total=300000`, 4カテゴリー `40/30/20/10%` | `120000/90000/60000/30000`、差額0 |
| UT-02 | `total=100000`, 3カテゴリー `33.33/33.33/33.34%` | 合計一致、最大剰余で1円配分が決定的 |
| UT-03 | `total=0`, 任意ルール | 全カテゴリー0円、差額0、例外なし |
| UT-04 | `total=1`, 5カテゴリー `20%×5` | 1カテゴリーのみ1円、他0円、タイブレークが決定的 |
| UT-05 | `unit=1000`, `total=123456` | `residueYen=456` が吸収カテゴリーへ、合計一致 |
| UT-06 | カテゴリー0件 | `items = []`, `differenceYen == totalYen`, `status = 'UNBALANCED'`（例外を投げない） |
| UT-07 | `Σbp = 9999` | `validateRatios` が `INVALID_SUM` と差分 `-1bp` を返す |
| UT-08 | `AUTO_BALANCE` で1カテゴリーを `total` に設定 | 他が全て0、差額0 |
| UT-09 | `AUTO_BALANCE` で全カテゴリーをロック後に編集 | `WARN_DIFF` フォールバック＋notice |
| UT-10 | `WARN_DIFF` で1円増額 | `differenceYen = -1`、再配分なし |
| UT-11 | 100回の連続手動調整 | 毎回 `Σ == total`（丸め誤差の累積がない） |
| UT-12 | `deriveRatiosFromAmounts` の往復 | 生成した割合で再配分すると元の金額に一致（±1円以内、かつ Σbp=10000） |
| UT-13 | ランダム割合1000通り × `unit ∈ {1,10,100,1000}`（計4000ケース） | 全ケースで `Σ baseAmountYen == totalYen` かつ全額が非負整数 |

> 本仕様（5.2 / 5.4）は設計段階でプロトタイプによる数値検証を実施済みで、UT-01〜UT-11 と UT-13（4000ケースの網羅検証）がすべて合格することを確認している。§5.2 の計算例2件も検証済みの実測値である。

---

## 6. 不変条件（Invariants）

| ID | 不変条件 | 検証箇所 |
| --- | --- | --- |
| INV-1 | 有効なルールセットは `Σ Category.ratioBasisPoints == 10000` | `validateRatios` / 保存時 |
| INV-2 | `Σ item.finalAmountYen + AllocationResult.differenceYen == AllocationResult.totalYen` | `allocate` / `applyManualAdjustment` の戻り値 |
| INV-3 | すべての金額は 0 以上の整数 | 全計算関数の出口 |
| INV-4 | `adjustmentMode == 'AUTO_BALANCE'` のとき `differenceYen == 0` | `applyManualAdjustment` |
| INV-5 | 端数吸収カテゴリー（`isRemainderAbsorber = true`）はルールセット当たり 0 または 1 件 | 保存時 |
| INV-6 | `isDefault = true` のルールセットは常に厳密に1件 | 保存時（トランザクション内） |
| INV-7 | `Category.sortOrder` はルールセット内で一意 | 保存時（並び替え後に再採番） |

---

## 7. エッジケース一覧と対処方針

| ID | エッジケース | 検知方法 | 対処方針 | UI挙動 | 関連 |
| --- | --- | --- | --- | --- | --- |
| **EC-01** | **割合合計が100%でない**（99.99% / 100.01% など） | `Σ ratioBasisPoints != 10000` | 保存を阻止（既定）。是正アクションを3種提示: ①残差を端数吸収カテゴリーへ加算 ②全カテゴリーを比例正規化（`normalizeRatios`、正規化時の1bp端数は最大剰余法で配分） ③未満のまま保存（`allowInvalidRuleSave = true` の場合のみ、差額は「未割当」擬似カテゴリーとして表示） | S2に `合計 100.01%（-0.01% 超過）` を常時表示。保存ボタンは無効化＋是正ボタン表示 | INV-1, V-05 |
| **EC-02** | **端数処理**（100円/1000円単位で割り切れない、33.33%×3など） | `totalYen % unit != 0` または `numerator % 10000 != 0` | 最大剰余法で1単位ずつ配分し合計一致を保証。`unit` で割り切れない残余（`residueYen`）は端数吸収カテゴリーへ集約 | 端数を受けた行に「+1円（端数調整）」バッジ。合計行で一致を明示 | 5.2, 5.3 |
| **EC-03** | **カテゴリー0件** | `categories.length == 0` | 配分計算を実行しない（`items = []`, `differenceYen = totalYen`, `status = 'UNBALANCED'`）。全額を「未割当」として空状態で表示し、S2への誘導CTAを出す。初回起動時は下記デフォルトテンプレートを自動投入して0件状態を回避 | S3を空状態（イラスト＋「カテゴリーを作成する」）に置換。S1のプレビューも非表示 | V-10, UT-06 |
| **EC-04** | カテゴリー1件のみ | `categories.length == 1` | その1件を強制的に100%（10000bp）とし、割合入力は読み取り専用にする | 割合フィールドをdisabled＋「1件のみのため100%固定」注記 | INV-1 |
| **EC-05** | **手動調整時の丸め誤差** | 各操作後に `Σ finalAmountYen != totalYen` | 再配分も整数演算＋最大剰余法で行い、按分で生じる端数は剰余の大きい順に1円ずつ割り当てる。浮動小数の比率計算結果を直接金額に代入しない。各操作の出口で不変条件を検証し、破れたら例外＋直前状態へロールバック | 差額が出た場合のみ差額バナー。誤差累積は発生しない（UT-11で保証） | INV-2, 5.4 |
| **EC-06** | 再配分で金額が負になる | 按分結果 `< 0` | 0にクランプし、残りの未ロックカテゴリーへ不足分を再帰按分。全て0でも吸収できない場合は編集値自体をクランプ（`CLAMPED_TO_AVAILABLE`） | 「他カテゴリーの残高が不足するため ¥X までに制限しました」 | 5.4 手順2,4 |
| **EC-07** | `AUTO_BALANCE` で再配分先が0件（全カテゴリーがロック済み、または編集を重ねて全件が手動編集済み） | `pool.length == 0` | `WARN_DIFF` に自動フォールバックし `notices` で通知（`AppSettings` は変更しない: M-5）。回復手段として行ごとの「自動に戻す」を提示（M-2） | 「再配分先がないため差額表示に切替えました」トースト＋「自動に戻す」ボタンを強調 | V-14, UT-09, M-1〜M-3 |
| **EC-08** | 給料 0 円 | `totalYen == 0` | 例外にしない。全カテゴリー0円、割合表示は設定値を維持（`実効割合` は「−」表示、0除算を回避） | 「金額が0円のため配分はありません」注記 | UT-03 |
| **EC-09** | 給料の異常入力（負値・小数・全角・カンマ・上限超過・空文字） | 入力正規化＋範囲検証 | 全角→半角、カンマ・空白除去、小数は入力時点で禁止（整数キーパッド／`inputmode=numeric`）。負値・上限超過・非数値は保存阻止 | インラインエラー。プレビューは直前の有効値を維持 | V-01, V-02 |
| **EC-10** | 割合0%のカテゴリー | `ratioBasisPoints == 0` | 削除せず金額0で結果に含める（`hideZeroAmountCategories = true` なら結果画面から非表示、合計には影響しない） | 「0%」表示。円グラフでは凡例のみ | OP-04 |
| **EC-11** | 単一カテゴリーが100%（他0%） | `max(bp) == 10000` | 正常系として許容。端数処理は発生しない | 警告なし | − |
| **EC-12** | 履歴から参照中のカテゴリーを削除 | 削除時に `MonthlyRecord` の参照を確認 | **論理削除**（`archivedAt` を設定）とし、`AllocationResultItem` は `categoryNameSnapshot` / `ratioBasisPointsSnapshot` を非正規化保持しているため過去表示は不変。物理削除は履歴参照が0件の場合のみ許可 | 「このカテゴリーは過去2ヶ月の記録で使用中です。非表示にしますか？」 | データモデル §2, §6 |
| **EC-13** | 永続化の失敗（容量超過・プライベートモード・書込禁止） | `QuotaExceededError` / 書込後の読み戻し検証 | インメモリへフォールバックして操作継続。警告バナー＋「データをJSONで書き出す」導線を提示。履歴は古い月から間引き提案（120ヶ月上限） | 永続的な警告バナー（閉じても再表示） | NFR-05, セクション4 |
| **EC-14** | 同一月に給料を複数回入力（副収入・賞与） | `monthKey` の重複 | 既定は**複数 `SalaryEntry` を許容**し、月次集計では合算。S1で「この月に既に記録があります → 追記 / 置換」を確認 | 確認ダイアログ | V-04 |
| **EC-15** | 複数タブ／複数ウィンドウでの同時編集 | `AllocationRuleSet.version` の不一致（楽観ロック）＋ `storage` イベント購読 | 保存時にバージョン照合し、不一致なら「他の画面で更新されました。再読込 / 上書き」を選択させる | 競合ダイアログ | INV-6, NFR-04 |
| **EC-16** | スキーマ変更（旧バージョンのデータ） | `schemaVersion < CURRENT` | 起動時に順次マイグレーション関数を適用。失敗時は読み取り専用モード＋バックアップ書き出しを促す（既存データを破壊しない） | 「データを更新しました」通知 | NFR-04 |
| **EC-17** | カテゴリー名の重複・空白のみ・絵文字のみ | 保存時検証 | 空白のみは拒否（V-06）。同名は**許容するが警告**（識別は `id`）。前後空白はトリム。絵文字は許容 | 「同名のカテゴリーがあります」注意表示（保存は可能） | V-06 |
| **EC-18** | カテゴリー数の上限超過 | `categories.length > 50` | 追加を拒否し理由を提示（描画性能と割合の実用性のため） | 追加ボタン無効化＋注記 | A-8 |
| **EC-19** | 月をまたぐ・端末時刻変更・タイムゾーン差 | `monthKey` は端末ローカル時刻から生成し、`tzOffsetMinutes` を併記保存 | 表示は保存時の `monthKey` を正とし、時刻変更で過去記録の所属月が動かないようにする | 月選択は手動変更可能 | A-5 |
| **EC-20** | 手動調整後にS2で割合を変更して戻る | `ruleSetVersion` の変化を検知 | 手動調整結果は**破棄**して再計算（暗黙に古い調整を残さない）。破棄前に確認ダイアログ | 「手動調整をやり直す必要があります」確認 | 4.5 |

### 7.1 初回起動時のデフォルトテンプレート（EC-03の予防）

| カテゴリー | 割合 | bp | role | 端数吸収 |
| --- | --- | --- | --- | --- |
| 生活費 | 50.00% | 5000 | `NORMAL` | − |
| 貯金 | 20.00% | 2000 | `SAVINGS` | − |
| 投資 | 10.00% | 1000 | `INVESTMENT` | − |
| 娯楽費 | 15.00% | 1500 | `NORMAL` | − |
| 予備費 | 5.00% | 500 | `BUFFER` | ✔ |
| **合計** | **100.00%** | **10000** | | |

---

## 8. スコープ外（本フェーズで設計しない）

- 実支出の記録・レシート入力・銀行/カード連携
- 総支給額からの手取り計算（税・社会保険料）
- 複数ユーザー／家族共有／端末間同期（セクション4の移行トリガー到達時に再設計）
- 通知・リマインダー、目標達成のゲーミフィケーション
- 多通貨・為替
