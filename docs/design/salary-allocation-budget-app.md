# 給料自動%配分 家計簿アプリ 設計書（設計フェーズ成果物）

| 項目 | 内容 |
| --- | --- |
| ドキュメント種別 | 要件定義 + データモデル + 画面遷移 + 技術スタック選定 |
| 対象フェーズ | 設計フェーズ（実装は次フェーズ「コア振り分けロジック実装」で着手） |
| 版 | 1.0（Draft） |
| 通貨 | JPY 固定（v1）。多通貨は非スコープ |

## 前提条件（未確定事項の扱い）

本設計は以下を**未確定**として扱い、いずれに転んでも設計が崩れないよう永続化層を `BudgetRepository` インターフェースで抽象化する。断定ではなく前提として明示する。

| ID | 未確定事項 | 本設計での前提（暫定） | 確定が必要なタイミング |
| --- | --- | --- | --- |
| A-01 | プラットフォーム | Web（PWA / スマホブラウザ縦画面ファースト）を**第一前提**。React Native / Flutter へ移植可能なようにドメイン層を UI 非依存の純粋関数で構成する | 実装フェーズ開始前 |
| A-02 | データ永続化方式 | 端末ローカル完結（IndexedDB）を**第一前提**。localStorage / SQLite / バックエンド DB へ差し替え可能な Repository 抽象を必須とする | 実装フェーズ開始前 |
| A-03 | 複数端末同期 | v1 では**非対応**。JSON エクスポート/インポートで手動移行を代替手段とする | v2 検討時 |
| A-04 | 認証・マルチユーザー | v1 では**非対応**（単一端末・単一ユーザー）。ただしスキーマに `user_id` を予約列として持たせない代わりに、バックエンド移行時に全テーブルへ `user_id TEXT` を追加するマイグレーション方針を明記 | バックエンド採用決定時 |
| A-05 | 給料の入力粒度 | 月1回の「手取り総額」入力を基本。複数収入源の合算入力は v1 では利用者が合計して入力する | 要件レビュー時 |

### 用語定義

| 用語 | 定義 |
| --- | --- |
| 手取り（net income） | 振り分け対象となる原資。円・整数 |
| ルールセット（RuleSet） | カテゴリーと配分割合の組。既定ルールとして次回に引き継がれる |
| bp（basis point / 万分率） | 割合の内部表現単位。`10000 bp = 100.00%`、`1 bp = 0.01%` |
| 配分（Allocation） | ある手取り入力に対する振り分け結果（ヘッダ＋明細） |
| 差額（diff） | `手取り − 明細金額の合計`。0 が正常 |
| ロック行 | 自動調整の対象外にする明細。手動編集した行は暗黙ロックされる |

---

# 1. 要件定義書

## 1.1 スコープ

- **In**：手取り入力、%自動配分、%と円の同時表示、手動調整（残額自動調整／差額警告の選択）、カテゴリー CRUD、既定ルールの保持、（任意）履歴・比較・予算対比・円グラフ。
- **Out**：銀行/カード連携、レシート OCR、家族共有、税金・社会保険料の自動計算、多通貨、広告・課金。

## 1.2 必須機能（すべて優先度：必須。実装順に採番）

### FR-01 手取り給料の入力

- 入力：`net_income_yen`（整数・円）、`period_ym`（`YYYY-MM`、既定は当月）、`memo`（任意・最大 200 文字）。
- 値域：`0 ≤ net_income_yen ≤ 999,999,999`。小数入力は受け付けない（小数点キーを無効化し、貼り付け時は切り捨て＋トースト通知）。
- 全角数字・カンマ・`¥`・空白は入力時に正規化して半角整数へ変換する。
- 受入基準：`300000` を入力 → 結果画面で明細合計が正確に `300,000` 円になる（端数消失・過剰配分ゼロ）。

### FR-02 カテゴリーへの % 自動振り分け

- 既定ルールセット（`is_default = true`）の `AllocationRuleItem` を用い、`calculated_amount_yen` を算出する。
- 端数処理は**最大剰余法（largest remainder）**で決定的に行い、合計が手取りと必ず一致することを保証する（詳細は §1.5 EC-03、アルゴリズムは §1.7）。
- 受入基準：`net = 100,000` / 3 カテゴリー `3334bp, 3333bp, 3333bp` → `33,340 / 33,330 / 33,330` で合計 `100,000`。

### FR-03 割合（%）と金額（円）の同時表示

- すべての明細行で `33.33%` と `¥33,330` を常時併記する。`ratio_bp` は表示時に `ratio_bp / 100` を小数第2位（末尾 0 は省略）で描画。
- 手動調整後は「設定割合」と「実効割合（`adjusted_amount_yen / net_income_yen`）」の両方を表示し、差異がある行にはバッジを出す。
- 受入基準：割合欄を編集すると金額欄が即時追従し、金額欄を編集すると実効割合欄が即時追従する（双方向・遅延 100ms 以内）。

### FR-04 手動調整と「残額自動調整」／「差額警告表示」の選択

- `adjustment_mode ∈ {AUTO_BALANCE, WARN_DIFF}` を設定画面と調整画面の両方から切替可能。**既定値は `AUTO_BALANCE`**。
- `AUTO_BALANCE`：編集行以外の未ロック行へ差分を現在金額比で再配分（最大剰余法、下限 0 円、`min/max_amount_yen` を尊重）。吸収しきれない残余は `diff_yen` に残し警告する。
- `WARN_DIFF`：他行を一切変更せず、`diff_yen`（過不足）をヘッダに常時表示。`diff_yen ≠ 0` のまま確定しようとした場合は確認ダイアログを出す（確定自体は許可し、`status = CONFIRMED` かつ `diff_yen` を保存）。
- 受入基準：`AUTO_BALANCE` で 1 行を +5,000 円 → 他の未ロック行の合計がちょうど −5,000 円変動し、`diff_yen = 0`。

### FR-05 カテゴリーと割合の自由な編集・追加・削除

- カテゴリーの追加／リネーム／色変更／並び替え／削除（＝アーカイブ）と、ルール行の `ratio_bp` 編集をサポート。
- 割合入力は**スライダー（1% 刻み）**と**数値入力（0.01% 刻み）**の二系統。合計は常時ヘッダに表示。
- 履歴から参照されているカテゴリーは物理削除せず `is_archived = true`（§1.5 EC-13）。
- 受入基準：カテゴリー削除後も過去の配分明細は削除前の名称・割合を保持して表示できる。

### FR-06 振り分けルールのデフォルト保持

