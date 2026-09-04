# 家計簿アプリ設計ドキュメント(給料自動振り分け機能)

## 前提条件(未確定事項の明示)

本設計は以下を**未確定の前提**として進める。次フェーズ以降で確定した場合は本ドキュメントの該当セクション(特にセクション4)を更新すること。

- **プラットフォーム未確定**: Web(PWA/SPA)、モバイルネイティブ(iOS/Android)、デスクトップの候補がある。セクション4で候補を比較するが、最終決定はしない。
- **データ永続化方式未確定**: 「ローカル完結」を第一候補としつつ、バックエンドDBによるクラウド同期を代替案として明示する。
- 上記2点が未確定であるため、データモデル(セクション2)は特定のDB実装(RDB/NoSQL/ブラウザストレージ)に依存しない**論理データモデル**として定義し、型は「アプリ内部表現」として記載する(具体的な物理型へのマッピング例はセクション4に記載)。
- 通貨は日本円(JPY)のみを想定し、金額は常に整数(円未満の小数は扱わない)とする。

---

## 1. 要件定義書

### 1.1 必須機能一覧

| ID | 機能名 | 概要 | 関連画面 | 受入条件 |
|----|--------|------|----------|----------|
| MUST-1 | 手取り給料の入力 | ユーザーが手取り給料額(円)を入力する | ①給料入力画面 | 1円以上100,000,000円以下の整数のみ受理。0・空・負数・小数はエラーとし次画面へ遷移不可 |
| MUST-2 | カテゴリーへの%自動振り分け | 入力した給料をデフォルト振り分けルール(カテゴリー×割合)に従って自動計算する | ①→③ | 給料入力確定と同時に全カテゴリーの`calculatedAmount`が計算され、③に遷移した時点で表示されている |
| MUST-3 | 割合(%)と金額(円)の同時表示 | 各カテゴリーについて割合と金額を常に並記する | ②③④ | 一覧・グラフの各カテゴリー行に「32.5%(¥65,000)」のように%と円を同時表示。片方のみの表示は不可 |
| MUST-4 | 手動調整+残額自動調整/差額警告表示の選択 | 振り分け後の金額をカテゴリー単位で手動編集できる。編集時の残額の扱いを「残額自動調整(AUTO_BALANCE)」「差額警告表示(WARN_ONLY)」からユーザーが選択できる | ④ | 設定(AppSetting.adjustmentMode)に応じて、他カテゴリーへの自動再配分、または差額警告バナー表示のいずれかが必ず発生する。第三の無反応状態は許容しない |
| MUST-5 | カテゴリーと割合の自由な編集・追加・削除 | カテゴリー名・割合・表示順・色を追加/編集/削除できる | ② | 追加・編集・削除の操作はすべて即時に一覧・円グラフへ反映される。削除は論理削除(`isActive=false`)とし、過去の`Allocation`履歴の`categoryNameSnapshot`等には影響しない |
| MUST-6 | 振り分けルールのデフォルト保持 | ②で確定したカテゴリー構成・割合は「デフォルト振り分けルール」として保持され、次回の給料入力時に自動的に引き継がれる | ②→①(次回起動) | アプリを再起動し新しい`SalaryEntry`を作成した場合、直前に保存された`Category`セット(割合含む)がそのまま初期値として使用される。ユーザーが明示的に②で変更しない限り維持される |

### 1.2 任意機能一覧(優先順位付き)

