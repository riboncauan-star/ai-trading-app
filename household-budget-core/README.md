# household-budget-core

「給料を入力すると設定済みカテゴリーへ自動的に%配分する家計簿アプリ」の
**コアロジック / 永続化基盤**モジュール群です。UIフレームワークに一切依存しない
純粋なTypeScript関数・型のみで構成されており、次フェーズのUI実装からそのまま
`import` して利用できます。

## ⚠️ 前提とした設計判断について

本セッション開始時点で、前フェーズ(設計フェーズ)の成果物である

1. データモデル定義書(エンティティ・フィールド名・型・制約)
2. 技術スタック選定書(採用した永続化方式)
3. エッジケース対処方針(端数処理方式、割合合計100%チェック仕様)

は本リポジトリ内に存在しませんでした。Cloud Agentとして対話的な確認を挟めない
実行環境のため、実装をブロックする代わりに、以下の内容を**設計判断として確定**
した上で実装を進めました。人間のレビュアーは下記を設計書として承認するか、
差分があれば指摘してください(各判断の根拠は各モジュールのファイル冒頭コメント
にも記載しています)。

### 1. データモデル定義書(確定版)

| エンティティ | フィールド | 型 | 制約 |
| --- | --- | --- | --- |
| `Category` | `id` | `string` (UUID v4) | 一意、生成後不変 |
| | `name` | `string` | 1〜30文字、前後空白除去後に非空、同一ルール内で重複不可(大文字小文字無視) |
| | `percentage` | `number` | 0 より大きく 100 以下、小数第2位まで |
| | `createdAt` | `string` (ISO8601) | 作成後不変 |
| | `updatedAt` | `string` (ISO8601) | 更新の都度更新 |
| `DefaultAllocationRule` | `version` | `number` | スキーマバージョン(現在 `1`) |
| | `categories` | `Category[]` | 保存時点で割合合計が100%であること |
| | `updatedAt` | `string` (ISO8601) | 保存の都度更新 |

型定義の実体は [`src/types.ts`](./src/types.ts) を参照してください。

### 2. 技術スタック選定書(確定版・永続化方式)

- **採用方式: `localStorage`**
- 理由: 保存対象(デフォルトルール)は数KB程度の小さなJSONであり、同期APIで
  十分。IndexedDBの非同期・スキーマ管理コストは本アプリの要件に対して過剰。
- 移植性確保のため `StorageAdapter` インターフェースで抽象化
  ([`src/storageAdapter.ts`](./src/storageAdapter.ts))。ブラウザでは
  `window.localStorage` を自動利用し、SSR/Node/テスト環境ではプロセス内メモリに
  フォールバックする。将来 IndexedDB 等に置き換える場合も、同インターフェースを
  満たす実装を用意して差し替えるだけで済む設計。

### 3. エッジケース対処方針(確定版)

- **割合合計100%チェック**: 全カテゴリーの `percentage` 合計が
  `100 ± 1e-6`(float誤差許容値)の範囲外の場合、計算/保存を一切実行せず
  `PERCENTAGE_SUM_MISMATCH` エラーを返す。カテゴリー0件の場合は
  `EMPTY_CATEGORIES` エラーを返す。
- **端数処理方式**: 各カテゴリー金額は `Math.floor(手取り額 × 割合 ÷ 100)` で
  切り捨てる。手取り額から切り捨て額合計を差し引いた残余(整数円)は
  **割合が最大のカテゴリーに全額加算**する(同率トップが複数ある場合は入力配列で
  先に出現したカテゴリー)。これによりΣ配分額は必ず手取り額と厳密に一致する。
  float表現誤差(例: `375 * 18.4 / 100` が `68.99999999999999` になる等)は、
  切り捨て前に小数第6位で丸めることで吸収する(`preciseFloor`)。
- **カテゴリー削除時の割合再配分**: 削除するカテゴリーの割合を、残りの
  カテゴリーへ現在の割合比率で按分加算する(デフォルト `proportional`。
  `equal` = 均等配分、`none` = 再配分なし、も選択可能)。按分の丸め誤差は
  割合最大のカテゴリーに寄せて合計100%に補正する。

