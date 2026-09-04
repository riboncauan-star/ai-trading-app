/**
 * ============================================================================
 * 共有検証ユーティリティ (Shared Validation Utilities)
 * ============================================================================
 * 振り分け計算モジュール・ルール永続化モジュールの双方で使用する
 * 「割合合計100%チェック」および数値バリデーションの共通実装。
 * ロジックを一箇所に集約し、モジュール間で仕様がずれないようにする。
 */

/**
 * 割合合計が100%かどうかを判定する際の許容誤差。
 * JavaScriptのfloat演算誤差(例: 0.1 + 0.2 !== 0.3)を吸収するために設ける。
 *
 * ASSUMPTION: 許容誤差は 1e-6 (0.000001%) とする。
 * 設計書で別の許容誤差が指定された場合はこの値を差し替えること。
 */
export const PERCENTAGE_SUM_TOLERANCE = 1e-6;

/** 割合の許容範囲(0以上100以下)。 */
export const MIN_PERCENTAGE = 0;
export const MAX_PERCENTAGE = 100;

/** 汎用の検証エラー。呼び出し側(UI層)でキャッチしてユーザー向けメッセージに変換する想定。 */
export class ValidationError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ValidationError";
  }
}

/** 割合合計が100%(許容誤差内)でない場合に投げられるエラー。 */
export class PercentageSumError extends ValidationError {
  /** 実際に計算された割合合計(%)。デバッグ・エラーメッセージ表示用。 */
  public readonly actualSum: number;

  constructor(actualSum: number) {
    super(
      `割合の合計は100%である必要があります。現在の合計: ${actualSum}%`
    );
    this.name = "PercentageSumError";
    this.actualSum = actualSum;
  }
}

/** 数値が有限数(NaN・Infinityでない)かどうかを検証する。 */
export function isFiniteNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

/**
 * 割合の値として妥当か(有限数かつ0〜100の範囲内)を検証する。
 * 不正な場合は false を返す(呼び出し側でエラーメッセージを組み立てる)。
 */
export function isValidPercentageValue(value: unknown): value is number {
  return (
    isFiniteNumber(value) &&
    value >= MIN_PERCENTAGE &&
    value <= MAX_PERCENTAGE
  );
}

/** 割合配列の合計値を返す。 */
export function sumPercentages(percentages: readonly number[]): number {
  return percentages.reduce((sum, p) => sum + p, 0);
}

/**
 * 割合合計が100%(許容誤差 `PERCENTAGE_SUM_TOLERANCE` 以内)かどうかを判定する。
 * カテゴリー0件(空配列)の場合は合計0%となり、常に false を返す。
 */
export function isPercentageSumValid(percentages: readonly number[]): boolean {
  const sum = sumPercentages(percentages);
  return Math.abs(sum - 100) <= PERCENTAGE_SUM_TOLERANCE;
}

/**
 * 割合合計が100%であることを検証し、そうでなければ `PercentageSumError` を投げる。
 * 振り分け計算モジュール・ルール永続化モジュールの双方から呼び出される。
 */
export function assertPercentageSumIsHundred(
  percentages: readonly number[]
): void {
  const sum = sumPercentages(percentages);
  if (Math.abs(sum - 100) > PERCENTAGE_SUM_TOLERANCE) {
    throw new PercentageSumError(roundToPrecision(sum, 6));
  }
}

/**
 * 浮動小数点誤差(いわゆる "float dust")を除去するため、
 * 指定した小数桁数に丸めた数値を返す。
 * 例: roundToPrecision(0.1 + 0.2, 6) === 0.3
 */
export function roundToPrecision(value: number, decimals: number): number {
  const factor = 10 ** decimals;
  return Math.round((value + Number.EPSILON) * factor) / factor;
}