| 優先度 | 機能名 | 概要 | 優先度の根拠 |
|--------|--------|------|--------------|
| 高 | 円グラフ視覚化 | ③結果画面のグラフを円グラフ(ドーナツ含む)で色分け・内訳%表示・タップでハイライトする | ③は必須画面としてグラフ表示が既に要求されており、円グラフ化は既存データモデル(`colorCode`等)をそのまま使え実装コストが低い一方、UX向上効果が大きい |
| 高 | 月次履歴保存 | `SalaryEntry`と`Allocation`を月単位で永続的に保存し、一覧参照できるようにする | 既存データモデル(セクション2)がそのまま履歴データとして使えるため実装コストが低く、かつ「前月比較」「予算対比」の前提機能となる |
| 中 | 前月比較 | 直近の`SalaryEntry`と1つ前の`SalaryEntry`のカテゴリー別金額を比較し差分(増減)を表示する | 月次履歴保存に依存するため、その次の段階の機能。UI追加(差分バッジ等)が必要 |
| 低 | 予算対比 | カテゴリーごとに「予算額」を別途設定し、実際の振り分け額との差分を表示する | 新規エンティティ(`Budget`)とその入力UI・比較ロジックが必要でスコープが大きく、優先度は最も低い |

### 1.3 コア計算アルゴリズム(次フェーズ実装者向け仕様)

次フェーズで実装する「振り分けロジック」は、UIやストレージから独立した純粋関数(例: `AllocationCalculator`)として実装できる粒度まで以下に定義する。

**① 初期配分計算(給料入力確定時)**

```
for each active Category (percentage_bp, displayOrder):
    calculatedAmount = round(amount * percentage_bp / 10000, roundingUnit)  // roundingRule に従う

diff = amount - sum(calculatedAmount for all categories)
if diff != 0:
    // 丸め誤差(通常 ±(カテゴリー数-1)円以内)を吸収する
    target = category with max(displayOrder)   // 既定: 一覧最後のカテゴリーに寄せる
    target.calculatedAmount += diff

assert sum(calculatedAmount) == amount   // 常に成立させる
adjustedAmount = calculatedAmount  // 初期値としてコピー
```

**② 手動調整時(④金額調整画面での編集)**

```
diff = newAmount - allocation.adjustedAmount   // 正=増額, 負=減額
allocation.adjustedAmount = newAmount
allocation.isManuallyAdjusted = true

if adjustmentMode == AUTO_BALANCE:
    others = 編集対象以外の全 Allocation (同一 salaryEntryId)
    // percentageAtEntry の比率に応じて diff を配分し、Σ adjustedAmount == amount を維持する
    remaining = -diff
    for each o in others (percentageAtEntry の降順など決定的な順序で):
        share = round(remaining * o.percentageAtEntry / sum(others.percentageAtEntry))
        o.adjustedAmount = max(0, o.adjustedAmount + share)   // 0円未満にはしない
    // 丸め誤差または0円クランプにより Σ が amount と一致しない場合は
    // 最後に処理した対象へ残差を寄せて必ず一致させる。
    // それでも吸収できない場合(他カテゴリー合計が既に0円等)は
    // WARN_ONLY 相当の差額警告に自動フォールバックする(エッジケース6参照)。
else: // WARN_ONLY
    // 他カテゴリーは変更しない
    totalDiff = amount - sum(adjustedAmount for all allocations)
    if totalDiff != 0:
        UIに差額警告を表示 "差額: {totalDiff > 0 ? '不足' : '超過'} ¥{abs(totalDiff)}"

AllocationAdjustmentLog に 1件以上 記録する
    (previousAmount, newAmount, adjustmentModeApplied, remainderHandling)
```

**設計上の注意**: 割合は浮動小数点誤差を避けるため、内部表現は「0.01%単位の整数(basis point, 0〜10000)」を用いる(セクション2参照)。金額もすべて円単位の整数で扱い、浮動小数点演算は行わない。

### 1.4 エッジケースと既定の対処方針

