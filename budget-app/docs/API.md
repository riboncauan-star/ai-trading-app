# API 仕様サマリー（次フェーズ UI 実装者向け）

給料自動%配分 家計簿アプリのコアロジック層の呼び出し方をまとめる。
実装は `budget-app/src/` にあり、UI は `src/index.ts` からのみ import すればよい。

```ts
import { computeAllocation, addCategory, DefaultRuleRepository } from '@budget-app/core';
```

## 0. 全体の約束事

- **金額は円の整数（`Yen`）、割合は bp の整数（`Bp`、`10000 = 100.00%`）。** 浮動小数は
  一切保持しない。UI がユーザーから受け取った `33.33` のような小数%は
  `percentToBp(33.33) → 3333` で境界で整数化する。
- **エラーは例外ではなく戻り値で返す。** すべての失敗し得る関数は
  `Result<T, DomainError>` を返すので、`try/catch` は不要。

```ts
const result = computeAllocation(netIncomeYen, items);
if (!result.ok) {
  showError(result.error.message);   // message は日本語のユーザー向け文言
  return;                            // result.error.code で分岐も可能
}
useAllocation(result.value);
```

- **警告（`warnings`）は成功時に返る。** 「値は変えずに提示すべき事項」と
  「自動調整を行った旨の通知」の両方が入る。`code` で分岐し、`message` を表示する。
- **変更系関数はすべてイミュータブル。** 引数の配列を書き換えず、新しい配列を返す。
  React の state にそのまま入れて差分レンダリングできる。
- **ドメイン層はフレームワーク非依存。** React / Vue / React Native から同じコードを呼べる。

### 共通の戻り値の型

| 型 | 内容 |
| --- | --- |
| `Result<T>` | `{ ok: true, value: T }` または `{ ok: false, error: DomainError }` |
| `DomainError` | `{ code: ErrorCode, message: string, details?: object }` |
| `DomainWarning` | `{ code: WarningCode, message: string, categoryId?: string, details?: object }` |

---

## 1. 振り分け計算モジュール（`src/domain/allocation.ts`）

### `computeAllocation(netIncomeYen, items, options?): Result<AllocationResult>`

手取り給料と割合配列から各カテゴリーの金額（円）を算出する。**このフェーズの主関数。**

- 引数
  - `netIncomeYen: number` — 手取り額（円）。`0 ≤ x ≤ 999,999,999` の整数。
  - `items: RuleItemInput[]` — `{ categoryId, ratioBp, sortOrder, minAmountYen?, maxAmountYen?, isLockedByDefault? }`
  - `options?: { roundingPolicy?: 'LARGEST_REMAINDER' | 'FLOOR_TO_FIRST' }` — 既定は `LARGEST_REMAINDER`
- 戻り値（成功時 `value`）
  - `lines: AllocationLine[]` — `sortOrder` 昇順。各行は
    `{ categoryId, ratioBp, calculatedAmountYen, adjustedAmountYen, isLocked, sortOrder, roundingDeltaYen }`
  - `allocatedTotalYen: number` — 明細の合計。**常に `netIncomeYen` に厳密一致する。**
  - `diffYen: number` — `netIncomeYen − allocatedTotalYen`。この関数の直後は常に `0`。
  - `roundingUnitsDistributed: number` — 端数として 1 円配った件数（`0 ≤ x < lines.length`）。
  - `roundingPolicy` — 適用された端数処理方式。
  - `warnings: DomainWarning[]` — `ZERO_NET_INCOME` / `CATEGORIES_EXCEED_NET_INCOME`。
- **割合合計が 100%（10000bp）でない場合は計算を実行せず `RATIO_SUM_MISMATCH` を返す。**
  `error.details` に `{ totalBp, expectedBp, diffBp, kind: 'SHORTAGE' | 'EXCESS' }` が入るので、
  「残り 10.00% が未配分」のような文言を UI で組み立てられる。
