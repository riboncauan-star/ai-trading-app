# household-budget-core API仕様サマリー(次フェーズ UI実装者向け)

> このパッケージは「給料を入力すると設定済みカテゴリーへ自動的に%配分する家計簿アプリ」の
> コアロジック・永続化基盤(UI非依存の純粋なTypeScript実装)です。
> React/Vue/Svelte等どのUIフレームワークからも `import { ... } from "household-budget-core"` の形で呼び出せます。

## ⚠️ 前提: 設計書未提供による暫定仕様について

本モジュールの実装時点で、以下の設計フェーズ成果物がセッションに添付されていませんでした。

- データモデル定義書(エンティティ・フィールド名・型・制約)
- 技術スタック選定書(採用した永続化方式)
- エッジケース対処方針(端数処理方式、割合合計100%チェック仕様)

そのため、以下を**暫定仕様(ASSUMPTION)**として採用しています。正式な設計書が提示された場合は、
本ドキュメントおよび各ソースファイル冒頭の `ASSUMPTION` コメントと差分を確認し、必要な箇所を
更新してください(実装は差し替えやすいよう関数単位で分離されています)。

| 項目 | 暫定仕様 |
|---|---|
| 端数処理方式 | 各カテゴリー金額は**切り捨て(floor)**。切り捨てで生じた残余(円)は**金額が最大のカテゴリー1件にまとめて加算**(同額最大時は配列の先頭要素)。 |
| 割合合計100%チェック | 許容誤差 `1e-6` で `|合計 - 100| <= 1e-6` を満たさない場合はエラー。カテゴリー0件は合計0%として必ずエラー。 |
| カテゴリー削除時の再配分 | 削除された割合を、残りカテゴリーの**現在の割合に比例して**再配分。残り合計が0%なら等分。丸め誤差は最大カテゴリーに加算。 |
| 永続化方式 | **localStorage**(`RuleStorageAdapter` 抽象化により将来IndexedDB等へ差し替え可能)。 |

---

## 1. 振り分け計算モジュール `src/allocation.ts`

### `distributeSalary(netSalary, categories): DistributeSalaryResult`

- **呼び出し方**:
  ```ts
  import { distributeSalary } from "household-budget-core";

  const result = distributeSalary(300000, [
    { categoryId: "c1", categoryName: "生活費", percentage: 50 },
    { categoryId: "c2", categoryName: "貯蓄",   percentage: 30 },
    { categoryId: "c3", categoryName: "娯楽費", percentage: 20 },
  ]);
  ```
- **引数**:
  - `netSalary: number` — 手取り給料(円)。0以上の整数。
  - `categories: CategoryAllocationInput[]` — `{ categoryId: string; categoryName: string; percentage: number }` の配列。割合合計は100%である必要がある。
- **戻り値**: `DistributeSalaryResult`
  ```ts
  {
    netSalary: number;
    allocations: Array<{ categoryId; categoryName; percentage; amount /* 円, 整数 */ }>;
    roundingAdjustment: { categoryId: string | null; amount: number };
  }
  ```
  - `allocations` の `amount` 合計は必ず `netSalary` と厳密に一致する。
  - `roundingAdjustment` は端数処理でどのカテゴリーに何円加算したかを示す(残余0円なら `categoryId: null, amount: 0`)。
- **例外**:
  - `InvalidNetSalaryError` — `netSalary` が負数・非整数・非数値。
  - `InvalidCategoryAllocationInputError` — カテゴリー名/IDが空、`percentage` が0〜100範囲外、`categoryId` 重複。
  - `PercentageSumError`(`error.actualSum` に実際の合計%を保持) — 割合合計が100%でない場合(カテゴリー0件を含む)。**この場合、計算は一切実行されない。**
- UI層は上記エラークラスを `instanceof` で判定し、ユーザー向けメッセージへ変換すること。

---

## 2. カテゴリーCRUDモジュール `src/categoryRepository.ts`

すべて**イミュータブルな純粋関数**。「現在のカテゴリー配列」を受け取り「新しい配列」を返す。
状態管理(Reactのstate等)は呼び出し側の責務。

### `listCategories(categories): Category[]`
- 現在のカテゴリー配列のコピーを返す(表示用)。

### `addCategory(categories, { name, percentage }): Category[]`
```ts
const updated = addCategory(categories, { name: "生活費", percentage: 50 });
```
- 新規カテゴリー(`id`は自動生成のUUID文字列、`createdAt`/`updatedAt`は現在時刻)を末尾に追加した新配列を返す。
- 例外: `InvalidCategoryInputError`(名前が空/percentageが範囲外)、`DuplicateCategoryNameError`(同名重複、大小文字・前後空白を無視して比較)。
- **注意**: 追加時点での割合合計100%チェックは行わない(UI編集中の一時的な不整合を許容するため)。100%チェックは計算実行時(Module1)で行う。