| # | エッジケース | 発生画面 | 既定モード | 対処方針の詳細 |
|---|--------------|----------|------------|----------------|
| 1 | カテゴリー割合の合計が100%(10000)にならない | ②振り分け設定画面 | **既定=自動調整(AUTO_BALANCE)** | 保存時に自動で合計を10000へ補正する(直前に編集した項目は固定し、他のカテゴリーを現在の比率で比例縮小/拡大)。`AppSetting.adjustmentMode = WARN_ONLY`の場合は保存自体は許可するが、「合計98.5%(残り1.5%が未配分)」という警告バナーを表示し、③結果画面にも「未配分 ¥X」の行を表示する |
| 2 | 手動調整時の端数処理(丸め誤差) | ④金額調整画面 | **既定=四捨五入(ROUND)、誤差は`displayOrder`最大のカテゴリーに集約** | `AppSetting.roundingRule`(ROUND/FLOOR/CEIL)、`roundingUnit`(1/10/100円)で変更可能。どの方式でも必ずΣ`calculatedAmount` = `amount`を保証する |
| 3 | カテゴリーが0件(初回起動直後・全カテゴリー削除後) | ②③④全般 | **給料入力は許可、振り分け計算はスキップ** | ①→③への遷移はブロックしない。③では単一行「未配分 ¥(給料全額)」を表示し、「カテゴリーを設定してください」というCTAで②へ誘導する。④は編集対象が存在しないため非活性表示 |
| 4 | カテゴリー名の重複 | ②振り分け設定画面 | **保存をブロックするバリデーションエラー(既定は警告ではなくエラー)** | 「同名のカテゴリーが既に存在します」を表示し保存不可。自動リネームは行わない |
| 5 | 給料金額が0円・未入力・負数・小数 | ①給料入力画面 | **入力バリデーションでブロック** | 1円以上100,000,000円以下の整数のみ受理。エラー時は③への遷移不可 |
| 6 | 手動調整でAUTO_BALANCE適用時に他カテゴリーが0円未満になりうる | ④金額調整画面 | **0円でクランプし、吸収できない残差はWARN表示へ自動フォールバック** | 例: 生活費だけ大幅増額し他カテゴリー合計が0円を下回る場合、他カテゴリーは0円で止め、それでも吸収できない差額は強制的に差額警告として表示する(モード設定に関わらぬ安全策) |
| 7 | 割合の入力値が0〜100%の範囲外 | ②振り分け設定画面(スライダー/数値入力) | **UI側で0〜100%(0〜10000)にクランプ** | 0.01%未満の入力は四捨五入。スライダーは仕様上0〜10000のstep=1(=0.01%)または簡易モードでstep=100(=1%) |
| 8 | カテゴリー数が多すぎる | ②振り分け設定画面 | **上限20件、超過時は追加操作を無効化** | 21件目の追加ボタン押下時にトースト「カテゴリーは20件までです」を表示。一覧・円グラフの可読性維持のため |

---

## 2. データモデル定義

以下5エンティティで構成する。「デフォルトルール」は独立エンティティを持たず、`Category`テーブルの現在の状態(`isActive=true`の行)がそのまま「次回引き継がれるデフォルト振り分けルール」を表す(要件⑥)。振り分け発生ごとの実績は`Allocation`にスナップショットとして保存し、`Category`が後で編集・削除されても過去の履歴が変化しないようにする。

```mermaid
erDiagram
    Category ||--o{ Allocation : "percentageAtEntry のコピー元"
    SalaryEntry ||--o{ Allocation : "1件の給料入力につき複数カテゴリー分"
    Allocation ||--o{ AllocationAdjustmentLog : "調整が発生した回数分"
    SalaryEntry ||--o| AppSetting : "lastSalaryEntryId で参照(1件のみ)"
```

### 2.1 Category(カテゴリー = デフォルト振り分けルール本体)

| 属性名 | 型 | NULL可否 | 制約・値域 | 説明 |
|--------|-----|----------|------------|------|
| categoryId | string (UUIDv4) | NOT NULL | 一意, PK | カテゴリー識別子 |
| name | string | NOT NULL | 1〜20文字。`isActive=true`の他レコードと重複不可 | カテゴリー名(例: 生活費, 貯金, 投資, 娯楽費, 予備費) |
| percentage | integer | NOT NULL | 0〜10000(0.01%単位。10000=100.00%) | 振り分け割合。**`isActive=true`の全レコードのSUMは常に10000であることを保存時に検証**(エッジケース1参照) |
| displayOrder | integer | NOT NULL | 0以上、`isActive=true`内で一意 | 一覧・円グラフでの表示順 |
| colorCode | string | NOT NULL | 正規表現 `^#[0-9A-Fa-f]{6}$` | 円グラフ・リストの識別色 |
| isActive | boolean | NOT NULL | true / false、既定 true | 論理削除フラグ(物理削除しない。過去`Allocation`との整合性維持のため) |
| createdAt | string (ISO8601 datetime) | NOT NULL | — | 作成日時 |
| updatedAt | string (ISO8601 datetime) | NOT NULL | — | 更新日時 |