- 主なエラーコード

  | コード | 発生条件 | UI の推奨挙動 |
  | --- | --- | --- |
  | `RATIO_SUM_MISMATCH` | 割合合計 ≠ 100% | 結果画面へ遷移させず、設定画面で修正を促す |
  | `NO_CATEGORIES` | `items` が空 | 空状態画面（おすすめ 5 カテゴリー作成の導線）を表示 |
  | `INVALID_NET_INCOME` | 負数・小数・上限超過 | 入力欄直下にエラー文言。遷移させない |
  | `INVALID_RATIO` | `ratioBp` が範囲外・小数 | 該当行にエラー表示 |
  | `DUPLICATE_CATEGORY_ID` | 同一カテゴリーの重複指定 | 実装バグ。ログ送出 |
  | `INVALID_AMOUNT_BOUNDS` | 下限 > 上限 | 該当行にエラー表示 |
  | `UNSUPPORTED_ROUNDING_POLICY` | `FLOOR_TO_FIRST` を指定 | 設定を既定へ戻す |

```ts
const result = computeAllocation(300_000, [
  { categoryId: 'living', ratioBp: 5000, sortOrder: 0 },
  { categoryId: 'saving', ratioBp: 3000, sortOrder: 1 },
  { categoryId: 'investment', ratioBp: 2000, sortOrder: 2 },
]);
// → 150,000 / 90,000 / 60,000（合計 300,000、diffYen = 0）
```

### `validateRuleSet(items): RuleSetValidation`

保存前・遷移前の事前判定。`{ ok, totalBp, diffBp, errors }` を返す。
`computeAllocation` が内部で同じ検証を行うので、**UI は「結果画面へ進めるか」の
判定にのみ使えばよい**。エラーは 1 件目で打ち切らず全件返す。

### `sumRatioBp(items): number`

割合の合計（bp）。設定画面ヘッダの「合計 100.00%」表示に使う。

### `computeUnallocatedYen(netIncomeYen, items): number`

未配分額（円）。合計が 100% 未満なら正値、超過なら負値。
「残り 10.00%（¥30,000 未配分）」の金額部分に使う。

### `normalizeRatios(items): Result<RuleItemInput[]>`

割合を合計 10000bp へ按分正規化する（端数は最大剰余法）。
**利用者が「100% に自動調整」を承認したときにのみ呼ぶ。** アプリが勝手に補完してはならない。
合計が 0bp のときは `CANNOT_NORMALIZE_ZERO_TOTAL` を返す。

---

## 2. カテゴリー CRUD モジュール（`src/domain/categories.ts`）

状態を保持しない純粋関数群。UI が現在の `Category[]` を渡し、返ってきた
`mutation.categories` を次の状態として保持する（reducer と同じ使い方）。

すべての変更系関数は第 4 引数に `MutationContext`（`{ now, generateId }`）を取り、
省略時は現在時刻と ULID を使う。テストや再現が必要な場面では固定値を注入できる。

戻り値はすべて `Result<CategoryMutation>` で、`CategoryMutation` は次の 4 つを持つ。

| フィールド | 内容 |
| --- | --- |
| `categories` | 更新後の全件（アーカイブ済みを含む、`sortOrder` 昇順） |
| `changed` | 今回追加・変更された行のみ（差分描画・ログ記録用） |
| `totalRatioBp` | 未アーカイブの割合合計。`10000` でなければ結果画面へ遷移させない |
| `warnings` | `RATIO_SUM_NOT_100` / `CATEGORY_ARCHIVED` / `RATIO_REDISTRIBUTED` / `SINGLE_CATEGORY_RATIO_FORCED` |

### `listCategories(categories, options?): Category[]`

- 既定で未アーカイブのみを `sortOrder` 昇順で返す。`{ includeArchived: true }` で全件。
- `Result` ではなく配列を直接返す（失敗しないため）。元の配列は変更しない。

### `findCategory(categories, categoryId): Category | undefined`

ID で 1 件取得する。アーカイブ済みも検索対象。

### `addCategory(categories, input, context?): Result<CategoryMutation>`

- `input: { name, kind?, colorHex?, iconKey?, ratioBp?, minAmountYen?, maxAmountYen?, sortOrder?, id? }`
- 省略時の既定: `kind = 'CUSTOM'`、`colorHex` は kind 別既定色、`ratioBp = 0`、
  `sortOrder` は未アーカイブの末尾、`id` は ULID を自動生成。
- 名前は前後空白をトリムして保存する。
- **割合合計が 100% を超える追加もブロックしない**（保存は許可し `RATIO_SUM_NOT_100` 警告のみ）。
- エラー: `INVALID_CATEGORY_NAME`（空・21 文字以上）/ `DUPLICATE_CATEGORY_NAME` /
  `INVALID_COLOR_HEX` / `INVALID_RATIO` / `INVALID_AMOUNT_BOUNDS`。
