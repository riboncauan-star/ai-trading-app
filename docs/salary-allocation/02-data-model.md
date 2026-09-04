# セクション2: データモデル定義書 — 給料%自動配分家計簿アプリ

- ドキュメントID: `SAB-DM-001`
- 対応要件: `SAB-REQ-001`（セクション1）
- 前提: 永続化方式は未確定（セクション4）。本モデルは**方式非依存の論理モデル**として定義し、各方式へのマッピングを§8に示す。

---

## 0. 共通の型規約

| 型名 | 実体 | 値域・形式 | 備考 |
| --- | --- | --- | --- |
| `Id` | string | ULID 26文字 `^[0-9A-HJKMNP-TV-Z]{26}$` | 生成時刻順にソート可能。UUIDv4（36文字）も許容するが混在は禁止 |
| `Yen` | number（整数） | `0 <= v <= 1_000_000_000`, `Number.isInteger(v) === true` | **小数円は存在しない**。加減算のみで扱う |
| `SignedYen` | number（整数） | `-1_000_000_000 <= v <= 1_000_000_000` | 差額など符号を持つ金額 |
| `BasisPoints` | number（整数） | `0 <= v <= 10000`（1bp = 0.01%） | 割合の**唯一の永続化表現** |
| `Percent` | number | `0 <= v <= 100`、小数第2位まで | **派生値**（`BasisPoints / 100`）。永続化しない |
| `MonthKey` | string | `^\d{4}-(0[1-9]\|1[0-2])$` 例: `2026-09` | 端末ローカル時刻から生成（前提 A-5） |
| `IsoDateTime` | string | RFC3339 / ISO 8601 例: `2026-09-04T13:05:00+09:00` | ミリ秒は任意 |
| `ColorToken` | string | 列挙12値: `slate` `red` `orange` `amber` `lime` `green` `teal` `cyan` `blue` `violet` `pink` `rose` | テーマ非依存。HEX直接保存は禁止 |

**割合を `BasisPoints`（整数）で保持する理由**: `0.1 + 0.2 !== 0.3` に代表される二進浮動小数の誤差により「合計100%」の厳格な判定と再現性のある端数配分が不可能になるため。UIは `Percent`（`bp/100`, 小数2桁）で入出力し、入力時に `Math.round(percent * 100)` で bp へ変換する。

---

## 1. エンティティ関連図（ER）

```mermaid
erDiagram
    APP_SETTINGS ||--|| ALLOCATION_RULE_SET : "defaultRuleSetId"
    ALLOCATION_RULE_SET ||--o{ CATEGORY : "1ルールセットに0..50件"
    SALARY_ENTRY ||--o| ALLOCATION_RESULT : "1入力に0..1結果"
    ALLOCATION_RULE_SET ||--o{ ALLOCATION_RESULT : "適用元(version付き)"
    ALLOCATION_RESULT ||--o{ ALLOCATION_RESULT_ITEM : "1結果にカテゴリー件数分"
    CATEGORY ||--o{ ALLOCATION_RESULT_ITEM : "参照(スナップショット付き)"
    MONTHLY_RECORD ||--|| ALLOCATION_RESULT : "確定結果を1件参照"
```

---