- `AppSettings.default_rule_set_id` が指す `AllocationRuleSet` を次回の給料入力時に自動適用する。
- 設定画面での変更は既定ルールセットを直接更新し、`version` をインクリメントする。
- 確定済み配分は `RuleSetSnapshot` を保持するため、後からルールを変えても過去の結果は不変（イミュータブル）。
- 受入基準：ルール変更 → アプリ再起動 → 給料入力 → 変更後の割合が初期適用される。

## 1.3 任意機能（優先順位付き）

| ID | 機能 | 優先度 | 内容 | 依存 |
| --- | --- | --- | --- | --- |
| OP-01 | 円グラフ視覚化 | **高** | 結果画面に配分の円グラフ（ドーナツ）を表示。中央に手取り総額、凡例に %/円。カテゴリー色は `Category.color_hex` を使用 | FR-02 |
| OP-02 | 月次履歴保存 | **高** | `status = CONFIRMED` の Allocation を `period_ym` 単位で一覧・再閲覧。同月重複は §1.5 EC-15 の方針に従う | FR-06、永続化層 |
| OP-03 | 前月比較 | 中 | 直近月と前月のカテゴリー別金額・割合の差分（増減額／増減率）を表示 | OP-02 |
| OP-04 | 予算対比 | 中 | `BudgetPlan` に対する実支出入力を受け、配分額 vs 実績の消化率を表示。v1 では実支出は手入力 | OP-02 + 新エンティティ |
| OP-05 | JSON エクスポート／インポート | 中 | 全データを 1 ファイルにバックアップ・復元。端末移行と永続化方式変更の保険（A-02/A-03 のリスクヘッジ） | 永続化層 |
| OP-06 | ルールセットのプリセット複数保持 | 低 | 「通常月」「ボーナス月」など複数ルールセットを切替 | FR-06 |
| OP-07 | 通知（給料日リマインド） | 低 | ローカル通知。Web ではブラウザ制約により対応可否が分かれるため最後 | プラットフォーム確定後 |

## 1.4 非機能要件

| ID | 要件 | 基準値 |
| --- | --- | --- |
| NFR-01 | 応答性 | 手取り入力〜結果描画 200ms 以内（カテゴリー 50 件時） |
| NFR-02 | オフライン動作 | ネットワーク不要で全必須機能が動作すること |
| NFR-03 | 金額精度 | 円の丸め誤差ゼロ。全金額は整数、割合は bp 整数で保持し浮動小数を永続化しない |
| NFR-04 | データ耐久性 | 保存失敗時は UI にエラーを出し、直前の入力を失わない（フォーム状態をメモリ保持） |
| NFR-05 | 移植性 | ドメイン層（配分計算・検証）は UI/永続化に非依存な純粋関数。単体テストのみで検証可能 |
| NFR-06 | アクセシビリティ | スライダーは数値入力で代替可能。コントラスト比 4.5:1 以上。色のみに依存しない差額表示（アイコン＋テキスト併記） |
| NFR-07 | スキーマ進化 | `AppSettings.schema_version` によるマイグレーション。破壊的変更時は自動バックアップを作成 |

## 1.5 エッジケースと対処方針（既定挙動を明記）

「自動調整」＝アプリが値を書き換える／「警告表示」＝値は変えずユーザーに提示、を既定として区別する。

| ID | ケース | 既定の対処 | 詳細方針 |
| --- | --- | --- | --- |
| EC-01 | 割合合計 < 100%（例 90%） | **警告表示** | 設定画面ヘッダに `残り 10.00%（¥30,000 未配分）` を表示。保存はブロックしない（下書きとして許可）。ただし**結果画面への遷移はブロック**し、「不足分を『予備費』へ充当」「按分して 100% へ正規化」の 2 つのワンタップ修正を提示。自動での勝手な補完は行わない |
| EC-02 | 割合合計 > 100%（例 110%） | **警告表示（遷移ブロック）** | `超過 10.00%` を赤表示。ワンタップ修正「全カテゴリーを按分正規化（`ratio_bp × 10000 / total`、最大剰余法で合計 10000bp に丸め）」を提示。ユーザー承認なしに正規化しない |
| EC-03 | 端数（割り切れない配分） | **自動調整（既定・無音）** | 最大剰余法。`floor(net × ratio_bp / 10000)` を基本額とし、余り `net − Σbase` 円を、剰余降順 →`ratio_bp` 降順 →`sort_order` 昇順 →`category_id` 昇順のタイブレークで 1 円ずつ配る。決定的で再計算しても同結果。警告は出さない（ツールチップに「端数は最大剰余法で自動配分」と表記） |
| EC-04 | カテゴリー 0 件 | **警告表示＋導線** | 結果画面は表示せず、空状態画面で「おすすめ 5 カテゴリー（生活費 50%／貯金 20%／投資 15%／娯楽費 10%／予備費 5%）を作成」ボタンと「自分で作る」を提示。給料入力自体は保存可能（`status = DRAFT`） |
| EC-05 | カテゴリー 1 件のみ | **自動調整** | 唯一の行に `ratio_bp = 10000` を強制し、割合編集 UI を読み取り専用にする（変更しても 100% 以外になり得ないため） |
| EC-06 | 手取り 0 円 | **警告表示（情報レベル）** | 全明細 0 円で計算は成立させる。`0 円では配分は行われません` を情報バナー表示。確定は許可 |
| EC-07 | 手取りが負数／非数値／全角 | **自動調整（入力正規化）** | 全角→半角、カンマ・`¥`除去は無音で自動。負数と非数値は**入力段階で拒否**（保存させない）し、フィールド直下にエラー文言。負数は 0 に丸めない（誤入力の握り潰しを避ける） |
| EC-08 | 手取りが上限超過（> 999,999,999） | **警告表示** | 入力を上限でクランプせず拒否。`入力できる上限は 999,999,999 円です` |
| EC-09 | 手動調整で合計が手取りとズレる | **モード依存（既定 AUTO_BALANCE）** | `AUTO_BALANCE`：未ロック行へ現在金額比で自動再配分。`WARN_DIFF`：`不足 ¥3,000` / `超過 ¥3,000` をヘッダに常時表示し値は変えない |
| EC-10 | 自動調整したいが未ロック行が 0 件 | **警告表示（フォールバック）** | 自動調整不能。`調整できる行がありません。ロックを解除するか、差額警告モードに切り替えてください` を表示し、`diff_yen` を残す。勝手にロックを解除しない |
| EC-11 | 自動調整の結果、行が負数になる | **自動調整（クランプ）＋残余警告** | 各行を `[min_amount_yen ?? 0, max_amount_yen ?? ∞]` にクランプ。クランプで溢れた分は残りの未クランプ行へ再帰的に再配分（最大 N 回＝行数）。それでも吸収不能なら `diff_yen` に残し警告 |
| EC-12 | `min_amount_yen > max_amount_yen` 等の制約矛盾 | **警告表示（保存ブロック）** | 設定画面で保存不可。`下限は上限以下にしてください` |
| EC-13 | 履歴から参照されるカテゴリーの削除 | **自動調整（論理削除）** | `is_archived = true` に変更し、既定ルールセットからは行を除去。除去した `ratio_bp` は再配分せず EC-01 の未配分警告に委ねる。過去の明細は `category_name_snapshot` / `category_color_snapshot` で表示継続 |
| EC-14 | カテゴリー名の重複 | **警告表示（保存ブロック）** | 未アーカイブ内で `name` はユニーク（前後空白トリム後・大文字小文字/全半角を正規化して比較）。`同じ名前のカテゴリーが既にあります` |
| EC-15 | 同一月に 2 回目の給料入力 | **警告表示（選択式）** | 既存の確定済み配分を検出し、「上書きする（旧レコードは履歴に残す）」「別レコードとして追加（合算ではなく併記）」「既存を開く」の 3 択ダイアログ。自動上書きは行わない |
| EC-16 | 割合の小数桁超過（例 33.333%） | **自動調整（丸め）＋通知** | 小数第 3 位以下を四捨五入して bp に丸め（`33.333% → 3333bp`）、`0.01% 単位に丸めました` をトースト表示 |
| EC-17 | 初回起動（ルール未設定） | **自動調整（既定シード）** | 既定ルールセット「標準」を EC-04 のおすすめ配分でシードし、オンボーディングで編集を促す。合計は必ず 10000bp でシードする |
| EC-18 | ストレージ書き込み失敗・容量超過 | **警告表示** | `保存できませんでした。空き容量を確認してください` を表示し、入力値はメモリ保持して再試行ボタンを出す。楽観的 UI 更新はロールバックする |
| EC-19 | アーカイブ済みカテゴリーがルールに残存 | **自動調整** | ルール読込時にアーカイブ行を自動除外し、EC-01 の警告経路に合流させる |
| EC-20 | `diff_yen ≠ 0` のまま確定 | **警告表示（確定は許可）** | 確認ダイアログで `¥3,000 の差額が残っています` を提示。続行時は `diff_yen` を保存し、履歴一覧にも差額バッジを表示 |
| EC-21 | ロック行の合計が手取りを超過 | **警告表示** | `ロック済みの合計が手取りを超えています` を表示し、未ロック行はすべて 0 円にクランプ。`diff_yen` は負値で残す |