- 名前の重複判定は未アーカイブ同士のみ。大文字小文字・全角半角の違いは同一名として扱う。

### `updateCategory(categories, categoryId, patch, context?): Result<CategoryMutation>`

- `patch` に指定したフィールドのみ更新し、未指定は現状維持。`iconKey: null` も反映される。
- 自分自身と同じ名前への更新は重複扱いにしない。
- エラー: `CATEGORY_NOT_FOUND` に加え `addCategory` と同じ検証エラー。

### `deleteCategory(categories, categoryId, options?, context?): Result<CategoryMutation>`

- 既定は**論理削除**。`isArchived = true` / `archivedAt` を設定し、`ratioBp` を 0 にして
  既定ルールから外す。過去の配分履歴は名称・色のスナップショットを持つため壊れない。
- `options.redistribution` で削除された割合の扱いを選ぶ。

  | 指定 | 挙動 | 削除後の合計 |
  | --- | --- | --- |
  | `{ kind: 'NONE' }`（既定） | 再配分しない | 100% を下回り `RATIO_SUM_NOT_100` 警告 |
  | `{ kind: 'PROPORTIONAL' }` | 残存カテゴリーへ現在比で按分（端数は最大剰余法） | 厳密に 100% |
  | `{ kind: 'TO_CATEGORY', categoryId }` | 指定カテゴリー 1 件へ全額加算 | 厳密に 100% |

- `options.physicalDelete: true` で配列から取り除く。**過去の履歴から参照されていないことを
  呼び出し側が確認したうえで指定する**（このモジュールは履歴を参照できない）。
- 残った未アーカイブが 1 件だけになった場合、その割合を 10000bp に強制し
  `SINGLE_CATEGORY_RATIO_FORCED` 警告を返す。
- エラー: `CATEGORY_NOT_FOUND` / `CATEGORY_ALREADY_ARCHIVED` /
  `INVALID_REDISTRIBUTION_TARGET`（宛先が存在しない・削除対象自身）/
  `INVALID_RATIO`（`TO_CATEGORY` で宛先が 100% を超える）。

```ts
// 「貯金」を削除し、その割合を残りへ按分して合計 100% を保つ
const result = deleteCategory(categories, 'saving', {
  redistribution: { kind: 'PROPORTIONAL' },
});
if (result.ok) setCategories(result.value.categories);
```

### `reorderCategories(categories, orderedIds, context?): Result<CategoryMutation>`

- `orderedIds` は並び替え後の順序で並んだ**未アーカイブ全件**の ID。
  現在の未アーカイブ集合と一致しなければ `INVALID_SORT_ORDER`。
- `sortOrder` を 0 から連番で振り直す。表示順は端数配分のタイブレークにも使われるため、
  並び替えると 1 円の配分先が変わり得る。

### `totalRatioBp(categories): number`

未アーカイブの割合合計（bp）。

---

## 3. ルール永続化モジュール（`src/data/default-rule-repository.ts`）

永続化方式は **IndexedDB**。`StorageDriver` 越しにアクセスするため、テストや
SSR ではインメモリ実装に差し替えられる。Dexie 等のラッパーは使わず、ランタイム依存はゼロ。

### `new DefaultRuleRepository(driver?, context?)`

- `driver` 省略時は IndexedDB（利用不能な環境ではインメモリへ自動フォールバック）。
- 全メソッドが `Promise<Result<...>>` を返す。**例外は投げない。**

```ts
const repository = new DefaultRuleRepository();                       // 本番
const repository = new DefaultRuleRepository(new MemoryStorageDriver()); // テスト
```

### `load(): Promise<Result<DefaultRule | null>>`

- 保存済みなら `DefaultRule`、**未保存なら `null`**（初回起動）。`null` はエラーではない。
- `DefaultRule` は
  `{ ruleSetId, name, version, items, totalRatioBp, isValid, schemaVersion, createdAt, updatedAt }`。
- `items` の各要素は `{ categoryId, categoryName, colorHex, ratioBp, sortOrder, minAmountYen, maxAmountYen }`。
  カテゴリー名と色を同梱するため、カテゴリーが削除されてもルール単体で表示・復元できる。
- `isValid` は `totalRatioBp === 10000 かつ items.length ≥ 1` のとき `true`。
  **配分計算を実行してよいかの判定にそのまま使える。**
- エラー: `STORAGE_READ_FAILED` / `STORAGE_CORRUPTED` / `UNSUPPORTED_SCHEMA_VERSION`。