## 2. `AppSettings`（アプリ設定・シングルトン）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `'singleton'` | ✔ | `'singleton'` | 固定文字列。レコードは常に1件 | 主キー |
| 2 | `schemaVersion` | number（整数） | ✔ | `1` | `>= 1` | マイグレーション判定用（EC-16） |
| 3 | `currency` | enum | ✔ | `'JPY'` | `'JPY'` のみ（MVP） | 前提 A-3 |
| 4 | `roundingUnit` | enum(number) | ✔ | `1` | `1 \| 10 \| 100 \| 1000` | 配分金額の最小単位（EC-02） |
| 5 | `roundingPolicy` | enum | ✔ | `'LARGEST_REMAINDER'` | `'LARGEST_REMAINDER' \| 'FLOOR_TO_ABSORBER' \| 'ROUND_HALF_UP_ABSORBER'` | 端数処理方式（要件§5.3） |
| 6 | `adjustmentMode` | enum | ✔ | `'AUTO_BALANCE'` | `'AUTO_BALANCE' \| 'WARN_DIFF'` | 手動調整の既定モード（FR-04） |
| 7 | `defaultRuleSetId` | `Id` | ✔ | 初回投入テンプレートのid | `AllocationRuleSet.id` に存在（FK, ON DELETE RESTRICT） | FR-06 |
| 8 | `allowSaveWithDifference` | boolean | ✔ | `true` | − | `WARN_DIFF` で差額≠0のまま確定を許すか（V-15） |
| 9 | `allowInvalidRuleSave` | boolean | ✔ | `false` | − | 割合合計≠100%のまま保存を許すか（EC-01） |
| 10 | `hideZeroAmountCategories` | boolean | ✔ | `false` | − | 0円カテゴリーを結果画面で隠す（EC-10） |
| 11 | `historyEnabled` | boolean | ✔ | `true` | − | 月次履歴保存（OP-01）の有効化 |
| 12 | `historyRetentionMonths` | number（整数） | ✔ | `120` | `1 <= v <= 600` | 保持月数の上限（EC-13） |
| 13 | `updatedAt` | `IsoDateTime` | ✔ | 現在時刻 | − | 最終更新 |

制約: シングルトン（`id = 'singleton'` の一意制約）。`defaultRuleSetId` が指す先が存在しない場合は起動時にテンプレートを再投入して自己修復する。

---

## 3. `AllocationRuleSet`（振り分けルールセット）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `Id` | ✔ | 自動生成 | 一意（PK） | − |
| 2 | `name` | string | ✔ | `'標準ルール'` | 1〜30文字、トリム後非空 | 表示名 |
| 3 | `isDefault` | boolean | ✔ | `true` | **全レコード中で `true` は厳密に1件**（INV-6） | 次回入力時に適用される（FR-06） |
| 4 | `version` | number（整数） | ✔ | `1` | `>= 1`、保存ごとに +1 | 楽観ロック（EC-15）／結果のスナップショット照合 |
| 5 | `absorberCategoryId` | `Id \| null` | ✔ | 予備費カテゴリーのid | `Category.id` に存在し、かつ同一 `ruleSetId` に属する。`null` 可 | 端数吸収先（EC-02, INV-5） |
| 6 | `ratioSumBasisPoints` | number（整数） | 派生 | − | `= Σ categories[].ratioBasisPoints`、値域 `0..500000` | 保存しない派生値（都度計算） |
| 7 | `status` | enum | 派生 | − | `'VALID'`（`ratioSumBasisPoints == 10000`）／`'INVALID_SUM'`／`'EMPTY'`（カテゴリー0件） | S2の保存可否判定に使用 |
| 8 | `createdAt` | `IsoDateTime` | ✔ | 現在時刻 | − | − |
| 9 | `updatedAt` | `IsoDateTime` | ✔ | 現在時刻 | `>= createdAt` | − |

制約:
- `categories` は 0〜50 件（前提 A-8, V-08）。0件は `status = 'EMPTY'` として扱い、配分計算を実行しない（EC-03）。
- ルールセットは複数保持可能（将来の「ボーナス用ルール」等の拡張余地）。MVPのUIは1件のみを露出する。

---