## 1.6 状態遷移（Allocation）

```
DRAFT ──confirm()──> CONFIRMED ──reopen()──> DRAFT
  │                      │
  └──discard()──> (削除)  └──(period_ym 単位で履歴一覧に掲載)
```

- `DRAFT`：手取りを入力した時点で自動生成。カテゴリー 0 件（EC-04）でも作成される。
- `CONFIRMED`：`confirmed_at` と `RuleSetSnapshot` を確定。以後、明細の `ratio_bp_snapshot` は不変。
- 同一 `(period_ym)` に `CONFIRMED` が複数存在し得る（EC-15 の「別レコードとして追加」）。一覧では作成日時降順に並べる。

## 1.7 コアロジック仕様（次フェーズ実装者向け）

```ts
// すべて純粋関数・副作用なし・整数演算のみ（NFR-03 / NFR-05）
type Bp = number;              // 0..10000
type Yen = number;             // 整数
type AdjustmentMode = 'AUTO_BALANCE' | 'WARN_DIFF';

interface RuleItemInput {
  categoryId: string;
  ratioBp: Bp;
  sortOrder: number;
  minAmountYen?: Yen | null;
  maxAmountYen?: Yen | null;
}

interface AllocationLineDraft {
  categoryId: string;
  ratioBp: Bp;
  calculatedAmountYen: Yen;   // ルール適用直後の値（不変）
  adjustedAmountYen: Yen;     // 手動調整後の値（初期値 = calculated）
  isLocked: boolean;
}

interface AllocationResult {
  lines: AllocationLineDraft[];
  diffYen: Yen;                            // netIncome - Σ adjustedAmountYen
  warnings: Array<{ code: string; message: string; categoryId?: string }>;
}

// FR-02：最大剰余法。事前条件 Σ ratioBp === 10000（違反時は validateRuleSet で弾く）
declare function computeAllocation(netIncomeYen: Yen, items: RuleItemInput[]): AllocationResult;

// FR-04：1 行の金額編集を反映し、モードに応じて再配分または差額算出
declare function rebalance(
  lines: AllocationLineDraft[],
  editedCategoryId: string,
  nextAmountYen: Yen,
  netIncomeYen: Yen,
  mode: AdjustmentMode,
): AllocationResult;

// EC-01/EC-02：合計 10000bp への按分正規化（ユーザー承認後にのみ呼ぶ）
declare function normalizeRatios(items: RuleItemInput[]): RuleItemInput[];

// 保存前バリデーション（EC-01/02/12/14）
declare function validateRuleSet(items: RuleItemInput[]): { ok: boolean; errors: string[] };
```

**`computeAllocation` の擬似コード（最大剰余法）**

```
base[i]  = floor(net * ratioBp[i] / 10000)
rem[i]   = net * ratioBp[i] - base[i] * 10000        // 0..9999
short    = net - Σ base                              // 0 <= short < 行数
order    = sortBy(rem desc, ratioBp desc, sortOrder asc, categoryId asc)
for k in 0..short-1: base[order[k]] += 1
```

**`rebalance`（AUTO_BALANCE）の擬似コード**

```
delta   = nextAmount - lines[edited].adjustedAmount
lines[edited].adjustedAmount = nextAmount
lines[edited].isLocked = true                        // 編集行は暗黙ロック
pool    = lines where !isLocked && id != edited
if pool is empty: return diff = net - Σ amounts, warning EC-10
weights = pool の adjustedAmount（全て 0 なら ratioBp を重みに使う）
need    = -delta
pool へ need を weights 比で最大剰余法配分 → 各行を [min ?? 0, max ?? ∞] にクランプ
クランプ超過分は未クランプ行へ再帰再配分（最大 pool.length 回）
diff    = net - Σ 全行の adjustedAmount                // ≠ 0 なら warning EC-11/EC-21
```

---

# 2. データモデル定義

## 2.1 共通の型・表記規約