---

## モジュール構成

| ファイル | モジュール | 役割 |
| --- | --- | --- |
| [`src/allocation.ts`](./src/allocation.ts) | (1) 振り分け計算モジュール | 手取り給料 × 割合配列 → カテゴリー別金額(円) |
| [`src/categoryManager.ts`](./src/categoryManager.ts) | (2) カテゴリーCRUDモジュール | カテゴリーの追加・編集・削除・一覧取得(削除時の再配分含む) |
| [`src/ruleStorage.ts`](./src/ruleStorage.ts) + [`src/storageAdapter.ts`](./src/storageAdapter.ts) | (3) ルール永続化モジュール | デフォルトルール(カテゴリー名・割合)の読み書き・削除(localStorage) |
| [`src/types.ts`](./src/types.ts) | 共通型定義 | `Category` / `DefaultAllocationRule` / `Result<T>` 等 |
| [`src/index.ts`](./src/index.ts) | エントリーポイント | 全モジュールの再エクスポート |

すべての公開APIは例外を投げず、`Result<T>` 型
(`{ success: true; data: T } | { success: false; error: CoreError }`)で
成功・失敗を明示的に返します。

## セットアップ

```bash
cd household-budget-core
npm install
npm run build      # dist/ へトランスパイル
npm test           # Jestによる単体テスト(カバレッジ付き)
npm run lint:types # 型チェックのみ
```

現在の単体テスト結果: **51件全てパス**(正常系・割合合計100%制約違反・端数処理・
カテゴリー0件のケースを含む)。テストファイル:
[`tests/allocation.test.ts`](./tests/allocation.test.ts)、
[`tests/categoryManager.test.ts`](./tests/categoryManager.test.ts)、
[`tests/ruleStorage.test.ts`](./tests/ruleStorage.test.ts)、
[`tests/storageAdapter.test.ts`](./tests/storageAdapter.test.ts)。

---

## 次フェーズ(UI実装者)向け API仕様サマリー

すべて `import { ... } from 'household-budget-core';`
(ビルド後は `dist/index.js` 経由、開発中は `src/index.ts` を直接参照)で
利用できます。UIフレームワーク(React/Vue等)には依存しないため、
コンポーネントのイベントハンドラや状態更新ロジックから直接呼び出してください。

### (1) 振り分け計算モジュール — `allocation.ts`

- **`allocateSalary(netSalaryYen: number, categories: AllocationCategoryInput[]): Result<AllocationOutcome>`**
  - `netSalaryYen`: 手取り給料(円)。**0以上の整数**であること(小数はエラー)。
  - `categories`: `{ id: string; name: string; percentage: number }[]`。割合合計は
    100%(誤差1e-6以内)である必要がある。
  - 成功時: `data.allocations` に `{ categoryId, categoryName, percentage, amount }[]`
    (`amount` は円の整数値、合計は必ず `netSalaryYen` と一致)。
  - 失敗時: `error.code` が `INVALID_SALARY` / `EMPTY_CATEGORIES` /
    `INVALID_PERCENTAGE_VALUE` / `PERCENTAGE_SUM_MISMATCH` のいずれか。
  - UI側では `result.success` で分岐し、失敗時は `error.code` に応じたメッセージを
    表示する想定(例: `PERCENTAGE_SUM_MISMATCH` → 「割合の合計を100%にしてください」)。

- **`validatePercentageSum(categories, epsilon?): Result<{ sum: number }>`**
  - 割合合計だけを事前チェックしたい場合(例: 入力フォームのリアルタイム検証)に
    単独で呼び出せる。`allocateSalary` 内部でも使用している同一ロジック。

### (2) カテゴリーCRUDモジュール — `categoryManager.ts`

すべて**イミュータブル**(引数の配列は変更せず、新しい配列を返す)。状態(配列を
どこに保持するか)はUI側のstate管理に委ねる。