## 4. `Category`（配分カテゴリー）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `Id` | ✔ | 自動生成 | 一意（PK） | 履歴からの参照キー |
| 2 | `ruleSetId` | `Id` | ✔ | − | `AllocationRuleSet.id` に存在（FK, ON DELETE CASCADE） | 所属ルールセット |
| 3 | `name` | string | ✔ | − | **1〜20文字**、トリム後非空、改行不可、絵文字許容。同名は許容するが警告（EC-17） | 例: 生活費／貯金／投資／娯楽費／予備費 |
| 4 | `ratioBasisPoints` | `BasisPoints` | ✔ | `0` | **0以上10000以下の整数。同一ルールセット内の全カテゴリー合計 = 10000**（INV-1） | 割合の正データ |
| 5 | `ratio` | `Percent` | 派生 | − | **0以上100以下（小数第2位まで）、全カテゴリー合計 = 100**、`= ratioBasisPoints / 100` | 表示・入力用。永続化しない |
| 6 | `sortOrder` | number（整数） | ✔ | 追加順 | `0 <= v <= 999`、ルールセット内で一意（INV-7）。並び替え後に0起点で再採番 | 表示順 |
| 7 | `colorToken` | `ColorToken` | ✔ | パレットから循環割当 | 列挙12値 | 円グラフ・バッジ色（OP-04） |
| 8 | `iconToken` | `string \| null` | ✔ | `null` | 1〜32文字の識別子、または `null` | 任意のアイコン |
| 9 | `role` | enum | ✔ | `'NORMAL'` | `'NORMAL' \| 'SAVINGS' \| 'INVESTMENT' \| 'BUFFER'` | 集計・グラフの分類用。ロジックには影響しない |
| 10 | `isRemainderAbsorber` | boolean | ✔ | `false` | 同一ルールセット内で `true` は**0または1件**（INV-5）。`AllocationRuleSet.absorberCategoryId` と一致 | 端数の集約先（EC-02） |
| 11 | `isLockedByDefault` | boolean | ✔ | `false` | − | S4で初期状態からロック（再配分対象外）にする |
| 12 | `monthlyBudgetYen` | `Yen \| null` | ✔ | `null` | `0 <= v <= 1_000_000_000` または `null` | 予算対比（OP-03）用。未設定は `null` |
| 13 | `archivedAt` | `IsoDateTime \| null` | ✔ | `null` | `null` = 有効、値あり = 論理削除済み | **論理削除**（EC-12）。`archivedAt != null` は配分計算から除外 |
| 14 | `createdAt` | `IsoDateTime` | ✔ | 現在時刻 | − | − |
| 15 | `updatedAt` | `IsoDateTime` | ✔ | 現在時刻 | `>= createdAt` | − |

制約と挙動:
- **削除**: 既定は論理削除（`archivedAt` 設定）。物理削除は当該 `categoryId` を参照する `AllocationResultItem` が0件の場合のみ許可。
- **除外規則**: `archivedAt != null` のカテゴリーは `Σ ratioBasisPoints == 10000` の判定対象から除外され、削除時には残り割合の是正フロー（EC-01）が起動する。
- カテゴリーが1件のみの場合、`ratioBasisPoints` は `10000` に固定され編集不可（EC-04）。

---

## 5. `SalaryEntry`（手取り給料入力）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `Id` | ✔ | 自動生成 | 一意（PK） | − |
| 2 | `monthKey` | `MonthKey` | ✔ | 当月 | `^\d{4}-(0[1-9]\|1[0-2])$`、年は `2000..2099` | 対象月。**一意制約は張らない**（同月複数入力を許容: EC-14） |
| 3 | `netIncomeYen` | `Yen` | ✔ | − | **0以上1,000,000,000以下の整数**。負値・小数・非数値は拒否（EC-09） | 手取り額。配分の総額 |
| 4 | `memo` | `string \| null` | ✔ | `null` | 0〜100文字、または `null` | 「9月給与」「賞与」等 |
| 5 | `source` | enum | ✔ | `'MANUAL'` | `'MANUAL'`（MVP）。将来 `'IMPORT'` | 入力経路 |
| 6 | `inputAt` | `IsoDateTime` | ✔ | 現在時刻 | − | 入力時刻 |
| 7 | `tzOffsetMinutes` | number（整数） | ✔ | 端末値 | `-720 <= v <= 840` | 端末TZ（EC-19） |
| 8 | `createdAt` | `IsoDateTime` | ✔ | 現在時刻 | − | − |
| 9 | `updatedAt` | `IsoDateTime` | ✔ | 現在時刻 | `>= createdAt` | − |

---

