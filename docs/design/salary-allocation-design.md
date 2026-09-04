# 家計簿アプリ「給料自動振り分け機能」設計書

- **バージョン**: v1.0(設計フェーズ)
- **対象範囲**: 「給料を入力すると設定済みカテゴリーへ自動的に%配分する」コア機能
- **担当フェーズ**: プロダクト設計(要件定義・データモデル・画面遷移・技術スタック選定)。実装は次フェーズ。

## 前提条件(未確定事項の明示)

本設計は以下を**仮の前提**として進める。いずれも未確定であり、次フェーズ開始前に確定させることを推奨する。

| # | 項目 | 本書での仮定 | 未確定の理由・代替の可能性 |
|---|---|---|---|
| A1 | プラットフォーム | Webブラウザ上で動作するSPA(将来PWA化してオフライン対応)を主軸に設計する | ネイティブアプリ(React Native/Flutter)やデスクトップアプリ(Electron/Tauri)への転用も排除しない。データモデル・画面遷移・エッジケース対処方針はプラットフォーム非依存で設計しているため、いずれに転用しても再設計コストは小さい想定 |
| A2 | データ永続化方式 | **ローカル完結**(ブラウザ内DB)を第一候補とする(詳細はセクション4) | 将来的な複数デバイス同期・家族共有等の要求が確定した場合はバックエンドDB方式へ移行、または併用(ローカルキャッシュ+同期)を検討 |
| A3 | 収入の形態 | 「単一の手取り給料額」を1回の入力単位とする | 副業収入・複数口座の合算等はスコープ外(将来拡張時にSalaryエンティティを分割/拡張) |
| A4 | 通貨・数値精度 | 日本円(JPY)のみ、金額は整数(小数不可)、割合は小数第1位まで許容 | 多通貨対応は将来拡張 |
| A5 | 利用者 | 個人利用(単一ユーザー)を前提 | 家族共有等のマルチユーザーは任意機能スコープ外だが、データモデル上は`userId`を後付けしやすい構造にしておく |

---

## セクション1: 要件定義書

### 1.1 必須機能(優先度付き)

実装順序・依存関係に基づき優先度を付与する。P0は他機能が成立するための前提条件、P1はP0完成後に価値を積む機能。

| 優先度 | 機能 | 要件番号 | 概要 |
|---|---|---|---|
| P0 | カテゴリーと割合の自由な編集・追加・削除 | ⑤ | 振り分け設定画面の基盤。配分先が定義されなければ②③は成立しない。初回起動時はデフォルトカテゴリー(生活費・貯金・投資・娯楽費・予備費)を自動生成する |
| P0 | 手取り給料の入力 | ① | 全フローの起点。振り分け計算の元本(`totalAmount`) |
| P0 | カテゴリーへの%自動振り分け | ② | 給料×割合から金額を自動計算するコアロジック。端数処理を含む(1.3節参照) |
| P0 | 割合(%)と金額(円)の同時表示 | ③ | 結果画面で全カテゴリーについて`percentage`と`finalAmount`を並記する。ユーザーが直感的に配分を把握できることが本アプリの中核価値 |
| P1 | 振り分け後の金額を手動調整(残額自動調整/差額警告表示の選択) | ④ | 結果確定前の微調整。自動計算値をそのまま使わないケースに対応 |
| P1 | 振り分けルールのデフォルト保持(次回引き継ぎ) | ⑥ | リピート利用時に毎回カテゴリー・割合を再設定させない。Categoryエンティティ自体が「現在のデフォルトルール」を表す(2.1節参照) |

> P0の4機能が揃った時点で、給料入力→自動振り分け→結果確認という最小フローが成立する(MVP)。P1の2機能は、そのMVPの上に「精度」と「継続利用の効率」を積むものとして位置づける。

### 1.2 任意機能(優先度付き)

| 優先度 | 機能 | 概要 | 依存関係・実装コスト所感 |
|---|---|---|---|
| P2 | 円グラフ視覚化 | 結果画面にカテゴリー別配分の円グラフを表示 | 既存の`CategoryAllocation`をそのまま可視化するのみで、新規データモデルが不要。実装コストが最も低く、UX向上効果が高いため任意機能内で最優先 |
| P3 | 月次履歴保存 | `AllocationResult`を確定(`CONFIRMED`)時に月単位で永続化し、一覧表示できるようにする | 実質的にはAllocationResultを削除せず蓄積するだけで実現できるが、一覧UI・月選択UIが追加で必要。P4群の前提となる |
| P4 | 前月比較 | 直前の`yearMonth`の`AllocationResult`とカテゴリー別に差分表示 | 月次履歴保存に依存。比較ロジック(カテゴリーの追加/削除があった場合の名寄せ)がやや複雑 |
| P4 | 予算対比 | カテゴリー別に予算(`Budget`エンティティ、2.6節)を設定し、実績との差分・達成率を表示 | 月次履歴保存に依存。新規エンティティ`Budget`の追加が必要なため、前月比較と同等かやや実装コストが高い |

