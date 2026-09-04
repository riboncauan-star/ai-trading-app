# 給料自動%配分 家計簿アプリ — コアロジック層

給料（手取り）を入力すると、設定済みカテゴリーへ割合に従って自動配分する家計簿アプリの
**コアロジックと永続化基盤**。UI コンポーネントは次フェーズの担当で、このパッケージには含まれない。

## 前提とした設計フェーズ成果物

`docs/design/salary-allocation-budget-app.md`（ブランチ `cursor/budget-allocator-design-75e5`）を
唯一の権威として実装した。この設計書はデータモデル定義（§2）・技術スタック選定（§4）・
エッジケース対処方針（§1.5）を含み、§4.5 で本フェーズへの引き継ぎ範囲を指定している。

同じ題材の設計ブランチが他に 3 本あり、決定が競合していたため採用方針を記録しておく。

| ブランチ | 永続化 | 端数処理 | 本実装での扱い |
| --- | --- | --- | --- |
| `cursor/budget-allocator-design-75e5` | IndexedDB + Repository 抽象 | 最大剰余法 | **採用**（最新、かつ本フェーズ向けの関数シグネチャを明示） |
| `cursor/kakeibo-app-design-1a37` | IndexedDB (Dexie) | 四捨五入＋残余を最終カテゴリーへ | 不採用（端数方式が競合） |
| `cursor/phase0-budget-app-design-07c6` | PostgreSQL | 切り捨て＋最大剰余で配布 | 不採用（サーバー前提でフロントエンド要件と不整合） |
| `cursor/phase0-budget-app-design-7179` | PostgreSQL | 最大剰余法 | 不採用（同上） |

別の設計書を権威とする場合に影響するのは端数処理方式のみで、`AppSettings.rounding_policy`
（`LARGEST_REMAINDER` / `FLOOR_TO_FIRST`）の切り替え口を `computeAllocation` の
`options.roundingPolicy` として用意してある。

## 確定事項

| 項目 | 決定 | 根拠 |
| --- | --- | --- |
| 端数処理 | **最大剰余法**（floor → 剰余降順に 1 円ずつ配分） | 設計書 EC-03。配分額の合計が手取り額に厳密一致する |
| 端数のタイブレーク | 剰余降順 → `ratioBp` 降順 → `sortOrder` 昇順 → `categoryId` 昇順 | 設計書 EC-03。同一入力に対し常に同一結果 |
| 割合合計 100% チェック | 合計 ≠ 10000bp なら**計算を実行せずエラーを返す** | 設計書 EC-01 / EC-02。保存自体はブロックしない |
| float 誤差対策 | 金額は円の整数、割合は bp の整数。浮動小数を保持しない | 設計書 NFR-03 |
| 永続化 | IndexedDB（`StorageDriver` 越しに差し替え可能） | 設計書 §4.2 / §4.4 |
| カテゴリー削除 | 論理削除（アーカイブ）が既定 | 設計書 §2.1 / EC-13 |

## モジュール構成

```
src/
├── index.ts                          公開エントリポイント（UI はここからのみ import）
├── domain/
│   ├── types.ts                      共通型・エラー/警告コード・定数
│   ├── money.ts                      整数演算と最大剰余法（配分計算と正規化が共有）
│   ├── id.ts                         ULID 生成
│   ├── allocation.ts                 モジュール(1) 振り分け計算
│   └── categories.ts                 モジュール(2) カテゴリー CRUD
└── data/
    ├── storage-driver.ts             永続化境界（IndexedDB / インメモリ実装）
    └── default-rule-repository.ts    モジュール(3) ルール永続化
```

| モジュール | 主な公開 API |
| --- | --- |
| (1) 振り分け計算 | `computeAllocation` / `validateRuleSet` / `normalizeRatios` / `sumRatioBp` / `computeUnallocatedYen` |
| (2) カテゴリー CRUD | `listCategories` / `addCategory` / `updateCategory` / `deleteCategory` / `reorderCategories` |
| (3) ルール永続化 | `DefaultRuleRepository`（`load` / `save` / `delete` / `exists`）、`toDefaultRuleItems` / `toRuleItemInputs` |

各関数の引数・戻り値・エラーコードは [`docs/API.md`](./docs/API.md) にまとめてある。

## 設計上の約束

- **フレームワーク非依存。** ランタイム依存はゼロ（`dependencies` が空）。ドメイン層は純粋関数、
  永続化層は `StorageDriver` インターフェースにのみ依存する。React / React Native から同じコードを呼べる。
- **エラーは例外ではなく戻り値。** 失敗し得る関数は `Result<T, DomainError>` を返すので `try/catch` は不要。
- **変更系関数はイミュータブル。** 引数の配列を書き換えず新しい配列を返す。

## 開発

```bash
npm install
npm run typecheck   # tsc --noEmit（strict + noUncheckedIndexedAccess）
npm test            # Vitest
```

テストは 4 ファイル・155 ケース。正常系に加え、割合合計 100% 制約違反（不足・超過）、
端数処理（合計一致・決定性・タイブレーク・上限金額）、カテゴリー 0 件、
ストレージ障害（EC-18）を網羅し、`fake-indexeddb` で実際の IndexedDB API 経由の往復も検証している。
