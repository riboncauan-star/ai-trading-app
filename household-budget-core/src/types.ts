/**
 * ドメイン共通の型定義。
 *
 * 前フェーズの「データモデル定義書」が未提供だったため、本セッションでは
 * 以下のデータモデルを設計判断として確定し、これを前提に実装している。
 * (詳細な根拠は README.md の「前提とした設計判断」を参照)
 *
 *  - Category: 家計簿の配分先カテゴリー
 *      - id        : string  … カテゴリーの一意識別子 (UUID v4 文字列)
 *      - name      : string  … カテゴリー名 (1〜30文字, 前後空白除去後に非空)
 *      - percentage: number  … 配分割合 (0 より大きく 100 以下, 小数第2位まで)
 *      - createdAt : string  … 作成日時 (ISO8601)
 *      - updatedAt : string  … 更新日時 (ISO8601)
 *
 *  - DefaultAllocationRule: 永続化される「デフォルトルール」
 *      - version   : number     … スキーマバージョン (将来のマイグレーション用)
 *      - categories: Category[] … カテゴリーと割合の一覧
 *      - updatedAt : string     … 最終保存日時 (ISO8601)
 */

/** カテゴリー1件を表すレコード。 */
export interface Category {
  /** カテゴリーの一意識別子 (UUID v4 文字列)。 */
  readonly id: string;
  /** カテゴリー名。1〜30文字、前後の空白は除去済みであること。 */
  name: string;
  /**
   * 配分割合(%)。0 より大きく 100 以下。
   * 小数は第2位まで許容 (例: 33.33)。
   */
  percentage: number;
  /** 作成日時 (ISO8601文字列)。 */
  readonly createdAt: string;
  /** 更新日時 (ISO8601文字列)。 */
  updatedAt: string;
}

/** カテゴリー新規作成時の入力。 */
export interface CategoryInput {
  name: string;
  percentage: number;
}

/** カテゴリー更新時の入力 (指定したフィールドのみ更新)。 */
export interface CategoryUpdateInput {
  name?: string;
  percentage?: number;
}

/** 永続化される「デフォルトルール」(カテゴリー名・割合の組み合わせ)。 */
export interface DefaultAllocationRule {
  /** スキーマバージョン。将来のマイグレーションで使用する。 */
  version: number;
  /** ルールに含まれるカテゴリー一覧。 */
  categories: Category[];
  /** 最終保存日時 (ISO8601文字列)。 */
  updatedAt: string;
}

/** 1カテゴリーに対する配分結果。 */
export interface CategoryAllocation {
  categoryId: string;
  categoryName: string;
  /** そのカテゴリーに適用された配分割合(%)。 */
  percentage: number;
  /** 配分された金額(円)。常に整数。 */
  amount: number;
}

/** エラーコード一覧。UI側での分岐・メッセージ表示に利用する。 */
export type CoreErrorCode =
  | 'INVALID_SALARY'
  | 'EMPTY_CATEGORIES'
  | 'INVALID_PERCENTAGE_VALUE'
  | 'PERCENTAGE_SUM_MISMATCH'
  | 'DUPLICATE_CATEGORY_NAME'
  | 'INVALID_CATEGORY_NAME'
  | 'CATEGORY_NOT_FOUND'
  | 'STORAGE_UNAVAILABLE'
  | 'INVALID_STORED_DATA';

/** コアモジュール共通のエラー情報。 */
export interface CoreError {
  code: CoreErrorCode;
  message: string;
}

/** 成功・失敗を明示する Result 型。例外を投げず呼び出し側に判定させる。 */
export type Result<T> =
  | { success: true; data: T }
  | { success: false; error: CoreError };