### `save(input): Promise<Result<DefaultRule>>`

- `input: { items, name?, ruleSetId? }`。`name` 省略時は既存値（初回は `'標準'`）を使う。
- 保存のたびに `version` が +1 される。`createdAt` は初回値を維持する。
- **割合合計が 100% でなくても保存は成功する**（下書きとして許可）。その場合 `isValid` が `false`。
- 明細は `sortOrder` 昇順に整列して保存される。
- エラー: `INVALID_RATIO` / `DUPLICATE_CATEGORY_ID` / `INVALID_CATEGORY_NAME` /
  `INVALID_SORT_ORDER` / `STORAGE_WRITE_FAILED`（容量超過を含む）。
  書き込み失敗時は入力値をメモリに保持して再試行ボタンを出す。

### `delete(): Promise<Result<boolean>>`

削除できたら `true`、元々未保存なら `false`（冪等）。失敗時は `STORAGE_WRITE_FAILED`。

### `exists(): Promise<Result<boolean>>`

保存済みかを返す。初回起動時のオンボーディング判定に使う。

### 変換ヘルパー

| 関数 | 用途 |
| --- | --- |
| `toDefaultRuleItems(categories)` | モジュール(2) の `Category[]` → 永続化用の明細。アーカイブ済みは自動的に除外される |
| `toRuleItemInputs(rule)` | 永続化された `DefaultRule` → `computeAllocation` の入力 |

### ストレージドライバ

| クラス / 関数 | 用途 |
| --- | --- |
| `IndexedDbStorageDriver` | 本番既定。`isAvailable()` で利用可否を確認できる |
| `MemoryStorageDriver` | 単体テスト・SSR・IndexedDB 不可環境のフォールバック |
| `createDefaultStorageDriver()` | 実行環境に応じて上記を自動選択 |

---

## 4. 典型的な画面フローでの呼び出し順

### 起動時

```ts
const repository = new DefaultRuleRepository();
const loaded = await repository.load();
if (!loaded.ok) { showError(loaded.error.message); return; }
if (loaded.value === null) {
  goToOnboarding();            // 初回起動。おすすめ 5 カテゴリーの作成へ
} else {
  setCategories(loaded.value); // 既定ルールを初期値として適用
}
```

### 給料入力 → 結果表示

```ts
const rule = /* load() の結果 */;
if (!rule.isValid) { goToRuleSettings(); return; }   // 合計が 100% でない

const result = computeAllocation(netIncomeYen, toRuleItemInputs(rule));
if (!result.ok) { showError(result.error.message); return; }
renderPieChart(result.value.lines);                  // 合計は必ず netIncomeYen に一致
result.value.warnings.forEach(showInfoBanner);       // 0 円入力など
```

### 振り分け設定（カテゴリー編集 → 保存）

```ts
const added = addCategory(categories, { name: '娯楽費', ratioBp: 1000 });
if (!added.ok) { showFieldError(added.error.message); return; }
setCategories(added.value.categories);
setTotalBadge(added.value.totalRatioBp);             // ヘッダの合計%表示
added.value.warnings.forEach(showWarningBanner);     // 合計 ≠ 100% の警告

const saved = await repository.save({ items: toDefaultRuleItems(added.value.categories) });
if (!saved.ok) { showRetryToast(saved.error.message); return; }
setCanProceed(saved.value.isValid);                  // 結果画面への遷移可否
```

### 合計が 100% でないときの修正導線

```ts
// 利用者が「100% に自動調整」を押したときのみ実行する
const normalized = normalizeRatios(items);
if (normalized.ok) applyRatios(normalized.value);    // 合計は厳密に 10000bp
```

---

## 5. このフェーズのスコープ外

次フェーズ以降で実装する。本モジュールの型定義には受け入れ口だけを用意してある
（`RuleItemInput.minAmountYen` / `maxAmountYen` / `isLockedByDefault`、`AdjustmentMode`）。

- `rebalance()` — 金額の手動調整と「残額自動調整 / 差額警告」の切替（設計書 FR-04）。
  `minAmountYen` / `maxAmountYen` / `isLocked` はこの関数で初めて参照される。
- 給料入力・配分結果・調整履歴の永続化（`SalaryEntry` / `Allocation` / `AdjustmentLog`）。
- 月次履歴・前月比較・予算対比（任意機能 OP-02 〜 OP-04）。
- UI コンポーネント一式。