| 規約 | 内容 |
| --- | --- |
| 主キー | `TEXT`（ULID 26 文字）。オフライン生成可能・時系列ソート可能。バックエンド移行時も衝突しない |
| 金額 | `INTEGER`（円）。**小数は一切使わない**。値域 `0 ≤ x ≤ 999,999,999`（差額のみ負値可） |
| 割合 | `INTEGER`（bp / 万分率）。`10000 = 100.00%`。値域 `0 ≤ x ≤ 10000` |
| 日時 | `TEXT` ISO 8601 UTC（`2026-09-04T03:56:00.000Z`）。表示は端末ローカルタイムゾーン |
| 年月 | `TEXT` `YYYY-MM`（正規表現 `^\d{4}-(0[1-9]\|1[0-2])$`） |
| 真偽値 | `INTEGER 0/1`（SQLite 互換）／TS では `boolean` |
| 命名 | 永続化層は `snake_case`、TypeScript 層は `camelCase`（Repository で相互変換） |
| 論理削除 | `is_archived` を使用。物理削除は履歴参照がない場合のみ許可 |

## 2.2 エンティティ関連図

```mermaid
erDiagram
  AppSettings        ||--o| AllocationRuleSet : "default_rule_set_id"
  AllocationRuleSet  ||--|{ AllocationRuleItem : "1..N"
  Category           ||--o{ AllocationRuleItem : "参照"
  Category           ||--o{ AllocationLine     : "参照(スナップショット併用)"
  SalaryEntry        ||--|| Allocation         : "1:1"
  AllocationRuleSet  ||--o{ RuleSetSnapshot    : "確定時に複製"
  RuleSetSnapshot    ||--o| Allocation         : "適用ルール"
  Allocation         ||--|{ AllocationLine     : "1..N"
  Allocation         ||--o{ AdjustmentLog      : "0..N"
  AllocationLine     ||--o{ AdjustmentLog      : "0..N"
  Category           ||--o{ BudgetLine          : "任意機能 OP-04"
  BudgetPlan         ||--|{ BudgetLine          : "任意機能 OP-04"
```

## 2.3 `AppSettings`（アプリ設定・シングルトン）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | `'singleton'` | 固定値 1 行のみ | シングルトン主キー |
| `schema_version` | INTEGER | 不可 | `1` | `≥ 1` | マイグレーション用（NFR-07） |
| `default_rule_set_id` | TEXT | **可** | NULL | FK → `AllocationRuleSet.id` | 既定ルール（FR-06）。初回起動時のみ NULL |
| `default_adjustment_mode` | TEXT | 不可 | `'AUTO_BALANCE'` | `AUTO_BALANCE` \| `WARN_DIFF` | FR-04 の既定モード |
| `rounding_policy` | TEXT | 不可 | `'LARGEST_REMAINDER'` | `LARGEST_REMAINDER` \| `FLOOR_TO_FIRST` | v1 は前者のみ実装、後者は予約 |
| `currency_code` | TEXT | 不可 | `'JPY'` | ISO 4217、v1 は `JPY` 固定 | 表示フォーマット決定用 |
| `locale` | TEXT | 不可 | `'ja-JP'` | BCP 47 | 数値・日付フォーマット |
| `onboarding_completed` | INTEGER | 不可 | `0` | 0/1 | EC-17 の初回導線制御 |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |
| `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601、`≥ created_at` | |

## 2.4 `Category`（カテゴリー）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `name` | TEXT | 不可 | — | 1〜20 文字、トリム後の正規化名で未アーカイブ内ユニーク（EC-14） | 「生活費」「貯金」など |
| `kind` | TEXT | 不可 | `'CUSTOM'` | `LIVING` \| `SAVING` \| `INVESTMENT` \| `LEISURE` \| `RESERVE` \| `CUSTOM` | 集計・既定色の決定に使用 |
| `color_hex` | TEXT | 不可 | kind 別既定 | `^#[0-9A-Fa-f]{6}$` | 円グラフ（OP-01）と一覧の色 |
| `icon_key` | TEXT | **可** | NULL | 1〜32 文字の識別子 | アイコン名。未設定時は kind 既定 |
| `sort_order` | INTEGER | 不可 | 末尾+1 | `≥ 0`、未アーカイブ内でユニーク | 表示順・端数配分のタイブレーク |
| `is_archived` | INTEGER | 不可 | `0` | 0/1 | 論理削除（EC-13） |
| `archived_at` | TEXT | **可** | NULL | `is_archived = 1` のとき非 NULL | |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |
| `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

- インデックス：`idx_category_active (is_archived, sort_order)`

## 2.5 `AllocationRuleSet`（振り分けルールセット）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `name` | TEXT | 不可 | `'標準'` | 1〜30 文字、ユニーク | OP-06 で複数保持 |
| `is_default` | INTEGER | 不可 | `0` | 0/1、`is_default = 1` は全体で 1 行のみ | FR-06 |
| `version` | INTEGER | 不可 | `1` | `≥ 1`、更新のたびに +1 | 変更検知・スナップショット比較 |
| `total_ratio_bp` | INTEGER | 不可 | `10000` | `0 ≤ x ≤ 20000`（導出値＝子行の合計） | 非正規化キャッシュ。`≠ 10000` なら未確定状態（EC-01/02） |
| `is_valid` | INTEGER | 不可 | `0` | 0/1（`total_ratio_bp = 10000` かつ子行 ≥ 1 のとき 1） | 結果画面遷移の可否判定 |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |
| `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

## 2.6 `AllocationRuleItem`（ルール明細＝カテゴリー別割合）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `rule_set_id` | TEXT | 不可 | — | FK → `AllocationRuleSet.id`、ON DELETE CASCADE | |
| `category_id` | TEXT | 不可 | — | FK → `Category.id`、`(rule_set_id, category_id)` ユニーク | |
| `ratio_bp` | INTEGER | 不可 | `0` | `0 ≤ x ≤ 10000`。同一 `rule_set_id` 内の合計 = `10000`（保存は許可・遷移はブロック：EC-01/02） | 割合（万分率） |
| `min_amount_yen` | INTEGER | **可** | NULL | `0 ≤ x ≤ 999,999,999`、`≤ max_amount_yen` | 自動調整時の下限（EC-11/12） |
| `max_amount_yen` | INTEGER | **可** | NULL | `0 ≤ x ≤ 999,999,999`、`≥ min_amount_yen` | 自動調整時の上限 |
| `is_locked_by_default` | INTEGER | 不可 | `0` | 0/1 | 生成される明細を初期ロック状態にする |
| `sort_order` | INTEGER | 不可 | 末尾+1 | `≥ 0`、`rule_set_id` 内ユニーク | 端数配分のタイブレーク |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |
| `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

- **合計制約**：`SELECT SUM(ratio_bp) FROM AllocationRuleItem WHERE rule_set_id = ?` は保存時に `10000` を推奨値として検証。DB レベルの CHECK では表現しきれないため、アプリ層 `validateRuleSet()` を単一の検証点とする。

## 2.7 `SalaryEntry`（手取り給料入力）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `period_ym` | TEXT | 不可 | 当月 | `^\d{4}-(0[1-9]\|1[0-2])$` | 対象年月。同月複数可（EC-15） |
| `net_income_yen` | INTEGER | 不可 | — | `0 ≤ x ≤ 999,999,999`、**整数のみ** | 手取り総額（FR-01） |
| `income_source` | TEXT | **可** | NULL | 0〜30 文字 | 「給与」「賞与」など。v1 は自由入力 |
| `memo` | TEXT | **可** | NULL | 0〜200 文字 | |
| `received_on` | TEXT | **可** | NULL | `YYYY-MM-DD` | 給料日。履歴の並び替えに使用 |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |
| `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