制約: `SUM(percentage) WHERE isActive = true` は常に `10000` であることが望ましい。保存時にこの制約が破れた場合の挙動は`AppSetting.adjustmentMode`に従う(エッジケース1)。

### 2.2 SalaryEntry(給料入力)

| 属性名 | 型 | NULL可否 | 制約・値域 | 説明 |
|--------|-----|----------|------------|------|
| salaryEntryId | string (UUIDv4) | NOT NULL | 一意, PK | 給料入力識別子 |
| amount | integer | NOT NULL | 1〜100,000,000(円、整数のみ、小数不可) | 手取り給料額 |
| entryDate | string (date, `YYYY-MM-DD`) | NOT NULL | 本日以前(未来日不可) | 入力対象月・日 |
| memo | string | NULL可 | 0〜100文字 | 任意メモ(例: 「ボーナス込み」) |
| createdAt | string (ISO8601 datetime) | NOT NULL | — | 作成日時 |
| updatedAt | string (ISO8601 datetime) | NOT NULL | — | 更新日時 |

### 2.3 Allocation(振り分け結果スナップショット)

| 属性名 | 型 | NULL可否 | 制約・値域 | 説明 |
|--------|-----|----------|------------|------|
| allocationId | string (UUIDv4) | NOT NULL | 一意, PK | 振り分け結果の識別子 |
| salaryEntryId | string (UUIDv4) | NOT NULL | FK → SalaryEntry.salaryEntryId | どの給料入力に属するか |
| categoryId | string (UUIDv4) | NULL可 | FK → Category.categoryId | カテゴリー削除後はNULLになり得るため、下記スナップショット列で表示を補完する |
| categoryNameSnapshot | string | NOT NULL | 1〜20文字 | 入力時点のカテゴリー名(カテゴリー削除後も履歴表示のため保持) |
| colorCodeSnapshot | string | NOT NULL | `^#[0-9A-Fa-f]{6}$` | 入力時点の色 |
| percentageAtEntry | integer | NOT NULL | 0〜10000(0.01%単位) | 入力時点の割合 |
| calculatedAmount | integer | NOT NULL | 0以上、円 | `amount × percentageAtEntry ÷ 10000`を丸めた自動計算値(セクション1.3①) |
| adjustedAmount | integer | NOT NULL | 0以上、円 | 手動調整後の最終値。初期値は`calculatedAmount`と同値。グラフ・リストの表示にはこの値を使用する |
| isManuallyAdjusted | boolean | NOT NULL | 既定 false | ④で一度でも編集されたか |
| displayOrder | integer | NOT NULL | 0以上 | 一覧・グラフでの表示順(`Category.displayOrder`のコピー) |
| createdAt | string (ISO8601 datetime) | NOT NULL | — | 作成日時 |
| updatedAt | string (ISO8601 datetime) | NOT NULL | — | 更新日時 |

制約: 同一`salaryEntryId`に属する全`Allocation`の`SUM(adjustedAmount)`は、`adjustmentMode = AUTO_BALANCE`では常に対応する`SalaryEntry.amount`と一致する。`adjustmentMode = WARN_ONLY`では不一致を許容し、差額はUI上に警告として表示するのみでデータとしては保存する。

### 2.4 AllocationAdjustmentLog(調整履歴)

