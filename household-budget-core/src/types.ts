/**
 * ============================================================================
 * 共有型定義 (Shared Domain Types)
 * ============================================================================
 *
 * 【重要な注意】
 * このセッションでは前フェーズ(設計フェーズ)の成果物として以下が
 * 提供される想定だったが、本セッション開始時点では添付されていなかった:
 *   - データモデル定義書(エンティティ・フィールド名・型・制約)
 *   - 技術スタック選定書(採用した永続化方式)
 *   - エッジケース対処方針(端数処理方式、割合合計100%チェック仕様)
 *
 * クラウド上で自律実行するエージェントとして、対話的な確認待ちで
 * 作業を停止せず、以下を「暫定の確定仕様」として採用した。
 * 正式な設計書が提示された場合は、本ファイルおよび各モジュール内の
 * "ASSUMPTION" コメントを参照して差分を確認し、必要な箇所を更新すること。
 *
 * 【暫定仕様(ASSUMPTION)一覧】
 * 1. 端数処理方式:
 *    各カテゴリーの金額は「切り捨て(Math.floor)」で算出し、
 *    切り捨てにより生じた残余(円)は「金額が最大のカテゴリー」に
 *    まとめて加算する。同額で最大が複数ある場合は配列内で最初に
 *    出現したカテゴリーを採用する。
 *    → 手取り給料の合計と各カテゴリー金額の合計が必ず一致することを保証する。
 *
 * 2. 割合合計100%チェック仕様:
 *    浮動小数点誤差を許容するため、許容誤差 PERCENTAGE_SUM_TOLERANCE(1e-6)
 *    を用いて `|合計 - 100| <= 許容誤差` を満たさない場合はエラーとする。
 *    カテゴリー0件の場合は合計0%となり、常にエラーとなる。
 *
 * 3. カテゴリー削除時の再配分方式:
 *    削除されたカテゴリーの割合を、残りカテゴリーの「現在の割合に比例して」
 *    再配分する。残りカテゴリーの割合合計が0の場合は等分する。
 *    小数第2位までに丸め、丸め誤差は最大カテゴリーに加算して合計を保存する。
 *
 * 4. 永続化方式:
 *    ブラウザの localStorage を採用する(同期API・小規模な構造化データの
 *    保存に適しており、追加の非同期処理やDBスキーマ管理が不要なため)。
 *    将来 IndexedDB 等へ移行する場合に備え、`RuleStorageAdapter` という
 *    抽象インターフェースを介して実装しており、アダプタを差し替えるだけで
 *    移行可能な構造にしている。
 * ============================================================================
 */

/** 金額(円)。実装上は整数のみを許可する(1円未満は扱わない)。 */
export type Yen = number;

/** 割合(%)。0以上100以下の数値。小数を許容する(例: 33.33)。 */
export type Percentage = number;

/** ISO 8601 形式の日時文字列 (例: "2026-09-04T04:52:00.000Z")。 */
export type IsoDateTimeString = string;

/**
 * カテゴリー(費目)エンティティ。
 * 家計簿アプリにおいて給料を振り分ける先の単位。
 */
export interface Category {
  /** カテゴリーの一意識別子(UUID文字列)。 */
  readonly id: string;
  /** カテゴリー名(表示名)。空文字は不可。カテゴリー間で重複不可(大小文字・前後空白を無視して比較)。 */
  readonly name: string;
  /** このカテゴリーへ配分する割合(%)。0以上100以下。 */
  readonly percentage: Percentage;
  /** 作成日時(ISO 8601)。 */
  readonly createdAt: IsoDateTimeString;
  /** 最終更新日時(ISO 8601)。 */
  readonly updatedAt: IsoDateTimeString;
}

/** カテゴリー新規作成時の入力。 */
export interface NewCategoryInput {
  readonly name: string;
  readonly percentage: Percentage;
}

/** カテゴリー編集時の入力(指定したフィールドのみ更新される)。 */
export interface UpdateCategoryInput {
  readonly name?: string;
  readonly percentage?: Percentage;
}

/**
 * 振り分け計算モジュールへ渡すカテゴリー入力。
 * `Category` から計算に必要な部分のみを抜き出した構造。
 * (Module2 の `Category` をそのまま渡すことも可能。)
 */
export interface CategoryAllocationInput {
  readonly categoryId: string;
  readonly categoryName: string;
  readonly percentage: Percentage;
}

/** 1カテゴリー分の振り分け結果。 */
export interface CategoryAllocationResult extends CategoryAllocationInput {
  /** このカテゴリーへ配分された金額(円、整数)。 */
  readonly amount: Yen;
}

/** 端数処理によって残余(円)がどのカテゴリーに加算されたかの情報。 */
export interface RoundingAdjustment {
  /** 残余が加算されたカテゴリーのID。残余が0円だった場合は null。 */
  readonly categoryId: string | null;
  /** 加算された残余金額(円)。0以上。 */
  readonly amount: Yen;
}

/** 振り分け計算モジュールの戻り値。 */
export interface DistributeSalaryResult {
  /** 入力された手取り給料(円)。 */
  readonly netSalary: Yen;
  /** カテゴリーごとの振り分け結果(入力配列と同じ順序)。 */
  readonly allocations: readonly CategoryAllocationResult[];
  /** 端数処理の適用結果。 */
  readonly roundingAdjustment: RoundingAdjustment;
}

/**
 * デフォルトルール(永続化される「カテゴリー名+割合」のテンプレート)。
 * Module2 の `Category` とは異なり、id・タイムスタンプを持たない
 * 軽量な構造体として定義する(永続化スキーマを最小限に保つため)。
 */
export interface DefaultAllocationRule {
  readonly categoryName: string;
  readonly percentage: Percentage;
}