- インデックス：`idx_salary_period (period_ym, created_at DESC)`

## 2.8 `RuleSetSnapshot`（確定時のルール凍結）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `source_rule_set_id` | TEXT | **可** | — | FK → `AllocationRuleSet.id`（元が削除されたら NULL） | 由来 |
| `source_version` | INTEGER | 不可 | — | `≥ 1` | 取得時点の `version` |
| `name` | TEXT | 不可 | — | 1〜30 文字 | 取得時点の名称 |
| `items_json` | TEXT | 不可 | — | JSON 配列。要素 = `{categoryId, categoryName, colorHex, ratioBp, sortOrder, minAmountYen, maxAmountYen}` | ルールの完全凍結（FR-06 の不変性担保） |
| `total_ratio_bp` | INTEGER | 不可 | — | `0 ≤ x ≤ 20000` | 取得時点の合計 |
| `taken_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

## 2.9 `Allocation`（振り分け結果ヘッダ）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `salary_entry_id` | TEXT | 不可 | — | FK → `SalaryEntry.id`、ユニーク（1:1） | |
| `rule_set_snapshot_id` | TEXT | **可** | NULL | FK → `RuleSetSnapshot.id`。`status = CONFIRMED` のとき非 NULL | DRAFT 中は未取得 |
| `period_ym` | TEXT | 不可 | SalaryEntry より複製 | `YYYY-MM` | 履歴集計用の非正規化 |
| `net_income_yen` | INTEGER | 不可 | SalaryEntry より複製 | `0 ≤ x ≤ 999,999,999` | 計算基準額の凍結 |
| `adjustment_mode` | TEXT | 不可 | 設定値 | `AUTO_BALANCE` \| `WARN_DIFF` | FR-04 |
| `status` | TEXT | 不可 | `'DRAFT'` | `DRAFT` \| `CONFIRMED` | §1.6 |
| `allocated_total_yen` | INTEGER | 不可 | `0` | `0 ≤ x`（導出値＝明細 `adjusted_amount_yen` の合計） | |
| `diff_yen` | INTEGER | 不可 | `0` | **負値可**（`net_income_yen − allocated_total_yen`）。`0` が正常 | 差額（EC-09/20） |
| `has_manual_adjustment` | INTEGER | 不可 | `0` | 0/1 | 手動調整の有無バッジ |
| `confirmed_at` | TEXT | **可** | NULL | `status = CONFIRMED` のとき非 NULL | |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |
| `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

## 2.10 `AllocationLine`（振り分け結果明細）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `allocation_id` | TEXT | 不可 | — | FK → `Allocation.id`、ON DELETE CASCADE | |
| `category_id` | TEXT | 不可 | — | FK → `Category.id`、`(allocation_id, category_id)` ユニーク | 参照のみ（削除されても解決不能にしない） |
| `category_name_snapshot` | TEXT | 不可 | — | 1〜20 文字 | EC-13 対策 |
| `category_color_snapshot` | TEXT | 不可 | — | `^#[0-9A-Fa-f]{6}$` | グラフ色の固定 |
| `ratio_bp_snapshot` | INTEGER | 不可 | — | `0 ≤ x ≤ 10000` | 適用時の設定割合（FR-03 の「設定%」） |
| `calculated_amount_yen` | INTEGER | 不可 | — | `0 ≤ x ≤ 999,999,999` | ルール適用直後の金額（不変） |
| `adjusted_amount_yen` | INTEGER | 不可 | `calculated_amount_yen` と同値 | `0 ≤ x ≤ 999,999,999` | 手動調整後の金額（FR-04） |
| `effective_ratio_bp` | INTEGER | 不可 | `ratio_bp_snapshot` | `0 ≤ x ≤ 10000`（導出値：`round(adjusted × 10000 / net)`、`net = 0` のとき 0） | 実効割合（FR-03） |
| `is_locked` | INTEGER | 不可 | `is_locked_by_default` | 0/1 | 自動調整の対象外（手動編集で自動的に 1） |
| `is_manually_adjusted` | INTEGER | 不可 | `0` | 0/1 | `adjusted ≠ calculated` かつユーザー操作起因 |
| `min_amount_yen` | INTEGER | **可** | ルールより複製 | `0 ≤ x`、`≤ max_amount_yen` | 自動調整の下限 |
| `max_amount_yen` | INTEGER | **可** | ルールより複製 | `0 ≤ x`、`≥ min_amount_yen` | 自動調整の上限 |
| `sort_order` | INTEGER | 不可 | ルールより複製 | `≥ 0`、`allocation_id` 内ユニーク | 表示順・タイブレーク |

- **合計制約**：`Σ adjusted_amount_yen + Allocation.diff_yen = Allocation.net_income_yen` を常に満たす（不変条件。書き込みトランザクションの最後にアサート）。