| 属性名 | 型 | NULL可否 | 制約・値域 | 説明 |
|--------|-----|----------|------------|------|
| adjustmentLogId | string (UUIDv4) | NOT NULL | 一意, PK | 調整履歴の識別子 |
| salaryEntryId | string (UUIDv4) | NOT NULL | FK → SalaryEntry.salaryEntryId | どの給料入力に対する調整か |
| allocationId | string (UUIDv4) | NOT NULL | FK → Allocation.allocationId | どのカテゴリー配分に対する調整か |
| previousAmount | integer | NOT NULL | 0以上、円 | 調整前の`adjustedAmount` |
| newAmount | integer | NOT NULL | 0以上、円 | 調整後の`adjustedAmount` |
| differenceAmount | integer | NOT NULL | 負数可(`newAmount - previousAmount`) | 差分金額 |
| adjustmentModeApplied | string (enum) | NOT NULL | `"AUTO_BALANCE"` \| `"WARN_ONLY"` | この調整発生時に適用されていたモード |
| remainderHandling | string (enum) | NOT NULL | `"REDISTRIBUTED"` \| `"UNRESOLVED_WARNING"` | 残額が他カテゴリーへ再配分されたか、未解決の警告として残ったか |
| adjustedAt | string (ISO8601 datetime) | NOT NULL | — | 調整発生日時 |
| note | string | NULL可 | 0〜200文字 | 任意の調整理由メモ |

### 2.5 AppSetting(アプリ全体設定、シングルトン)

| 属性名 | 型 | NULL可否 | 制約・値域 | 説明 |
|--------|-----|----------|------------|------|
| settingId | string | NOT NULL | 固定値 `"default"` | シングルトン識別用(常に1レコードのみ存在) |
| adjustmentMode | string (enum) | NOT NULL | `"AUTO_BALANCE"` \| `"WARN_ONLY"`、既定 `"AUTO_BALANCE"` | 要件④の選択状態(グローバル設定) |
| roundingRule | string (enum) | NOT NULL | `"ROUND"` \| `"FLOOR"` \| `"CEIL"`、既定 `"ROUND"` | 端数処理方式(エッジケース2) |
| roundingUnit | integer (enum値) | NOT NULL | `1` \| `10` \| `100`、既定 `1` | 丸め単位(円) |
| lastSalaryEntryId | string (UUIDv4) | NULL可 | FK → SalaryEntry.salaryEntryId | 直近の給料入力への参照(①画面の初期表示補助等に使用) |
| updatedAt | string (ISO8601 datetime) | NOT NULL | — | 更新日時 |

---

## 3. 画面遷移図

4画面(①給料入力画面/②振り分け設定画面/③結果画面/④金額調整画面)間の遷移とデータフローを以下に示す。矢印ラベルにやり取りされるデータ項目を明記する。

```mermaid
flowchart TD
    Start([アプリ起動]) --> CheckRule{デフォルト振り分け<br/>ルール登録済みか?}

    CheckRule -->|"いいえ(初回起動 or カテゴリー0件)"| S2a["②振り分け設定画面<br/>(初回セットアップ)"]
    CheckRule -->|はい| S1["①給料入力画面"]

    S2a -->|"categories[]:<br/>{name, percentage, colorCode, displayOrder}"| SaveRule[/"Category保存<br/>= デフォルトルール確定"/]
    SaveRule -->|保存完了| S1

    S1 -->|"amount(円), entryDate, memo"| Engine[/"振り分け計算エンジン<br/>calculatedAmount = amount × percentage ÷ 10000"/]
    Engine -->|"salaryEntryId,<br/>allocations[]: {categoryId, name, percentage, calculatedAmount, colorCode}"| S3["③結果画面<br/>(円グラフ + リスト)"]

    S1 -.->|"カテゴリーを編集(メニュー)"| S2b["②振り分け設定画面<br/>(編集)"]
    S2b -.->|"更新後 categories[]<br/>(合計100%チェック)"| S1

    S3 -->|"allocationId, adjustedAmount(編集開始値)"| S4["④金額調整画面"]
    S4 -->|"newAmount, adjustmentMode<br/>(AUTO_BALANCE / WARN_ONLY)"| Recalc[/"再配分 / 差額判定"/]
    Recalc -->|"allocations[]更新後の全件<br/>+ AllocationAdjustmentLog"| S3

    S3 -.->|"カテゴリー構成を変更したい"| S2b
    S3 --> Next(["次回給料入力へ<br/>(①へ戻る / 終了)"])
```

