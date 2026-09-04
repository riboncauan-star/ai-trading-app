# セクション3: 画面遷移図・データフロー図（Mermaid記法）

- ドキュメントID: `SAB-FLOW-001`
- 対象画面: S1 給料入力 / S2 振り分け設定 / S3 結果 / S4 金額調整

---

## 3-1. 画面遷移図（全体）

```mermaid
flowchart TD
    START(["アプリ起動"]) --> BOOT{"デフォルトルールが存在するか"}
    BOOT -- "なし（初回起動）" --> SEED["デフォルトテンプレート投入<br/>生活費50 / 貯金20 / 投資10 / 娯楽15 / 予備費5"]
    SEED --> S1
    BOOT -- "あり" --> S1

    S1["S1 給料入力画面<br/>手取り額を入力<br/>デフォルトルールで簡易プレビュー"]
    S2["S2 振り分け設定画面<br/>カテゴリー追加・削除・改名<br/>割合編集（合計をリアルタイム集計）"]
    S3["S3 結果画面<br/>割合と金額を同時表示<br/>合計行・差額行・端数バッジ"]
    S4["S4 金額調整画面<br/>金額を手動編集<br/>残額自動調整 / 差額警告 を選択"]

    S1 -- "配分する（入力が妥当）" --> GUARD{"ルールの状態"}
    GUARD -- "VALID（合計100）" --> S3
    GUARD -- "EMPTY（カテゴリー0件）" --> S2
    GUARD -- "INVALID_SUM（合計が100でない）" --> S2

    S1 -- "配分設定を編集" --> S2
    S2 -- "保存 → returnTo=S1" --> S1
    S2 -- "破棄 → returnTo=S1" --> S1

    S3 -- "金額を調整" --> S4
    S4 -- "適用（調整結果を反映）" --> S3
    S4 -- "取消（調整を破棄）" --> S3
    S4 -- "カテゴリー自体を編集" --> S2

    S3 -- "配分設定を編集" --> S2
    S2 -- "保存 → returnTo=S3（再計算・手動調整は破棄）" --> S3
    S2 -- "破棄 → returnTo=S3（既存結果を維持）" --> S3

    S3 -- "確定" --> CONFIRM{"差額の状態"}
    CONFIRM -- "differenceYen = 0" --> SAVE["AllocationResult を保存<br/>historyEnabled なら MonthlyRecord を upsert"]
    CONFIRM -- "differenceYen ≠ 0" --> WARNDLG{"差額ありでも保存するか"}
    WARNDLG -- "はい（allowSaveWithDifference = true）" --> SAVE
    WARNDLG -- "いいえ" --> S4
    SAVE --> DONE(["完了 → S1 または履歴へ"])
```

---

## 3-2. 画面間データフロー図（受け渡すデータと永続化の境界）

```mermaid
flowchart LR
    subgraph UI["UI層（プラットフォーム未確定・差し替え可能）"]
        S1["S1 給料入力"]
        S2["S2 振り分け設定"]
        S3["S3 結果"]
        S4["S4 金額調整"]
    end

    subgraph CORE["core層（純粋関数・副作用なし）"]
        VAL["validateRatios<br/>normalizeRatios<br/>assignRemainderToAbsorber"]
        ALLOC["allocate<br/>最大剰余法で端数配分<br/>差額0を保証"]
        ADJ["applyManualAdjustment<br/>AUTO_BALANCE / WARN_DIFF"]
        DERIVE["deriveRatiosFromAmounts"]
    end

    subgraph INFRA["infra層（永続化方式は未確定）"]
        REPO["AllocationRepository<br/>インターフェース"]
        STORE[("localStorage / IndexedDB / バックエンドDB<br/>いずれかを実装として注入")]
    end

    S1 -- "netIncomeYen, monthKey" --> ALLOC
    S1 -- "SalaryEntry を作成" --> REPO
    S1 -- "salaryEntryId, totalYen, ruleSetId" --> S3

    S2 -- "categories（ratioBasisPoints）" --> VAL
    VAL -- "status = VALID / INVALID_SUM / EMPTY" --> S2
    S2 -- "saveRuleSet（expectedVersion 付き）" --> REPO
    S2 -- "ruleSetId, ruleSetVersion, returnTo" --> S3

    REPO -- "AppSettings, RuleSet + Category配列" --> S1
    REPO -- "AppSettings, RuleSet + Category配列" --> S2
    REPO -- "RuleSet + Category配列" --> S3
    REPO <--> STORE

    ALLOC -- "AllocationResult + items（baseAmountYen）" --> S3
    S3 -- "AllocationResult（未確定・メモリ上）" --> S4
    S4 -- "categoryId, nextAmountYen, mode" --> ADJ
    ADJ -- "更新済み result, differenceYen, notices" --> S4
    S4 -- "調整済み AllocationResult" --> S3
    S4 -- "この配分を新しいデフォルトにする" --> DERIVE
    DERIVE -- "再生成した ratioBasisPoints（合計10000）" --> REPO

    S3 -- "確定時のみ saveResult / upsertMonthlyRecord" --> REPO
```

---

## 3-3. 手動調整モードの状態遷移（S4の内部状態）