## 2.11 `AdjustmentLog`（調整履歴）

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `allocation_id` | TEXT | 不可 | — | FK → `Allocation.id`、ON DELETE CASCADE | |
| `allocation_line_id` | TEXT | **可** | NULL | FK → `AllocationLine.id`。モード変更など行に紐づかない操作は NULL | |
| `seq` | INTEGER | 不可 | 連番 | `≥ 1`、`allocation_id` 内ユニーク | Undo/Redo の順序 |
| `operation` | TEXT | 不可 | — | `EDIT_AMOUNT` \| `EDIT_RATIO` \| `TOGGLE_LOCK` \| `AUTO_REBALANCE` \| `CHANGE_MODE` \| `RESET` | 操作種別 |
| `trigger` | TEXT | 不可 | `'USER'` | `USER` \| `SYSTEM` | 自動調整による波及は `SYSTEM` |
| `before_amount_yen` | INTEGER | **可** | NULL | `0 ≤ x` | 金額変更時のみ |
| `after_amount_yen` | INTEGER | **可** | NULL | `0 ≤ x` | 金額変更時のみ |
| `delta_yen` | INTEGER | **可** | NULL | **負値可**（`after − before`） | |
| `before_ratio_bp` | INTEGER | **可** | NULL | `0 ≤ x ≤ 10000` | 割合変更時のみ |
| `after_ratio_bp` | INTEGER | **可** | NULL | `0 ≤ x ≤ 10000` | 割合変更時のみ |
| `resolution` | TEXT | 不可 | — | `AUTO_BALANCED` \| `WARNED` \| `PARTIAL` \| `NONE` | 差額の処理結果（EC-09/10/11） |
| `residual_diff_yen` | INTEGER | 不可 | `0` | 負値可 | 操作後に残った差額 |
| `affected_line_ids_json` | TEXT | **可** | NULL | JSON 文字列配列 | 自動調整で波及した行 |
| `created_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

- 保持ポリシー：1 `Allocation` あたり最新 200 件を保持し、超過分は古い順に削除（ローカルストレージ容量対策 EC-18）。

## 2.12 任意機能用エンティティ（OP-04 予算対比）

### `BudgetPlan`

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `period_ym` | TEXT | 不可 | — | `YYYY-MM`、ユニーク | 対象月 |
| `source_allocation_id` | TEXT | **可** | NULL | FK → `Allocation.id` | 配分結果から自動生成した場合の由来 |
| `created_at` / `updated_at` | TEXT | 不可 | 現在時刻 | ISO 8601 | |

### `BudgetLine`

| 属性名 | 型 | NULL | 既定値 | 制約・値域 | 説明 |
| --- | --- | --- | --- | --- | --- |
| `id` | TEXT | 不可 | ULID | PK | |
| `budget_plan_id` | TEXT | 不可 | — | FK → `BudgetPlan.id`、ON DELETE CASCADE | |
| `category_id` | TEXT | 不可 | — | FK → `Category.id`、`(budget_plan_id, category_id)` ユニーク | |
| `planned_amount_yen` | INTEGER | 不可 | 配分額 | `0 ≤ x ≤ 999,999,999` | 予算 |
| `actual_amount_yen` | INTEGER | 不可 | `0` | `0 ≤ x ≤ 999,999,999` | 実績（v1 は手入力） |
| `variance_yen` | INTEGER | 不可 | `0` | 負値可（`planned − actual`） | 導出値 |

---

# 3. 画面遷移図

## 3.1 画面一覧

| ID | 画面 | 主な責務 | 主要な保持状態 |
| --- | --- | --- | --- |
| S1 | 給料入力画面 | 手取り・対象月の入力（FR-01） | `netIncomeYen`, `periodYm`, `memo` |
| S2 | 振り分け設定画面 | カテゴリー CRUD・割合編集・既定保存（FR-05/FR-06） | `RuleItemInput[]`, `totalBp`, `adjustmentMode` |
| S3 | 結果画面 | 円グラフ＋リスト表示（FR-02/FR-03、OP-01） | `AllocationLine[]`, `diffYen` |
| S4 | 金額調整画面 | 金額の手動調整・自動調整/警告の切替（FR-04） | `AllocationLine[]`, `diffYen`, `AdjustmentLog[]` |

補助画面：S0 起動/オンボーディング、S5 履歴一覧（OP-02）、S6 前月比較（OP-03）。

## 3.2 画面遷移＋データフロー（Mermaid）

```mermaid
flowchart TD
  S0["S0 起動 / オンボーディング"]
  S1["S1 給料入力画面"]
  S2["S2 振り分け設定画面<br/>(スライダー / 数値入力)"]
  S3["S3 結果画面<br/>(円グラフ + リスト)"]
  S4["S4 金額調整画面"]
  S5["S5 履歴一覧 (OP-02)"]
  DB[("永続化層<br/>BudgetRepository")]

  S0 -->|"seedDefaultRuleSet(): AllocationRuleSet(標準, 10000bp) ※EC-17"| S1
  DB -->|"AppSettings{defaultRuleSetId, defaultAdjustmentMode}<br/>+ 前回 periodYm"| S1

  S1 -->|"確定: SalaryEntry{periodYm, netIncomeYen, memo}<br/>→ Allocation{status:DRAFT} 生成"| S3
  S1 -->|"『配分ルールを編集』: {netIncomeYen(プレビュー用), defaultRuleSetId}"| S2
  S1 -.->|"netIncomeYen < 0 / 非数値 → 遷移せずエラー表示 (EC-07)"| S1

  S2 -->|"保存: RuleItemInput[]{categoryId, ratioBp, sortOrder, min/maxAmountYen}<br/>+ isDefault=true, version+1"| DB
  S2 -->|"totalBp == 10000 のとき遷移可:<br/>{ruleSetId, items[], netIncomeYen}"| S3
  S2 -.->|"totalBp != 10000 → 遷移ブロック + 差分 %/円を警告 (EC-01/EC-02)"| S2
  S2 -->|"戻る: {ruleSetId}"| S1

  S3 -->|"computeAllocation(netIncomeYen, items)<br/>→ AllocationLine[]{ratioBpSnapshot, calculatedAmountYen}"| S3
  S3 -->|"『金額を調整』: {allocationId, lines[], netIncomeYen, adjustmentMode}"| S4
  S3 -->|"『割合を編集』: {ruleSetId}"| S2
  S3 -->|"確定: Allocation{status:CONFIRMED, confirmedAt}<br/>+ RuleSetSnapshot{itemsJson}"| DB
  S3 -.->|"カテゴリー 0 件 → 空状態画面 + 初期作成導線 (EC-04)"| S2

  S4 -->|"rebalance(lines, editedCategoryId, nextAmountYen, netIncomeYen, mode)<br/>→ {lines[], diffYen, warnings[]}"| S4
  S4 -->|"適用: AllocationLine{adjustedAmountYen, effectiveRatioBp, isLocked}<br/>+ AdjustmentLog{operation, beforeAmountYen, afterAmountYen, resolution}"| S3
  S4 -->|"『この配分をルールに反映』: effectiveRatioBp[] → ratioBp[]"| S2
  S4 -.->|"mode=WARN_DIFF かつ diffYen != 0 → 値は変えず差額を常時表示 (EC-09)"| S4

  DB -->|"Allocation[] + AllocationLine[] (status=CONFIRMED)"| S5
  S5 -->|"再閲覧: {allocationId}"| S3