### `updateCategory(categories, categoryId, { name?, percentage? }): Category[]`
```ts
const updated = updateCategory(categories, "c1", { percentage: 40 });
```
- 指定フィールドのみ更新した新配列を返す。`updatedAt` は自動更新。
- 例外: `CategoryNotFoundError`、`InvalidCategoryInputError`、`DuplicateCategoryNameError`。

### `deleteCategory(categories, categoryId): Category[]`
```ts
const updated = deleteCategory(categories, "c1");
```
- 対象を削除し、その割合(%)を残りカテゴリーへ比例配分した新配列を返す。
- 残りが0件になる場合は空配列 `[]` を返す(再配分は行われない)。
- 例外: `CategoryNotFoundError`。

---

## 3. ルール永続化モジュール `src/rulePersistence.ts`

「デフォルトルール」= 再利用可能な `{ categoryName, percentage }` の配列テンプレート。

### `saveDefaultRules(rules, adapter?): void`
```ts
saveDefaultRules([
  { categoryName: "生活費", percentage: 50 },
  { categoryName: "貯蓄",   percentage: 30 },
  { categoryName: "娯楽費", percentage: 20 },
]);
```
- `adapter` を省略すると `localStorage` を使用(ブラウザ環境が必要)。
- 例外: `InvalidDefaultRuleError`(0件保存/スキーマ不正)、`PercentageSumError`(合計100%でない)。**不正な場合は保存されない。**

### `loadDefaultRules(adapter?): DefaultAllocationRule[]`
```ts
const rules = loadDefaultRules();
if (rules.length === 0) {
  // 未設定 → 初期設定UIを表示
}
```
- 未保存時は `[]` を返す(エラーにしない)。
- 例外: `CorruptedRuleStorageError`(保存データがJSON不正/スキーマ不一致)。

### `clearDefaultRules(adapter?): void`
```ts
clearDefaultRules();
```
- 保存済みデフォルトルールを削除。未保存状態で呼んでもエラーにならない(冪等)。

### ストレージアダプタ(テスト・将来の永続化方式差し替え用) `src/storage/ruleStorageAdapter.ts`
- `createLocalStorageAdapter()` — 既定の永続化(localStorage)。`localStorage` 不在環境では `StorageUnavailableError`。
- `createMemoryStorageAdapter()` — インメモリ実装。単体テストや、localStorageが使えない場面のフォールバックに使用。
- 将来 IndexedDB 等へ移行する場合は `RuleStorageAdapter` インターフェース(`getItem`/`setItem`/`removeItem`)を実装する新アダプタを作成し、`saveDefaultRules`/`loadDefaultRules`/`clearDefaultRules` の第2引数として渡すだけで移行できる。

---

## エラークラス一覧(すべて `Error` を継承、`instanceof` で判定可能)

| クラス | 発生モジュール | 意味 |
|---|---|---|
| `ValidationError` | 共通(基底クラス) | すべての検証エラーの基底クラス |
| `PercentageSumError` | Module1, Module3 | 割合合計が100%でない(`error.actualSum` に実測値) |
| `InvalidNetSalaryError` | Module1 | 手取り給料が不正 |
| `InvalidCategoryAllocationInputError` | Module1 | 振り分け計算の入力カテゴリーが不正 |
| `InvalidCategoryInputError` | Module2 | カテゴリー名/割合が不正 |
| `DuplicateCategoryNameError` | Module2 | カテゴリー名が重複 |
| `CategoryNotFoundError` | Module2 | 指定 `categoryId` が存在しない |
| `InvalidDefaultRuleError` | Module3 | 保存しようとしたルールが0件/スキーマ不正 |
| `CorruptedRuleStorageError` | Module3 | 永続化データの読み込み時にJSON/スキーマ不正を検出 |
| `StorageUnavailableError` | Module3 (storage) | `localStorage` が利用できない環境でアダプタ省略時 |

## 型定義一覧(`src/types.ts`)

- `Category` — `{ id, name, percentage, createdAt, updatedAt }`
- `NewCategoryInput` — `{ name, percentage }`
- `UpdateCategoryInput` — `{ name?, percentage? }`
- `CategoryAllocationInput` — `{ categoryId, categoryName, percentage }`
- `CategoryAllocationResult` — `CategoryAllocationInput & { amount }`
- `DistributeSalaryResult` — `{ netSalary, allocations, roundingAdjustment }`
- `DefaultAllocationRule` — `{ categoryName, percentage }`

## 動作確認

```bash
cd household-budget-core
npm install
npm run typecheck   # 型チェック
npm test            # 単体テスト(45件)実行
```