```mermaid
stateDiagram-v2
    state "AUTO_BALANCE 残額自動調整" as AUTO
    state "WARN_DIFF 差額警告表示" as WARN
    state "再配分の実行" as REBAL
    state "編集値をクランプ" as CLAMP
    state "差額を算出して警告" as DIFF
    state "調整結果を確定" as APPLIED

    [*] --> AUTO : AppSettings.adjustmentMode が AUTO_BALANCE
    [*] --> WARN : AppSettings.adjustmentMode が WARN_DIFF

    AUTO --> WARN : モード切替（再計算）
    WARN --> AUTO : モード切替（再計算）

    AUTO --> REBAL : 金額を編集
    REBAL --> AUTO : 未ロック・未編集カテゴリーへ比例再配分し差額0を維持
    REBAL --> CLAMP : 再配分プールの残高が不足
    CLAMP --> AUTO : 編集値を上限までに制限して通知
    REBAL --> WARN : 再配分先が0件のためフォールバック

    WARN --> DIFF : 金額を編集
    DIFF --> WARN : differenceYen を符号付きで表示（再配分しない）

    AUTO --> APPLIED : 適用
    WARN --> APPLIED : 適用（差額ありは status を UNBALANCED として保持）
    APPLIED --> [*] : S3 へ戻る
    AUTO --> [*] : 取消（変更を破棄）
    WARN --> [*] : 取消（変更を破棄）
```

---

## 3-4. 主要シナリオのシーケンス（給料入力から確定まで）

```mermaid
sequenceDiagram
    autonumber
    actor U as ユーザー
    participant S1 as S1 給料入力
    participant S3 as S3 結果
    participant S4 as S4 金額調整
    participant C as core（純粋関数）
    participant R as AllocationRepository
    participant D as ストレージ（方式未確定）

    U->>S1: アプリ起動
    S1->>R: getSettings / getDefaultRuleSet
    R->>D: 読み取り
    D-->>R: AppSettings, RuleSet + Category配列
    R-->>S1: 設定とデフォルトルール
    U->>S1: 手取り 300000 を入力
    S1->>S1: 正規化と検証（整数・0以上10億以下）
    S1->>R: createSalaryEntry
    R-->>S1: SalaryEntry（id 付き）
    S1->>S3: 遷移（salaryEntryId, totalYen, ruleSetId）

    S3->>C: allocate(totalYen, categories, options)
    C->>C: 最大剰余法で端数配分し差額0を検証
    C-->>S3: AllocationResult（items に割合と金額）
    S3-->>U: 各行に 割合 と 金額 を同時表示

    U->>S4: 金額を調整
    U->>S4: 生活費を 160000 に変更
    S4->>C: applyManualAdjustment(result, input, mode)
    alt AUTO_BALANCE
        C->>C: 差分を未ロック・未編集カテゴリーへ比例再配分
        C-->>S4: differenceYen = 0
    else WARN_DIFF
        C->>C: 再配分せず差額を算出
        C-->>S4: differenceYen = -10000（超過警告）
    end
    S4->>S3: 適用（調整済み result）

    U->>S3: 確定
    S3->>R: saveResult（isConfirmed = true）
    R->>D: 書き込み（トランザクション）
    S3->>R: upsertMonthlyRecord（historyEnabled のとき）
    R-->>S3: 保存完了
    S3-->>U: 完了表示
```

---

## 3-5. 遷移一覧表（ガード条件・受け渡しデータ・副作用）

| # | 遷移 | トリガー | ガード条件 | 受け渡すデータ | 副作用（永続化） |
| --- | --- | --- | --- | --- | --- |
| T-01 | 起動 → S1 | アプリ起動 | デフォルトルールが存在 | `AppSettings`, `RuleSet` | なし（初回のみテンプレート投入） |
| T-02 | S1 → S3 | 「配分する」 | 入力が妥当 かつ `RuleSet.status == 'VALID'` | `salaryEntryId`, `totalYen`, `ruleSetId`, `ruleSetVersion` | `SalaryEntry` 作成 |
| T-03 | S1 → S2 | 「配分設定を編集」 / ルールが `EMPTY` or `INVALID_SUM` | 常に可（強制誘導を含む） | `ruleSetId`, `returnTo = 'S1'`, `totalYen` | なし |
| T-04 | S2 → S1 | 「保存」 | `Σ bp == 10000`（または `allowInvalidRuleSave`） | `ruleSetId`, `ruleSetVersion` | `RuleSet` + `Category` 保存、`version` +1 |
| T-05 | S2 → S1 | 「破棄」 | 常に可（変更ありなら確認） | なし | なし |
| T-06 | S3 → S4 | 「金額を調整」 | `items.length >= 1` | `AllocationResult`（未確定） | なし |
| T-07 | S4 → S3 | 「適用」 | 全金額が0以上の整数 かつ INV-2 成立 | 調整済み `AllocationResult` | なし（S3の確定でまとめて保存） |
| T-08 | S4 → S3 | 「取消」 | 常に可（変更ありなら確認） | 調整前 `AllocationResult` | なし |
| T-09 | S4 → S2 | 「カテゴリー自体を編集」 | 常に可 | `ruleSetId`, `returnTo = 'S3'` | なし（調整内容は破棄・EC-20） |
| T-10 | S3 → S2 | 「配分設定を編集」 | 常に可 | `ruleSetId`, `returnTo = 'S3'`, `totalYen` | なし |
| T-11 | S2 → S3 | 「保存」 | 保存成功 | 新 `ruleSetVersion` | `RuleSet` 保存。**S3で再計算し手動調整は破棄**（EC-20） |
| T-12 | S3 → 完了 | 「確定」 | `differenceYen == 0`、または `allowSaveWithDifference == true` | `AllocationResult` | `AllocationResult` 保存（`isConfirmed = true`）、`MonthlyRecord` upsert |
| T-13 | S3 → S4 | 差額あり確認で「いいえ」 | `differenceYen != 0` | `AllocationResult` | なし |
| T-14 | 任意画面 → 競合ダイアログ | 保存時に `expectedVersion` 不一致 | `ConflictError`（EC-15） | 現在値と最新値 | 「再読込」or「上書き（version 再取得後に保存）」 |