## 6. `AllocationResult`（配分結果）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `Id` | ✔ | 自動生成 | 一意（PK） | − |
| 2 | `salaryEntryId` | `Id` | ✔ | − | `SalaryEntry.id` に存在（FK, ON DELETE CASCADE）。**一意**（1入力に1結果） | 起点の給料入力 |
| 3 | `ruleSetId` | `Id` | ✔ | − | `AllocationRuleSet.id` に存在（FK, ON DELETE SET NULL 相当の耐性を持つ） | 適用したルール |
| 4 | `ruleSetVersion` | number（整数） | ✔ | − | `>= 1`。適用時点の `AllocationRuleSet.version` | 再計算必要性の判定（EC-20） |
| 5 | `totalYen` | `Yen` | ✔ | − | 計算時点の `SalaryEntry.netIncomeYen` と一致（不一致なら再計算が必要） | 配分総額 |
| 6 | `roundingUnit` | enum(number) | ✔ | 設定値のコピー | `1 \| 10 \| 100 \| 1000` | 計算時設定のスナップショット |
| 7 | `roundingPolicy` | enum | ✔ | 設定値のコピー | §2-5と同じ列挙 | 同上（再現性のため必須） |
| 8 | `adjustmentMode` | enum | ✔ | 設定値のコピー | `'AUTO_BALANCE' \| 'WARN_DIFF'` | 調整時に適用されたモード |
| 9 | `allocatedSumYen` | `Yen` | 派生 | − | `= Σ items[].finalAmountYen` | 検証用 |
| 10 | `differenceYen` | `SignedYen` | ✔ | `0` | `= totalYen - allocatedSumYen`。**`AUTO_BALANCE` では常に0**（INV-4）。正=未配分、負=超過 | 差額（EC-03のカテゴリー0件時は `= totalYen`） |
| 11 | `status` | enum | ✔ | `'BALANCED'` | `'BALANCED'`（`differenceYen == 0`）／`'UNBALANCED'` | 確定時の警告判定（V-11） |
| 12 | `isManuallyAdjusted` | boolean | ✔ | `false` | `true` なら `items` に `isManuallyEdited = true` が1件以上存在 | S4を経たか |
| 13 | `isConfirmed` | boolean | ✔ | `false` | `true` で履歴確定（OP-01の対象） | S3の「確定」で `true` |
| 14 | `computedAt` | `IsoDateTime` | ✔ | 現在時刻 | − | 自動計算時刻 |
| 15 | `updatedAt` | `IsoDateTime` | ✔ | 現在時刻 | `>= computedAt` | 手動調整の反映時刻 |

不変条件: `Σ items[].finalAmountYen + differenceYen == totalYen`（INV-2）。永続化の直前と読み込みの直後に検証する。

---

## 7. `AllocationResultItem`（カテゴリー別配分明細）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `Id` | ✔ | 自動生成 | 一意（PK） | − |
| 2 | `resultId` | `Id` | ✔ | − | `AllocationResult.id` に存在（FK, ON DELETE CASCADE） | 親結果 |
| 3 | `categoryId` | `Id` | ✔ | − | `Category.id`。**参照先が論理削除・物理削除されても本項目は保持**（弱参照） | 突合キー（前月比較 OP-02） |
| 4 | `categoryNameSnapshot` | string | ✔ | − | 1〜20文字。計算時の `Category.name` を複製 | 履歴表示の不変性（EC-12） |
| 5 | `ratioBasisPointsSnapshot` | `BasisPoints` | ✔ | − | 0以上10000以下の整数。同一 `resultId` 内の合計 = 10000（カテゴリー0件時を除く） | 計算時の設定割合 |
| 6 | `colorTokenSnapshot` | `ColorToken` | ✔ | − | 列挙12値 | グラフ色の不変性（OP-04） |
| 7 | `sortOrderSnapshot` | number（整数） | ✔ | − | `0 <= v <= 999` | 表示順の不変性 |
| 8 | `baseAmountYen` | `Yen` | ✔ | − | 0以上の整数。`allocate()` の自動計算値（端数配分後） | 自動配分額 |
| 9 | `remainderAdjustmentYen` | `SignedYen` | ✔ | `0` | ポリシー別に値域が異なる。`LARGEST_REMAINDER`: `0` または `roundingUnit`（吸収カテゴリーのみ、さらに残余 `residueYen`（`0..roundingUnit-1`）を加算）／`FLOOR_TO_ABSORBER`: 吸収カテゴリー以外は `0`、吸収カテゴリーは `0 <= v <= roundingUnit * カテゴリー数`／`ROUND_HALF_UP_ABSORBER`: 吸収カテゴリーは負値を取りうる（`abs(v) <= roundingUnit * カテゴリー数`）。**いずれの場合も `Σ remainderAdjustmentYen == totalYen - Σ 切り捨て額`** | 端数配分で加減された額。UIバッジ表示用（EC-02） |
| 10 | `adjustedAmountYen` | `Yen \| null` | ✔ | `null` | 0以上の整数、`<= AllocationResult.totalYen`、または `null`（未調整） | 手動調整値（FR-04） |
| 11 | `finalAmountYen` | `Yen` | 派生 | − | `= adjustedAmountYen ?? baseAmountYen`、**0以上の整数**（INV-3） | 最終配分額 |
| 12 | `effectiveRatio` | `Percent \| null` | 派生 | − | `= round(finalAmountYen / totalYen * 10000) / 100`（小数第2位）。`totalYen == 0` のとき `null`（0除算回避: EC-08） | 実効割合。設定割合と併記（FR-03） |
| 13 | `isLocked` | boolean | ✔ | `Category.isLockedByDefault` | − | `AUTO_BALANCE` の再配分対象外にする |
| 14 | `isManuallyEdited` | boolean | ✔ | `false` | `true` のとき `adjustedAmountYen != null` | `AUTO_BALANCE` の再配分プールから恒久的に除外する条件（要件 M-1）。行ごとの「自動に戻す」で `adjustedAmountYen = null` と同時に `false` へ戻す（要件 M-2） |