### 3.1 画面ごとの入出力サマリ

| 画面 | 主な表示要素 | 受け取るデータ(入力元) | 渡すデータ(遷移先) |
|------|--------------|--------------------------|----------------------|
| ①給料入力画面 | 給料金額入力欄、直近入力の参照表示、次へボタン | `AppSetting.lastSalaryEntryId`経由の直近履歴(任意表示) | `amount`, `entryDate`, `memo` → 振り分け計算エンジンへ |
| ②振り分け設定画面 | カテゴリー一覧(スライダー/数値入力)、追加/編集/削除、合計%表示 | 既存`Category[]`(初回は空またはサンプル) | 更新後の`categories[]`(name, percentage, colorCode, displayOrder) → `Category`保存 |
| ③結果画面 | 円グラフ、カテゴリー別リスト(%と¥同時表示)、未配分警告(あれば) | `Allocation[]`(計算結果 or 過去の調整結果) | 個別`allocationId`と現在の`adjustedAmount` → ④へ |
| ④金額調整画面 | 対象カテゴリーの金額編集欄、調整モード切替(AUTO_BALANCE/WARN_ONLY) | 対象`Allocation`の現在値 | `newAmount`, `adjustmentMode` → 再配分/差額判定エンジンへ、結果を③へ反映 |

---

## 4. 技術スタック選定

### 4.1 永続化方式の比較

| 永続化方式 | 概要 | メリット | デメリット | 本アプリへの適合度 |
|------------|------|----------|------------|----------------------|
| **LocalStorage** | ブラウザ標準のキー・バリュー文字列ストレージ(同期API、容量目安5MB) | 実装が最も簡単。追加ライブラリ不要。小規模データなら十分高速 | 構造化データ・リレーション・インデックス検索に弱い(毎回JSON全体をシリアライズ/デシリアライズ)。トランザクション制御がない。容量制限が厳しく月次履歴を長期蓄積すると圧迫される可能性 | △(MVPの最短実装には使えるが、5エンティティ・将来の月次履歴蓄積を考えると中期的にスケールしない) |
| **IndexedDB**(Dexie.js等でラップ) | ブラウザ標準の非同期NoSQL型オブジェクトストア。インデックス・トランザクション・大容量(数百MB〜)対応 | 構造化データとリレーション(salaryEntryId等での検索)に対応。トランザクションで整合性を保てる。オフライン完結。容量が大きい | 生APIはやや複雑(Dexie.js等のラッパー導入が実質必須)。ブラウザ間仕様差(Safari等)に注意が必要。デバイス間同期は自前実装が必要 | ◎(5エンティティ・履行履歴・将来の月次比較まで見据えて最も適合) |
| **SQLite(ローカルファイルDB)**(モバイル/デスクトップ想定、`expo-sqlite`, `better-sqlite3`, Tauri+`rusqlite`等) | ネイティブアプリ/デスクトップアプリ内に単一ファイルDBを保持 | 本格的なSQL・複雑な集計クエリ(月次比較、予算対比等)に強い。トランザクション・制約(CHECK制約等)をDBレベルで強制できる | Web(ブラウザ)単体では利用不可(ネイティブ/デスクトップ限定)。プラットフォームごとにブリッジ実装が必要 | ○(モバイルネイティブ/デスクトップを選ぶ場合の第一候補級。Web中心なら候補外) |
| **バックエンドDB**(例: PostgreSQL, Firebase/Supabase等のクラウドDB) | サーバー側にデータを保持し、クライアントはAPI経由でアクセス | 複数デバイス間の同期・バックアップが容易。将来Web版/モバイル版を同時展開しやすい。管理者側での分析も可能 | ローカル完結の前提に反する。給料という機密性の高い個人情報を外部送信するプライバシー上のハードル。サーバー運用・監視コストが発生。オフライン時に利用不可(オフライン対応には追加のキャッシュ実装が必要) | △(要件が「ローカル完結第一候補」であるため今回は代替案止まり。将来複数デバイス同期が必須要件化した場合に再検討) |