### 1.3 画面別データフロー(明文化)

想定画面は4つ。各画面の入力・処理・出力・遷移先を以下に明文化する。

#### 画面①: 給料入力画面

| 項目 | 内容 |
|---|---|
| 目的 | 当月の手取り給料額を確定する |
| 入力 | `amount`(手取り給料額・必須)、`yearMonth`(対象年月・デフォルトは当月)、`memo`(任意) |
| 画面内処理 | 入力値の妥当性検証(1以上、上限値以下の整数)。同一`yearMonth`の`Salary`が既に存在する場合は上書き確認を表示 |
| 出力(永続化) | `Salary`レコードを1件作成/更新 |
| 出力(次画面への引き渡し) | `Salary.id`, `Salary.amount` |
| 遷移先 | 保存済みの`Category`が0件(初回起動等)の場合は、まずデフォルトカテゴリーを自動生成した上で②へ。1件以上存在する場合は直接②へ |

#### 画面②: 振り分け設定画面

| 項目 | 内容 |
|---|---|
| 目的 | 配分先カテゴリーと割合(%)を確定する。ここで確定した内容が次回のデフォルトになる(要件⑥) |
| 入力 | 前回保存済みの`Category[]`(初回はデフォルト5カテゴリー) |
| 画面内処理 | カテゴリーの追加・削除・名称変更・割合変更。リアルタイムで「割合合計」を表示し、100%との差分を可視化(1.4節エッジケース#1)。金額プレビュー(`totalAmount × percentage ÷ 100`の概算)を割合の横に同時表示 |
| 出力(永続化) | `Category[]`を更新(合計100%のバリデーション成功時のみ保存可能)。この保存内容が次回給料入力時のデフォルトルールとなる |
| 出力(次画面への引き渡し) | 確定した`Category[]`、①で確定した`Salary.amount` |
| 遷移先 | 「次へ」で③へ(このとき振り分け計算を実行し`AllocationResult`+`CategoryAllocation[]`を`DRAFT`状態で生成)。③から「設定を修正する」で戻ってくる場合もある |

#### 画面③: 結果画面

| 項目 | 内容 |
|---|---|
| 目的 | カテゴリー別の配分結果を確認し、確定する |
| 入力 | `AllocationResult`(status=`DRAFT`)、`CategoryAllocation[]` |
| 画面内処理 | 各カテゴリーについて`percentage`と`finalAmount`を同時表示(要件③)。任意機能有効時は円グラフを表示。`diffAmount`が0でない場合は警告表示 |
| 出力(永続化) | 「確定」操作時に`AllocationResult.status`を`CONFIRMED`に変更し`confirmedAt`を記録(以降、月次履歴として保持) |
| 出力(次画面への引き渡し) | ④へ遷移する場合は現在の`CategoryAllocation[]`一式 |
| 遷移先 | 「金額を調整する」→④。「設定を修正する」→②(この場合、②での再確定により`AllocationResult`は再計算される)。「確定」→完了(任意機能: 履歴一覧・トップ画面等) |

#### 画面④: 金額調整画面

| 項目 | 内容 |
|---|---|
| 目的 | 自動計算された配分金額を手動で調整する |
| 入力 | `CategoryAllocation[]`(現在の`finalAmount`)、調整モード選択(`AUTO_BALANCE`=残額自動調整 / `WARN_DIFF`=差額警告表示。初期値は`AppSettings.defaultAdjustmentMode`) |
| 画面内処理 | ユーザーが任意のカテゴリーの金額を編集すると、選択中モードに応じて以下いずれかを実行 (1.4節エッジケース#4に詳細アルゴリズム記載)。①`AUTO_BALANCE`: 編集されたカテゴリーをロックし、他カテゴリーへ差額を割合比で再配分。②`WARN_DIFF`: 自動調整せず`diffAmount`を再計算し、0でなければ警告バナーを表示して保存操作を無効化 |
| 出力(永続化) | `CategoryAllocation.adjustedAmount`, `isLocked`, `AllocationResult.diffAmount`, `AllocationResult.adjustmentMode`を更新 |
| 出力(次画面への引き渡し) | 更新済み`CategoryAllocation[]` |
| 遷移先 | 「保存して結果画面へ戻る」→③(`WARN_DIFF`モードでは`diffAmount=0`になるまで遷移不可) |

### 1.4 エッジケース一覧と対処方針

指定された4件を含め、実装時に必ず考慮すべきケースを以下にまとめる。

#### #1 割合合計100%制約(合計 ≠ 100%)

- **発生条件**: 振り分け設定画面でカテゴリーの追加・削除・割合変更を行った結果、`Σ percentage ≠ 100`になる。
- **対処方針**:
  1. 画面②で編集する度にリアルタイムで合計値を再計算し、常時表示する(例:「合計 97%(残り+3%)」)。
  2. 合計が100%でない間は「次へ」ボタンを無効化し、保存不可とする(データ層の不整合を防ぐ)。
  3. 利便性のため「自動正規化」ボタンを用意し、押下時は各カテゴリーの現在の割合比を保ったまま合計100%になるよう比例調整する(例: 現在の割合に`100 / 現在の合計`を乗算し、小数第1位で丸め、丸め誤差は最大割合のカテゴリーに加算)。ただしこれはユーザーの明示操作でのみ実行し、自動では発火させない。

#### #2 端数処理(割合から金額への変換で生じる丸め誤差)

- **発生条件**: `totalAmount × percentage ÷ 100`が整数にならない(例: 給料253,000円 × 33.3% = 84,249.9円)。各カテゴリーを丸めると、合計が`totalAmount`と一致しなくなる可能性がある。
- **対処方針**: 以下のアルゴリズムで、丸め後も`Σ calculatedAmount = totalAmount`を必ず保証する。

```text
1. 各カテゴリー i について raw[i] = totalAmount * percentage[i] / 100 を計算(小数)
2. rounded[i] = round(raw[i] / roundingUnit) * roundingUnit で四捨五入
   (roundingUnit は AppSettings.roundingUnit、デフォルト1円)
3. diff = totalAmount - Σ rounded[i] を計算(丸め誤差の総量。通常は数円〜数十円)
4. 誤差の割り当て先カテゴリーを決定する(AppSettings.remainderTargetStrategy):
   - "LARGEST_PERCENTAGE"(デフォルト): percentage が最大のカテゴリー
     (同率が複数ある場合は sortOrder が最小のもの)
   - "SPECIFIC_CATEGORY": remainderTargetCategoryId で指定されたカテゴリー固定
     (例: 「予備費」に常に誤差を集約する運用も選択可能)
5. rounded[target] += diff  →  この時点で Σ rounded[i] = totalAmount が成立
6. calculatedAmount[i] = rounded[i] として CategoryAllocation を生成
```

#### #3 カテゴリー0件

- **発生条件**: (a) 初回起動時にまだカテゴリーが1件も設定されていない。(b) 振り分け設定画面で全カテゴリーを削除しようとする。
- **対処方針**:
  1. 初回起動時(a): 給料入力画面から振り分け設定画面へ遷移する直前に、システムがデフォルトカテゴリー5件(生活費20%・貯金20%・投資20%・娯楽費20%・予備費20%)を自動生成する。ユーザーは以降自由に編集できる。
  2. 削除操作時(b): カテゴリーが残り1件の状態では削除操作自体を無効化する(「最低1カテゴリーは必要です」というインラインメッセージを表示)。`Category`エンティティのバリデーションとしても「件数 ≥ 1」を必須制約とする(2.1節)。
  3. データ不整合からの復旧: ストレージ破損等により`Category`テーブルが空の状態で振り分け設定画面が開かれた場合も、(a)と同じデフォルト生成ロジックを実行して自動修復する。

#### #4 手動調整時の丸め誤差(残額自動調整モードでの再比例配分)

- **発生条件**: 金額調整画面(`AUTO_BALANCE`モード)で1カテゴリーの金額を手動編集した際、残りのカテゴリーへ差額を割合比で再配分すると、#2と同様に丸め誤差が発生する。
- **対処方針**: 以下のアルゴリズムで再配分後も`Σ finalAmount = totalAmount`を保証する。

```text
入力: 編集対象カテゴリー edited、新しい金額 newAmount、現在の CategoryAllocation[] all

1. edited.adjustedAmount = newAmount, edited.isLocked = true とする
   (直接編集された行は再配分の対象から除外し、以後この値を尊重する)
2. others = all のうち isLocked = false の行(ロック済みの他カテゴリーも除外)
3. remaining = totalAmount - Σ(isLocked = true の finalAmount)
   ※ 全カテゴリーがロック済み(others が空)の場合は #4-b (下記) を参照
4. othersPercentTotal = Σ(others の percentage)  ※ 元の設定割合を維持したまま比例配分するため
5. others の各カテゴリー j について:
     raw[j] = remaining * (percentage[j] / othersPercentTotal)
     rounded[j] = round(raw[j] / roundingUnit) * roundingUnit
6. diff = remaining - Σ rounded[j]
7. #2 と同じ誤差集約ルールで diff を others 内の対象カテゴリーへ加算
8. others の finalAmount = adjustedAmount = rounded[j] として更新
9. AllocationResult.diffAmount = totalAmount - Σ(全カテゴリーの finalAmount) を再計算
   (正常系では常に 0 になる)
```

- **#4-b 全カテゴリーがロック済みで再配分先が無い場合**: `others`が空になった場合は再配分を実行せず、`diffAmount`をそのまま表示して警告する(実質的に`WARN_DIFF`相当の挙動にフォールバックする)。ユーザーにロック解除を促すメッセージを表示する。

#### その他の関連エッジケース

| # | エッジケース | 対処方針 |
|---|---|---|
| #5 | 給料額が0または不正値(負数・非数値・上限超過) | 画面①で入力時にクライアント側バリデーション(1以上、上限1億円以下の整数)を行い、不正値では「次へ」を無効化する |
| #6 | カテゴリー名の重複 | 保存時に名称を正規化(前後空白除去・大文字小文字/全角半角統一)して比較し、重複時はインラインエラーを表示して保存をブロックする |
| #7 | 差額警告表示モードで警告を無視して確定しようとする | `AllocationResult.status`を`CONFIRMED`にする処理は、アプリケーション層で必ず`diffAmount === 0`を検証し、非0の場合は例外的に確定処理自体を拒否する(UIのボタン無効化だけでなくロジック層でも二重に防御する) |
| #8 | 振り分けルール引き継ぎ時にカテゴリー構成が変更されている | `CategoryAllocation`は生成時点で`categoryNameSnapshot`・`percentage`を独立して保持するため、後から`Category`本体の名称や割合が変わっても過去の`AllocationResult`(確定済み履歴)は影響を受けない(2.4節参照) |
| #9 | 同一`yearMonth`に対して給料を再入力した場合 | 既存の`Salary`・`AllocationResult`が存在する場合は上書き確認モーダルを表示し、承諾時は既存レコードを更新(履歴は1件のみ保持し、月次履歴保存機能では最新の確定状態を採用) |

---

## セクション2: データモデル定義

すべてのID(`id`, 各`*Id`)は **UUID v4文字列** を採用する(ローカル完結・バックエンドDBいずれの永続化方式でも共通で扱えるため。連番IDのような自動採番機構に依存しない)。日時は **ISO 8601形式の文字列**(例: `2026-09-04T09:00:00.000Z`)で統一する。

### 2.1 Category(カテゴリー・振り分けルールの単位)

現在有効な「デフォルト振り分けルール」を表すマスタデータ。振り分け設定画面での編集がそのまま次回のデフォルトになる(要件⑥)。

| フィールド名 | 型 | 制約・値域 | 説明 |
|---|---|---|---|
| `id` | string(UUID) | 必須、一意 | カテゴリー識別子 |
| `name` | string | 必須、1文字以上20文字以下、全カテゴリー内で重複不可(正規化比較) | カテゴリー表示名(例: 生活費、貯金、投資、娯楽費、予備費) |
| `percentage` | number | 必須、0以上100以下、小数第1位まで、**全カテゴリーの合計 = 100.0** | 配分割合(%) |
| `sortOrder` | integer | 必須、0以上、カテゴリー内で一意 | 表示順序 |
| `colorCode` | string | 任意、正規表現 `^#[0-9A-Fa-f]{6}$`、未指定時はパレットから自動割当 | 円グラフ表示用の色(任意機能向け) |
| `isProtected` | boolean | 必須、デフォルト`false` | `true`の場合、削除操作の優先保護対象とする(初期カテゴリー等)。ただし最終的な削除制約は件数(下記)で一元管理する |
| `createdAt` | string(ISO8601) | 必須 | 作成日時 |
| `updatedAt` | string(ISO8601) | 必須 | 更新日時 |

**エンティティ制約**:
- カテゴリー件数は **1件以上**(0件は許容しない。エッジケース#3参照)。
- `Σ percentage = 100.0`(誤差許容 ±0。保存時にアプリ層で検証し、不一致時は保存を拒否)。
- `name`は同一集合内で重複不可。

### 2.2 Salary(給料入力)

| フィールド名 | 型 | 制約・値域 | 説明 |
|---|---|---|---|
| `id` | string(UUID) | 必須、一意 | 給料入力の識別子 |
| `amount` | integer | 必須、1以上100,000,000以下、円単位(小数不可) | 手取り給料額 |
| `yearMonth` | string | 必須、正規表現 `^\d{4}-(0[1-9]|1[0-2])$` | 対象年月(例: `2026-09`) |
| `inputDate` | string(ISO8601 date, `YYYY-MM-DD`) | 必須 | 実際にユーザーが入力した日付 |
| `memo` | string | 任意、0文字以上200文字以下 | 備考(任意入力) |
| `createdAt` | string(ISO8601) | 必須 | 作成日時 |
| `updatedAt` | string(ISO8601) | 必須 | 更新日時 |

**エンティティ制約**: 同一`yearMonth`のレコードが既に存在する状態で新規入力が行われた場合は上書き確認を要する(エッジケース#9)。

### 2.3 AllocationResult(振り分け結果ヘッダ)

1回の給料入力に対する振り分け処理全体を表すヘッダレコード。

| フィールド名 | 型 | 制約・値域 | 説明 |
|---|---|---|---|
| `id` | string(UUID) | 必須、一意 | 識別子 |
| `salaryInputId` | string(UUID) | 必須、外部キー → `Salary.id` | 元になった給料入力 |
| `totalAmount` | integer | 必須、1以上、`Salary.amount`のスナップショット | 振り分け対象総額(給料が後で変更されても本結果は不変) |
| `adjustmentMode` | enum(`"AUTO_BALANCE"` \| `"WARN_DIFF"`) | 必須、デフォルトは`AppSettings.defaultAdjustmentMode`を継承 | 手動調整時の挙動(残額自動調整 / 差額警告表示) |
| `status` | enum(`"DRAFT"` \| `"CONFIRMED"`) | 必須、初期値`"DRAFT"` | 下書き / 確定済み |
| `diffAmount` | integer | 必須、計算値(保存不要な派生値としても良い)。`= totalAmount - Σ CategoryAllocation.finalAmount` | 未配分・超過配分の差額。`status = "CONFIRMED"`の場合は**必ず0** |
| `roundingUnit` | integer | 必須、`{1, 10, 100}`のいずれか、デフォルト`1` | 金額の丸め単位(円) |
| `confirmedAt` | string(ISO8601) \| null | 確定時のみ必須 | 確定日時 |
| `createdAt` | string(ISO8601) | 必須 | 作成日時 |
| `updatedAt` | string(ISO8601) | 必須 | 更新日時 |

**エンティティ制約**: `status = "CONFIRMED"`への遷移は`diffAmount = 0`の場合のみ許可する(エッジケース#7)。`Salary`との対応は基本1:1(同一給料入力の再編集は同レコードを更新する。複数版の履行履歴を残す要件が将来生じた場合は別途スキーマ拡張で対応)。

### 2.4 CategoryAllocation(カテゴリー別配分明細)

`AllocationResult`1件に対して、カテゴリー数と同数生成される明細行。

| フィールド名 | 型 | 制約・値域 | 説明 |
|---|---|---|---|
| `id` | string(UUID) | 必須、一意 | 識別子 |
| `allocationResultId` | string(UUID) | 必須、外部キー → `AllocationResult.id` | 紐づく振り分け結果 |
| `categoryId` | string(UUID) \| null | 元カテゴリー削除済みの場合のみ`null`許容、外部キー → `Category.id` | 参照元カテゴリー |
| `categoryNameSnapshot` | string | 必須、1文字以上20文字以下 | 計算時点のカテゴリー名(後から`Category.name`が変更/削除されても履歴の整合性を保つためのスナップショット) |
| `percentage` | number | 必須、0以上100以下、小数第1位まで | 計算時点の割合スナップショット |
| `calculatedAmount` | integer | 必須、0以上 | 自動計算金額(端数調整済み、同一`allocationResultId`内でΣ = `totalAmount`) |
| `adjustedAmount` | integer \| null | 任意、0以上 | 手動調整後の金額。`null`は未調整(=`calculatedAmount`を採用)を意味する |
| `finalAmount` | integer | 必須、0以上、導出値 `= adjustedAmount ?? calculatedAmount` | 表示・保存用の確定金額 |
| `isLocked` | boolean | 必須、デフォルト`false` | `true`の場合、残額自動調整(`AUTO_BALANCE`)時の再配分対象から除外する |
| `sortOrder` | integer | 必須、0以上 | 表示順(`Category.sortOrder`を計算時点でコピー) |

**エンティティ制約**: 同一`allocationResultId`に属する全行の`calculatedAmount`の合計は必ず`AllocationResult.totalAmount`と一致する(エッジケース#2のアルゴリズムで保証)。

### 2.5 AppSettings(アプリ設定・シングルトン)

| フィールド名 | 型 | 制約・値域 | 説明 |
|---|---|---|---|
| `id` | string | 固定値`"default"`、必須 | シングルトン識別子(1レコードのみ存在) |
| `defaultAdjustmentMode` | enum(`"AUTO_BALANCE"` \| `"WARN_DIFF"`) | 必須、デフォルト`"WARN_DIFF"` | 金額調整画面を開いた際の初期モード(安全側のデフォルトとして警告表示を採用) |
| `roundingUnit` | integer | 必須、`{1, 10, 100}`、デフォルト`1` | 全計算共通の丸め単位(円) |
| `remainderTargetStrategy` | enum(`"LARGEST_PERCENTAGE"` \| `"SPECIFIC_CATEGORY"`) | 必須、デフォルト`"LARGEST_PERCENTAGE"` | 端数誤差の割り当て先決定方式 |
| `remainderTargetCategoryId` | string(UUID) \| null | `remainderTargetStrategy = "SPECIFIC_CATEGORY"`の場合のみ必須 | 誤差を常に集約するカテゴリー(例: 予備費) |
| `lastUsedYearMonth` | string \| null | 正規表現 `^\d{4}-(0[1-9]|1[0-2])$` | 直近で入力した対象年月(給料入力画面の初期値に利用) |
| `updatedAt` | string(ISO8601) | 必須 | 更新日時 |

### 2.6 Budget(予算・任意機能「予算対比」向けの拡張エンティティ)

任意機能実装時に追加するエンティティ。P0〜P1の必須機能実装には不要。

| フィールド名 | 型 | 制約・値域 | 説明 |
|---|---|---|---|
| `id` | string(UUID) | 必須、一意 | 識別子 |
| `categoryId` | string(UUID) | 必須、外部キー → `Category.id` | 対象カテゴリー |
| `yearMonth` | string | 必須、正規表現 `^\d{4}-(0[1-9]|1[0-2])$` | 対象年月 |
| `budgetAmount` | integer | 必須、0以上 | 予算額(円) |
| `createdAt` | string(ISO8601) | 必須 | 作成日時 |
| `updatedAt` | string(ISO8601) | 必須 | 更新日時 |

> 「月次履歴保存」「前月比較」は新規エンティティ追加なしで実現できる。`AllocationResult`を`status = "CONFIRMED"`のまま削除せず蓄積し、`Salary.yearMonth`で検索・並び替えれば履歴一覧・前月比較の両方に対応できる。

### 2.7 エンティティ関連図(補足)

```mermaid
erDiagram
    CATEGORY ||--o{ CATEGORY_ALLOCATION : "参照される"
    SALARY ||--|| ALLOCATION_RESULT : "1件の給料入力に対し1件生成"
    ALLOCATION_RESULT ||--|{ CATEGORY_ALLOCATION : "内訳を持つ"
    CATEGORY ||--o{ BUDGET : "任意機能_予算を持つ"

    CATEGORY {
        string id PK
        string name
        number percentage
        int sortOrder
        string colorCode
        boolean isProtected
    }
    SALARY {
        string id PK
        int amount
        string yearMonth
        string inputDate
    }
    ALLOCATION_RESULT {
        string id PK
        string salaryInputId FK
        int totalAmount
        string adjustmentMode
        string status
        int diffAmount
    }
    CATEGORY_ALLOCATION {
        string id PK
        string allocationResultId FK
        string categoryId FK
        string categoryNameSnapshot
        number percentage
        int calculatedAmount
        int adjustedAmount
        int finalAmount
        boolean isLocked
    }
    BUDGET {
        string id PK
        string categoryId FK
        string yearMonth
        int budgetAmount
    }
```

---

## セクション3: 画面遷移図(Mermaid)

4画面の遷移と、各遷移で受け渡されるデータ・主要な判定ロジック(合計100%チェック・差額チェック)を明示する。

```mermaid
flowchart TD
    Start(["アプリ起動"]) --> HasRule{"保存済みカテゴリーが存在する?"}
    HasRule -->|"No (初回起動)"| Onboard["初期カテゴリーを自動作成<br/>生活費/貯金/投資/娯楽費/予備費 (各20%)"]
    HasRule -->|"Yes"| S1
    Onboard --> S1

    S1["① 給料入力画面<br/>入力: 手取り給料額(amount), 対象年月(yearMonth)"]
    S1 -->|"Salary保存 → amountを次画面へ渡す"| S2

    S2["② 振り分け設定画面<br/>表示/編集: Category一覧(name, percentage)<br/>操作: 追加・削除・%変更"]
    S2 -->|"カテゴリー編集"| S2
    S2 -->|"次へ"| PctCheck{"Σ percentage = 100 ?"}
    PctCheck -->|"No: 警告表示・保存不可"| S2
    PctCheck -->|"Yes: Categoryを保存(次回デフォルト化)"| Calc

    Calc["振り分け計算<br/>calculatedAmount = round(amount × percentage/100)<br/>丸め誤差は最大配分カテゴリーへ加算し Σ=amount を保証"]
    Calc -->|"AllocationResult(DRAFT)+CategoryAllocation[]生成"| S3

    S3["③ 結果画面<br/>表示: カテゴリー毎の percentage と finalAmount を並記<br/>(任意) 円グラフ表示"]
    S3 -->|"設定を修正する"| S2
    S3 -->|"金額を調整する"| S4
    S3 -->|"確定"| Confirm["AllocationResult.status=CONFIRMED<br/>履歴として永続化"]
    Confirm --> End(["完了"])

    S4["④ 金額調整画面<br/>入力: adjustedAmount<br/>選択: adjustmentMode"]
    S4 -->|"モード: 残額自動調整"| Auto["他カテゴリーへ差額をpercentage比で再配分<br/>丸め誤差は最大配分カテゴリーへ加算"]
    Auto -->|"finalAmountを更新"| S3
    S4 -->|"モード: 差額警告表示"| DiffCheck{"diffAmount = 0 ?"}
    DiffCheck -->|"No: 警告バナー表示・確定不可"| S4
    DiffCheck -->|"Yes: 保存"| S3
```

**補足(次回起動時のデフォルト引き継ぎ、要件⑥)**: 画面②で保存された`Category[]`はグローバルなマスタデータであるため、次回「完了」から再度①→②のフローに入った際、`HasRule`は常に`Yes`となり、②は前回保存済みの`Category[]`を初期表示する。ユーザーが②を一切編集しなければ、そのまま同じ配分ルールが再利用される。

---

## セクション4: 技術スタック選定(データ永続化方式)

前提条件A2の通り「ローカル完結」を第一候補とするが、ローカル内でも **localStorage** と **IndexedDB** の2方式があるため、本セクションでは指定の3方式(ローカルストレージ・IndexedDB・バックエンドDB)を比較したうえで選定する。

### 4.1 比較表

| 比較項目 | ローカルストレージ(localStorage) | IndexedDB | バックエンドDB(例: Node.js + PostgreSQL、または Firebase/Supabase等のBaaS) |
|---|---|---|---|
| データ構造の適合性 | 文字列キー/値のみ。`Category`/`Salary`/`AllocationResult`/`CategoryAllocation`のような関連を持つ複数エンティティは、JSONに直列化した単一Blobとして保持せざるを得ない | オブジェクトストア(≒テーブル)を実体ごとに分離でき、インデックス(例: `yearMonth`)による検索が可能。本アプリのエンティティ構造と自然に対応する | リレーショナル/ドキュメントいずれでも、複数エンティティ・外部キー・トランザクションをネイティブにサポート |
| 容量 | 一般に5〜10MB程度(ブラウザ依存) | 数百MB〜(ブラウザ依存、実質的に本アプリの想定データ量では制約にならない) | サーバー側ストレージに依存し実質無制限 |
| 動作方式 | 同期API(大きなJSONの読み書き時にUIスレッドをブロックする可能性) | 非同期API(トランザクション単位でUIをブロックしない) | 非同期(ネットワーク通信を伴う) |
| オフライン動作 | 可能(常にローカルのみ) | 可能(常にローカルのみ) | 不可(ネットワーク必須。オフライン対応にはローカルキャッシュ+同期の追加実装が必要) |
| 複数デバイス同期 | 不可 | 不可 | 可能(要認証・同期基盤の実装) |
| データ消失リスク | ブラウザのキャッシュ削除・シークレットモード等で消失し得る。バックアップ手段が別途必要 | 同上(localStorageよりは永続性が高いとされるが、ブラウザ依存で消失リスクは残る) | サーバー側でバックアップ運用すれば消失リスクを大幅に低減できる |
| 機密データ(給料額等)の扱い | 端末内に平文で保存されがち。端末を他者と共有する場合はリスク | 同上 | サーバー側で暗号化・アクセス制御を実装可能だが、通信経路・認証の実装コストと責任が増える |
| 実装コスト・学習コスト | 最小(標準API、ラッパー不要) | 中(生APIはコールバック主体で扱いにくいため、Dexie.js等のラッパー導入を推奨) | 大(サーバー構築・API設計・認証・ホスティング・運用まで必要) |
| スキーマ変更の容易性 | 直列化前のJSON構造を変えるだけなので容易だが、後方互換のためのマイグレーションコードは自前で書く必要がある | バージョニング機構(`onupgradeneeded`)が標準で用意されている | マイグレーションツール(例: Prisma Migrate)が充実しており、大規模な変更にも耐える |
| クエリ・集計能力(前月比較・予算対比向け) | 不可(全件ロードしてJS側でフィルタするしかない) | インデックスによる範囲検索が可能(`yearMonth`での絞り込み等) | SQL/集計クエリが可能で、履歴データが増えても高速 |
| 初期リリースまでの速度 | 最速 | 速い(ラッパー導入前提でも大きな追加コストなし) | 遅い(サーバー・認証・ホスティングの準備が必要) |

### 4.2 第一候補: IndexedDB(ローカル完結)

**選定理由**:
1. 本アプリのデータモデルは`Category`・`Salary`・`AllocationResult`・`CategoryAllocation`・`AppSettings`という **複数の関連エンティティ** で構成される(セクション2)。IndexedDBはオブジェクトストアとインデックスによってこの構造を自然に表現でき、`yearMonth`によるインデックス検索は任意機能(月次履歴保存・前月比較・予算対比)にそのまま活用できる。
2. localStorageは実装が最も簡単だが、複数エンティティをJSON Blobとして一括直列化する運用は、データ量が増える(履行履歴が積み重なる)ほど「全件読み込み→JS側でフィルタ→全件書き込み」のコストが上がり、将来の任意機能実装で技術的負債になりやすい。
3. バックエンドDBは複数デバイス同期・データ消失リスク低減の観点で優れるが、①ネットワーク必須でオフライン完結という本アプリの前提(A2)に反する、②給料額という機微な個人情報を扱うため認証・暗号化・運用の責任が大きく増す、③サーバー費用・運用コストが発生する、という理由から本フェーズの第一候補としては見送る。
4. IndexedDBの弱点(生APIの扱いにくさ)は、Dexie.js等の軽量ラッパー導入で実装コストを大きく下げられるため、採用の障害にはならない。

**採用時の実装方針の要点**:
- オブジェクトストア: `categories`(keyPath: `id`)、`salaries`(keyPath: `id`, index: `yearMonth`)、`allocationResults`(keyPath: `id`, index: `salaryInputId`)、`categoryAllocations`(keyPath: `id`, index: `allocationResultId`)、`appSettings`(keyPath: `id`)。
- ラッパーとしてDexie.jsの利用を推奨(スキーマ定義・バージョニング・Promiseベースの操作が簡潔になる)。

### 4.3 代替候補

| 代替候補 | 採用を検討すべき状況 |
|---|---|
| ローカルストレージ(localStorage) | プロトタイプ/MVPを最短で動かしたい場合や、実装リソースが極めて小規模な場合の暫定実装。データモデルをシンプルな単一JSON構造(例: `{ categories: [...], history: [...] }`)に単純化した上で採用し、後日IndexedDBへ移行することを前提とする |
| バックエンドDB(PostgreSQL / Firebase・Supabase等) | 「複数デバイスで同じ配分ルールを使いたい」「家族で共有したい」「他端末紛失時にもデータを復旧したい」という要求が確定した場合。実装時はローカル(IndexedDB)をオフラインキャッシュとして残し、バックエンドと同期する構成(ローカルファースト+同期)を推奨する。認証(メール/OAuth等)・給料額のようなセンシティブデータの暗号化(転送時TLS必須、保存時も暗号化を検討)・利用規約/プライバシーポリシー整備が追加スコープとして発生する |

### 4.4 プラットフォーム変更時の対応表(補足)

前提条件A1の通りプラットフォームが未確定であるため、Web以外を選択した場合の技術的対応関係も明示する。

| 本書での位置づけ | Web/PWA | React Native | Flutter | Electron/Tauri(デスクトップ) |
|---|---|---|---|---|
| ローカルストレージ相当 | localStorage | AsyncStorage | shared_preferences | ファイルシステム上のJSON、または localStorage(Electron/webview系) |
| IndexedDB相当(第一候補) | IndexedDB(Dexie.js推奨) | WatermelonDB / Realm / expo-sqlite | sqflite / Isar | SQLite(better-sqlite3等)、またはElectron側でIndexedDB |
| バックエンドDB相当 | REST/GraphQL API + PostgreSQL、Firebase/Supabase | 同左 | 同左 | 同左 |

いずれのプラットフォームでも、セクション2のデータモデル(エンティティ・属性・制約)自体は変更不要で、永続化層の実装だけを差し替える設計としている。