制約: 同一 `resultId` 内で `categoryId` は一意。

---

## 8. `MonthlyRecord`（月次履歴・任意機能 OP-01）

| # | フィールド | 型 | 必須 | 既定値 | 値域・制約 | 説明 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `id` | `Id` | ✔ | 自動生成 | 一意（PK） | − |
| 2 | `monthKey` | `MonthKey` | ✔ | − | **一意制約**（1月1レコード） | 集計対象月 |
| 3 | `resultIds` | `Id[]` | ✔ | `[]` | 1〜31件、各要素は `AllocationResult.id`（`isConfirmed = true`） | 同月複数入力の合算（EC-14） |
| 4 | `totalIncomeYen` | `Yen` | ✔ | − | `= Σ 対象resultのtotalYen`、0以上の整数 | 月間手取り合計 |
| 5 | `categoryTotals` | `Array<{ categoryId: Id; nameSnapshot: string; amountYen: Yen; ratioBasisPoints: BasisPoints }>` | ✔ | `[]` | 0〜50件、`Σ amountYen + differenceYen == totalIncomeYen` | カテゴリー別合計 |
| 6 | `differenceYen` | `SignedYen` | ✔ | `0` | `= totalIncomeYen - Σ categoryTotals[].amountYen` | 未配分・超過 |
| 7 | `closedAt` | `IsoDateTime \| null` | ✔ | `null` | `null` = 編集可、値あり = 締め済み | 月締め |
| 8 | `createdAt` / `updatedAt` | `IsoDateTime` | ✔ | 現在時刻 | `updatedAt >= createdAt` | − |

派生ビュー（永続化しない）:
- **前月比較（OP-02）**: `MonthlyRecord(monthKey)` と `MonthlyRecord(prevMonthKey)` を `categoryId` で外部結合。前月に無いカテゴリーは `NEW`、当月に無いカテゴリーは `REMOVED` としてラベル付けし、差分は `deltaYen`（`SignedYen`）と `deltaRatioPoints`（`number`, 小数2桁, `-100..100`）で表現する。
- **予算対比（OP-03）**: `Category.monthlyBudgetYen` と `categoryTotals[].amountYen` の差分。`monthlyBudgetYen == null` のカテゴリーは対比対象外。

---

## 9. 永続化方式ごとのマッピング（詳細はセクション4）

| 論理エンティティ | localStorage（キー設計） | IndexedDB（ストア/インデックス） | バックエンドDB（テーブル） |
| --- | --- | --- | --- |
| `AppSettings` | `sab:v1:settings`（単一JSON） | store `settings`, key `'singleton'` | `app_settings`（1行、`user_id` 一意） |
| `AllocationRuleSet` + `Category` | `sab:v1:ruleset`（カテゴリーを埋め込んだ1JSON） | store `ruleSets` / `categories`（index: `ruleSetId`, `[ruleSetId+sortOrder]`） | `allocation_rule_sets` / `categories`（FK, `UNIQUE(rule_set_id, sort_order)`） |
| `SalaryEntry` | `sab:v1:salaries`（配列JSON） | store `salaryEntries`（index: `monthKey`） | `salary_entries`（index: `(user_id, month_key)`） |
| `AllocationResult` + `Item` | `sab:v1:results`（配列JSON、件数上限で間引き） | store `results` / `resultItems`（index: `resultId`, `categoryId`） | `allocation_results` / `allocation_result_items` |
| `MonthlyRecord` | `sab:v1:history`（配列JSON） | store `monthlyRecords`（unique index: `monthKey`） | `monthly_records`（`UNIQUE(user_id, month_key)`） |