- **`listCategories(categories: Category[]): Category[]`**
  - 現在の一覧を取得(浅いコピーを返す)。

- **`addCategory(categories, input: { name: string; percentage: number }, options?): Result<Category[]>`**
  - 成功時、末尾に新規カテゴリー(`id`は自動採番のUUID)を追加した配列を返す。
  - 失敗時: `INVALID_CATEGORY_NAME` / `INVALID_PERCENTAGE_VALUE` /
    `DUPLICATE_CATEGORY_NAME`。
  - 注意: 追加時点で割合合計が100%になることは強制しない
    (100%チェックは計算実行時・保存時に行う)。

- **`updateCategory(categories, categoryId: string, changes: { name?: string; percentage?: number }, options?): Result<Category[]>`**
  - 指定フィールドのみ更新。失敗時: `CATEGORY_NOT_FOUND` /
    `INVALID_CATEGORY_NAME` / `INVALID_PERCENTAGE_VALUE` /
    `DUPLICATE_CATEGORY_NAME`。

- **`removeCategory(categories, categoryId: string, options?: { redistribution?: 'proportional' | 'equal' | 'none' }): Result<Category[]>`**
  - 指定カテゴリーを削除し、残りのカテゴリーへ割合を再配分した配列を返す
    (デフォルト `'proportional'`)。最後の1件を削除すると空配列が返る(エラーには
    ならない = カテゴリー0件は正常な状態として扱う)。
  - 失敗時: `CATEGORY_NOT_FOUND`。

### (3) ルール永続化モジュール — `ruleStorage.ts` / `storageAdapter.ts`

- **`saveDefaultRule(categories: Category[], options?): Result<DefaultAllocationRule>`**
  - デフォルトルールとして `localStorage` に保存。割合合計が100%でない、または
    カテゴリー0件の場合は**保存を行わず**エラー(`PERCENTAGE_SUM_MISMATCH` /
    `EMPTY_CATEGORIES`)を返す。

- **`loadDefaultRule(options?): Result<DefaultAllocationRule | null>`**
  - 保存済みルールを読み込む。未保存時は `data: null`(エラーではない)。
    保存データが破損している場合は `INVALID_STORED_DATA`。

- **`hasDefaultRule(options?): Result<boolean>`**
  - デフォルトルールが保存済みかどうかを返す簡易ヘルパー。

- **`deleteDefaultRule(options?): Result<void>`**
  - 保存済みルールを削除。未保存でもエラーにはならない。

- ストレージ関連の全関数はオプション引数 `{ storage?: StorageAdapter }` を
  受け付ける。UI側では通常省略してよい(自動的に `localStorage` /
  メモリフォールバックが選ばれる)。テストやSSR環境では
  `createInMemoryStorageAdapter()`(`storageAdapter.ts` からexport)を注入できる。

### 典型的な呼び出しフロー(UI実装者向け)

```ts
import {
  allocateSalary,
  addCategory,
  removeCategory,
  saveDefaultRule,
  loadDefaultRule,
} from 'household-budget-core';

// 1. 画面表示時にデフォルトルールを読み込む
const loaded = loadDefaultRule();
let categories = loaded.success && loaded.data ? loaded.data.categories : [];

// 2. カテゴリーを追加する(UIのフォーム送信時)
const added = addCategory(categories, { name: '交際費', percentage: 10 });
if (added.success) categories = added.data;

// 3. カテゴリーを削除する(残りへ自動で割合再配分)
const removed = removeCategory(categories, 'カテゴリーID');
if (removed.success) categories = removed.data;

// 4. 割合設定を保存する(合計100%でなければエラーになる)
const saved = saveDefaultRule(categories);
if (!saved.success) {
  // saved.error.code / saved.error.message をUIに表示
}

// 5. 給料を入力して配分計算を実行する
const result = allocateSalary(300000, categories);
if (result.success) {
  // result.data.allocations をカテゴリー別金額として表示
} else {
  // result.error.code に応じたエラーメッセージを表示
}
```