```

## 3.3 主要フローのシーケンス（初回入力〜確定）

```mermaid
sequenceDiagram
  participant U as ユーザー
  participant S1 as S1 給料入力
  participant S3 as S3 結果
  participant S4 as S4 金額調整
  participant D as ドメイン層(純粋関数)
  participant R as BudgetRepository

  U->>S1: netIncomeYen = 300000, periodYm = "2026-09"
  S1->>R: findDefaultRuleSet()
  R-->>S1: RuleSet{items[5], totalBp=10000}
  S1->>D: computeAllocation(300000, items)
  D-->>S1: lines[5] (Σ calculatedAmountYen = 300000, diffYen = 0)
  S1->>S3: navigate({allocationId, lines, netIncomeYen})
  S3-->>U: 円グラフ + リスト（%と円を併記）
  U->>S4: 「貯金」を 60000 → 75000 に変更
  S4->>D: rebalance(lines, "cat_saving", 75000, 300000, AUTO_BALANCE)
  D-->>S4: lines'(未ロック4行から計 -15000)、diffYen = 0
  S4->>R: saveLines(lines') + appendAdjustmentLog(...)
  S4->>S3: back({lines', diffYen: 0})
  U->>S3: 確定
  S3->>R: takeSnapshot(ruleSet) + confirm(allocation)
  R-->>S3: Allocation{status: CONFIRMED, confirmedAt}
```

## 3.4 ASCII 版（Mermaid 非対応環境向け）

```
                         [起動/オンボーディング S0]
                                    |
             AppSettings{defaultRuleSetId, defaultAdjustmentMode}
                                    v
   +---------------------------- S1 給料入力 ----------------------------+
   |  入力: netIncomeYen(int), periodYm("YYYY-MM"), memo                  |
   +---------------------------------------------------------------------+
        |                                          |
        | {netIncomeYen, defaultRuleSetId}         | SalaryEntry{periodYm, netIncomeYen}
        | 「配分ルールを編集」                       | → Allocation{status:DRAFT}
        v                                          v
   +-- S2 振り分け設定 --+   items[]        +--------- S3 結果 ---------+
   | ratioBp(0..10000)  |----------------->| computeAllocation()      |
   | slider 1% / num .01%|  (totalBp==10000 | AllocationLine[]         |
   | totalBp を常時表示  |   のときのみ)     | 円グラフ + %/円 併記      |
   +--------------------+<-----------------+--------------------------+
        ^   ^  totalBp != 10000 → 遷移ブロック（EC-01/02）    |   ^
        |   |                                                 |   |
        |   | effectiveRatioBp[] を ratioBp[] へ反映            |   | {lines', diffYen}
        |   +-------------------------------------------------+   | + AdjustmentLog
        |                                                     v   |
        |                          +--------- S4 金額調整 ---------+
        |                          | rebalance(lines, editedId,    |
        |                          |   nextAmountYen, net, mode)   |
        |                          | mode: AUTO_BALANCE | WARN_DIFF|
        |                          | 出力: lines', diffYen, warnings|
        |                          +-------------------------------+
        |
   [永続化層 BudgetRepository] --CONFIRMED--> [S5 履歴一覧(OP-02)] --> S3(再閲覧)
```

## 3.5 画面間で受け渡すデータ項目（一覧）

| 遷移 | 受け渡し項目 | 型 |
| --- | --- | --- |
| S1 → S3 | `salaryEntryId`, `allocationId`, `netIncomeYen`, `periodYm` | TEXT / TEXT / INTEGER / TEXT |
| S1 → S2 | `ruleSetId`, `netIncomeYen`（プレビュー金額表示用） | TEXT / INTEGER |
| S2 → S3 | `ruleSetId`, `items[]{categoryId, ratioBp, sortOrder, minAmountYen, maxAmountYen}`, `totalBp` | TEXT / OBJECT[] / INTEGER |
| S3 → S4 | `allocationId`, `lines[]{categoryId, ratioBpSnapshot, calculatedAmountYen, adjustedAmountYen, isLocked}`, `netIncomeYen`, `adjustmentMode` | TEXT / OBJECT[] / INTEGER / TEXT |
| S4 → S3 | `lines[]{adjustedAmountYen, effectiveRatioBp, isLocked, isManuallyAdjusted}`, `diffYen`, `warnings[]` | OBJECT[] / INTEGER / OBJECT[] |
| S4 → S2 | `effectiveRatioBp[]`（ルールへ反映する提案値） | INTEGER[] |
| S3 → 永続化 | `Allocation{status, diffYen, allocatedTotalYen, confirmedAt}`, `RuleSetSnapshot{itemsJson}` | OBJECT |
| 永続化 → S5 | `Allocation[]`（`status = CONFIRMED`、`periodYm` 降順） | OBJECT[] |

---

# 4. 技術スタック選定

## 4.1 永続化方式の比較

| 観点 | localStorage | **IndexedDB** | SQLite（ネイティブ / WASM） | バックエンド DB（PostgreSQL 等） |
| --- | --- | --- | --- | --- |
| 容量目安 | 5〜10MB（オリジン単位） | 数百 MB〜（空き容量依存） | 端末ストレージ依存（実質無制限） | 実質無制限 |
| データ形式 | 文字列のみ（JSON 手動シリアライズ） | 構造化クローン（オブジェクト・数値をそのまま保存） | リレーショナル（型・CHECK 制約） | リレーショナル（完全な制約） |
| トランザクション | なし（部分書き込みで破損リスク） | あり（ストア横断のアトミック書き込み） | あり（ACID） | あり（ACID） |
| クエリ／インデックス | なし（全件読み込み＋JS フィルタ） | インデックス・範囲クエリ可（`periodYm` 検索が O(log n)） | SQL 全機能 | SQL 全機能 |
| 同期 API か | 同期（メインスレッドをブロック） | 非同期（UI をブロックしない） | 非同期ラッパー | 非同期（ネットワーク I/O） |
| オフライン動作 | ○ | ○ | ○ | ✕（キャッシュ層の自作が必要） |
| 複数端末同期 | ✕ | ✕ | ✕ | ○ |
| 実装コスト | 極小 | 小〜中（Dexie 等のラッパー前提） | 中 | 大（認証・API・インフラ・運用） |
| 履歴機能（OP-02/03）との相性 | △（件数増で全件パースが重い） | ○ | ◎ | ◎ |
| データ消失リスク | ブラウザのサイト データ削除で消失 | 同左（ただし永続化許可 `navigator.storage.persist()` で緩和可） | アプリ削除時のみ | 低（サーバ側でバックアップ） |
| プライバシー | 端末内で完結 | 端末内で完結 | 端末内で完結 | 収入情報が外部サーバに出る（要同意・要暗号化） |
| 運用コスト | 0 | 0 | 0 | 継続的に発生 |
| 主なデメリット | 型・容量・トランザクションすべて不足 | API が冗長でラッパー必須。ブラウザのストレージ退避対象 | Web では WASM + OPFS のセットアップが重い | オフライン第一の要件と相反。v1 には過剰 |

## 4.2 第一候補（推奨構成）

**Web PWA + TypeScript + IndexedDB（Dexie.js）** — 前提 A-01 / A-02 に基づく暫定第一候補。

| レイヤ | 選定 | 理由 |
| --- | --- | --- |
| プラットフォーム | Web（PWA、モバイル縦画面ファースト） | インストール不要で検証が最速。ストア審査なし。将来 React Native へドメイン層をそのまま移植可能 |
| 言語 | TypeScript 5.x（`strict: true`） | 金額/割合の単位取り違えを型で防止（`type Yen = number & {__brand:'Yen'}` のブランド型を推奨） |
| UI | React 19 + Vite | 双方向の即時反映（FR-03）を宣言的に記述しやすい。エコシステムが厚い |
| 状態管理 | Zustand（UI 状態）+ ドメイン層は純粋関数 | NFR-05 のため、配分計算をフレームワーク非依存に保つ |
| スタイル | Tailwind CSS + Radix UI（スライダー/ダイアログ） | Radix Slider がキーボード・スクリーンリーダー対応済（NFR-06） |
| 永続化 | **IndexedDB（Dexie.js）** | トランザクション・インデックス・非同期 API が揃い、履歴（OP-02/03）まで無改修で拡張できる。ローカル完結でプライバシー要件を満たす |
| グラフ | Recharts（ドーナツチャート） | OP-01 を最小コードで実装。SVG のためアクセシブルな代替テキストを付与しやすい |
| 数値処理 | 自前の整数演算のみ（外部依存なし） | 金額は円整数、割合は bp 整数。`Decimal.js` 等は不要（NFR-03） |
| テスト | Vitest（ドメイン層）+ Playwright（E2E 1 本） | 端数処理・自動調整の境界値をユニットテストで固める |
| 補助永続化 | localStorage は**UI 設定のみ**（最後に開いたタブ、テーマ） | 家計データは置かない。同期 API のブロッキングを避ける |

**選定理由の要点**

1. 必須機能はすべてオフラインで完結でき、ネットワークもアカウントも不要（NFR-02）。収入という機微情報を外部に出さない。
2. `AdjustmentLog` を含む書き込みが 1 トランザクションでアトミックに行える。localStorage では明細更新とログ追記の途中失敗でデータ不整合が起きる（EC-18）。
3. 任意機能の「高」優先度である月次履歴（OP-02）が `period_ym` インデックスでそのまま実現でき、後付け改修が要らない。
4. 運用コストゼロで v1 を出し、同期需要が確認できた時点で §4.4 の移行パスに乗れる。

## 4.3 代替候補

| 順位 | 構成 | 採用条件 | メリット | デメリット |
| --- | --- | --- | --- | --- |
| 代替 1 | **Expo（React Native）+ expo-sqlite** | プラットフォーム（A-01）が「iOS/Android ネイティブアプリ」に確定した場合 | SQL の制約・トランザクションが使え、アプリを消さない限りデータが消えない。ローカル通知（OP-07）も容易 | ストア審査とビルド環境が必要。Web 版との二重メンテ |
| 代替 2 | **Supabase（PostgreSQL + Auth）+ IndexedDB キャッシュ** | 複数端末同期（A-03）またはマルチユーザー（A-04）が必須要件に昇格した場合 | 同期・バックアップ・Row Level Security が既製で揃う | オフライン競合解決の実装が必要。運用コストとプライバシー同意が発生 |
| 代替 3 | **localStorage 単体（JSON 1 キー）** | 「履歴なし・カテゴリー 10 件以内・プロトタイプ限定」と割り切る場合のみ | 実装が最速。数時間で動く | トランザクション・インデックスがなく、OP-02 以降で全面書き換えが確定するため**本番採用は非推奨** |
| 代替 4 | Flutter + Drift（SQLite） | チームのスキルセットが Dart 中心の場合 | 単一コードベースで iOS/Android/Web、型安全な SQL | 本設計の TS 疑似コードを移植する必要あり |

## 4.4 永続化を差し替え可能にする設計上の担保（未確定 A-02 への対処）

```ts
// ドメイン層はこのインターフェースにのみ依存する（実装は IndexedDB / SQLite / HTTP で差し替え）
interface BudgetRepository {
  getSettings(): Promise<AppSettings>;
  updateSettings(patch: Partial<AppSettings>): Promise<AppSettings>;

  listCategories(opts?: { includeArchived?: boolean }): Promise<Category[]>;
  upsertCategory(input: CategoryInput): Promise<Category>;
  archiveCategory(id: string): Promise<void>;

  getDefaultRuleSet(): Promise<{ ruleSet: AllocationRuleSet; items: AllocationRuleItem[] } | null>;
  saveRuleSet(input: RuleSetInput): Promise<AllocationRuleSet>;   // version を +1

  createSalaryEntry(input: SalaryEntryInput): Promise<{ salary: SalaryEntry; allocation: Allocation }>;
  getAllocation(id: string): Promise<{ allocation: Allocation; lines: AllocationLine[] } | null>;
  saveAllocationLines(allocationId: string, lines: AllocationLine[], diffYen: number): Promise<void>; // 単一トランザクション
  appendAdjustmentLog(entry: AdjustmentLogInput): Promise<void>;
  confirmAllocation(allocationId: string): Promise<Allocation>;   // RuleSetSnapshot を同時作成

  listAllocations(query: { periodFrom?: string; periodTo?: string; limit?: number }): Promise<Allocation[]>;
  exportAll(): Promise<string>;   // OP-05
  importAll(json: string): Promise<void>;
}
```

- `saveAllocationLines` と `appendAdjustmentLog` は **1 トランザクションで実行**すること（不変条件 `Σ adjusted + diff = net` を破らないため）。localStorage 実装ではこの保証ができないため、代替 3 を選ぶ場合は「保存前に全体スナップショットを別キーへ退避 → 書き込み → 退避を破棄」の擬似トランザクションを必須とする。
- スキーマ変更は `AppSettings.schema_version` を単一の権威とし、マイグレーション関数を `migrations[from → to]` の配列で管理する。

## 4.5 次フェーズ（コア振り分けロジック実装）への引き継ぎ

着手順の推奨：

1. `domain/money.ts`：`Yen` / `Bp` のブランド型、`bpToPercentString()`、`formatYen()`。
2. `domain/allocate.ts`：`computeAllocation()`（§1.7 の最大剰余法）。**先にユニットテストを書く**（境界値：`net = 0` / `1` / `999,999,999`、`ratioBp` が `3333×3 + 1`、カテゴリー 1 件・50 件）。
3. `domain/rebalance.ts`：`rebalance()`（AUTO_BALANCE のクランプ再帰、WARN_DIFF の差額計算、EC-10/11/21）。
4. `domain/validate.ts`：`validateRuleSet()` / `normalizeRatios()`（EC-01/02/12/14/16）。
5. `data/repository.ts`：`BudgetRepository` インターフェース定義＋ IndexedDB 実装（Dexie スキーマ）。
6. UI（S1 → S3 → S4 → S2 の順）。

このうち 1〜4 は UI・永続化に非依存で、プラットフォーム（A-01）と永続化方式（A-02）が未確定のままでも**即着手可能**。