すべてのキー/テーブルに `schemaVersion` を含め、`sab:v1:` のプレフィックスでバージョン境界を明示する（EC-16）。

---

## 10. リポジトリインターフェース（実装非依存の境界）

```ts
interface AllocationRepository {
  // 設定
  getSettings(): Promise<AppSettings>;
  saveSettings(patch: Partial<AppSettings>): Promise<AppSettings>;

  // ルール（FR-05, FR-06）
  getDefaultRuleSet(): Promise<RuleSetWithCategories>;   // 0件時は EMPTY 状態で返す
  saveRuleSet(input: SaveRuleSetInput & { expectedVersion: number }): Promise<RuleSetWithCategories>;
  // expectedVersion 不一致 → ConflictError（EC-15）

  // 給料（FR-01）
  createSalaryEntry(input: NewSalaryEntry): Promise<SalaryEntry>;
  listSalaryEntriesByMonth(monthKey: MonthKey): Promise<SalaryEntry[]>;

  // 結果（FR-02, FR-04）
  saveResult(result: AllocationResult): Promise<AllocationResult>;
  getResultBySalaryEntryId(id: Id): Promise<AllocationResult | null>;

  // 履歴（OP-01, OP-02）
  upsertMonthlyRecord(record: MonthlyRecord): Promise<MonthlyRecord>;
  listMonthlyRecords(range: { fromMonthKey: MonthKey; toMonthKey: MonthKey }): Promise<MonthlyRecord[]>;

  // 運用
  exportAll(): Promise<SerializedBackup>;   // EC-13 のバックアップ導線
  importAll(backup: SerializedBackup): Promise<void>;
  migrate(from: number, to: number): Promise<void>;      // EC-16
}
```

全メソッドを `Promise` で定義する理由: localStorage は同期APIだが、IndexedDB およびバックエンドDBは非同期であるため、**将来の差し替えでUI層のシグネチャを変えないため**（前提 A-2）。同期実装は `Promise.resolve()` でラップする。

---

## 11. 制約サマリ（実装時のアサーション一覧）

| # | 制約 | 対象 | 違反時 |
| --- | --- | --- | --- |
| C-01 | `Σ Category.ratioBasisPoints == 10000`（`archivedAt == null` のみ） | ルール保存 | `InvalidRatioSumError` + 是正UI（EC-01） |
| C-02 | `0 <= ratioBasisPoints <= 10000` かつ整数 | カテゴリー保存 | `ValidationError` |
| C-03 | 全金額が 0 以上の整数 | 全計算・保存 | `InvariantViolationError`（EC-05） |
| C-04 | `Σ finalAmountYen + differenceYen == totalYen` | 結果生成・調整・保存 | `InvariantViolationError` + 直前状態へロールバック |
| C-05 | `adjustmentMode == 'AUTO_BALANCE'` ⇒ `differenceYen == 0` | 手動調整 | `InvariantViolationError` |
| C-06 | `isDefault = true` のルールセットは厳密に1件 | ルール保存（トランザクション内） | `ConflictError` |
| C-07 | `isRemainderAbsorber = true` は0または1件 | ルール保存 | `ValidationError` |
| C-08 | `sortOrder` はルールセット内で一意 | ルール保存 | 保存時に0起点で自動再採番 |
| C-09 | `0 <= netIncomeYen <= 1_000_000_000` かつ整数 | 給料入力 | `ValidationError`（EC-09） |
| C-10 | カテゴリー数 0〜50 | カテゴリー追加 | 追加拒否（EC-18） |
| C-11 | `MonthlyRecord.monthKey` は一意 | 履歴 upsert | upsert（既存を更新） |
| C-12 | `expectedVersion == 現在のversion` | ルール保存 | `ConflictError`（EC-15） |