### 4.2 プラットフォームの比較(参考、未確定)

| プラットフォーム候補 | 技術例 | メリット | デメリット |
|------------------------|--------|----------|------------|
| Web(PWA/SPA) | React + TypeScript + Vite、`vite-plugin-pwa` | 1コードベースでPC/モバイルブラウザに対応。配布(ストア審査)不要で即時更新。IndexedDBとの組み合わせが自然 | オフライン動作のためService Worker設定が必要。ネイティブほどのUX(通知等)は弱い |
| モバイルネイティブ | React Native / Flutter + SQLite | ストア経由の配布、プッシュ通知等ネイティブ機能に強い | ビルド・審査コストが発生。IndexedDBは使えず別の永続化実装が必要 |
| デスクトップ | Electron / Tauri + SQLite or IndexedDB(WebView) | PCでのオフライン完結アプリとして自然。ファイルシステムへの直接アクセスも可能 | 配布・自動更新の仕組みが別途必要。Electronは配布サイズが大きい(Tauriは軽量) |

### 4.3 選定結果

**第一候補(推奨スタック)**

- プラットフォーム: **Web(PWA/SPA)** — React 18 + TypeScript + Vite、`vite-plugin-pwa`でオフライン対応
- 永続化: **IndexedDB**(`Dexie.js`でラップ)
- 状態管理: Zustand(または React Context + useReducer)
- グラフ描画: Recharts(円グラフ・ドーナツグラフに対応、任意機能「円グラフ視覚化」にも直結)
- アーキテクチャ: UI層 → ドメイン層(`AllocationCalculator`等、セクション1.3のアルゴリズムを純粋関数として実装、ストレージ非依存)→ リポジトリ層(`CategoryRepository` / `SalaryEntryRepository` / `AllocationRepository` / `SettingRepository`が Dexie.js をラップ)という3層構成とし、次フェーズの「コア振り分けロジック実装」はドメイン層の純粋関数実装から着手できるようにする

**選定理由**: 要件で「ローカル完結を第一候補」とされている点、5エンティティのリレーション(給料×カテゴリー×調整履歴)を扱う必要がある点、将来の任意機能(月次履歴保存・前月比較・予算対比)でデータ量が増えていく点を踏まえると、LocalStorageでは構造的にスケールしない。IndexedDBは追加インフラなしにオフライン完結を実現しつつ、トランザクション・インデックスにより将来の集計機能(前月比較等)にも対応しやすい。またWeb(PWA)を選ぶことでプラットフォーム未確定というリスクを緩和できる(1つのコードベースがPC/モバイルブラウザ双方で動作し、後日Capacitor等でネイティブラップすることも可能)。

**代替候補A(実装最速・小規模MVP向け)**: LocalStorageのみ + React。理由: 実装コストが最も低く、検証目的の使い捨てMVPであれば十分。ただしデータ構造がリレーション5種に及ぶこと、将来の履歴蓄積を考えると本採用は推奨しない。

**代替候補B(クラウド同期が要件化した場合)**: Next.js(BFF) + PostgreSQL(Supabase等) + Prisma ORM。理由: 複数デバイス間の同期・自動バックアップ・将来のWebサービス化に強い。ただし「ローカル完結第一候補」「給料情報を外部送信したくない」という前提と衝突するため、要件が明確にクラウド同期必須へ変わった場合にのみ採用を検討する。

**代替候補C(モバイルネイティブ/デスクトップを選ぶ場合)**: React Native または Tauri + SQLite。理由: よりリレーショナルなクエリ(月次比較・予算対比のSQL集計)が必要になった場合や、ストア配布・ネイティブ機能(通知等)が要件化した場合の拡張先として有効。
