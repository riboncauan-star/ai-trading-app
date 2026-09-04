/**
 * モジュール(1): 振り分け計算モジュール
 *
 * 手取り給料(円)と割合配列を受け取り、各カテゴリーへの配分金額(円)を返す。
 * UI/フレームワークに依存しない純粋関数のみで構成する。
 *
 * --- 端数処理方式 (設計判断) ---
 * 前フェーズの「エッジケース対処方針」が未提供だったため、本セッションでは
 * 以下の方式を確定して実装した (README.md も参照)。
 *
 *   1. 各カテゴリーの金額は `Math.floor(手取り額 × 割合 / 100)` で切り捨て算出する。
 *   2. 手取り額から各カテゴリーの切り捨て額の合計を差し引いた残余(円未満の端数の合計、
 *      整数円)は、"割合が最大のカテゴリー" に全額加算する。
 *      これにより Σ(配分額) は必ず手取り額と一致する(1円単位のズレも発生しない)。
 *   3. 割合が同率で最大のカテゴリーが複数存在する場合は、入力配列で先に出現した
 *      カテゴリーを採用する(決定的な挙動を保証するため)。
 *   4. floatの誤差(例: 1000 × 33.33 / 100 が 333.3 ではなく
 *      333.29999999999995 になる等)を避けるため、切り捨て前に小数第6位で丸めて
 *      から `Math.floor` を適用する。
 *
 * --- 割合合計100%チェック仕様 (設計判断) ---
 *   - 割合の合計は 100 ± 1e-6 (float誤差許容値) の範囲でなければならない。
 *   - 範囲外の場合は計算を一切実行せず、エラー(`PERCENTAGE_SUM_MISMATCH`)を返す。
 *   - カテゴリーが1件も無い場合も計算を実行せず、エラー(`EMPTY_CATEGORIES`)を返す。
 */

import { CategoryAllocation, CoreError, Result } from './types';

/** 割合合計チェックに使う許容誤差。 */
export const PERCENTAGE_SUM_EPSILON = 1e-6;

/** 個々の割合値として許容する最小/最大値。 */
export const MIN_PERCENTAGE = 0;
export const MAX_PERCENTAGE = 100;

/** 振り分け計算モジュールが受け取るカテゴリー情報の最小形。 */
export interface AllocationCategoryInput {
  /** カテゴリーの一意識別子。 */
  id: string;
  /** カテゴリー名 (結果に含めて返すための表示用情報)。 */
  name: string;
  /** 配分割合(%)。0 より大きく 100 以下。 */
  percentage: number;
}

/** 振り分け計算が成功した場合の戻り値。 */
export interface AllocationOutcome {
  /** 入力として渡された手取り給料(円)。 */
  netSalary: number;
  /** カテゴリーごとの配分結果 (入力順を維持)。 */
  allocations: CategoryAllocation[];
  /** 配分額の合計(円)。必ず netSalary と一致する。 */
  totalAllocated: number;
}

function makeError(code: CoreError['code'], message: string): Result<never> {
  return { success: false, error: { code, message } };
}

/**
 * floatの表現誤差を吸収したうえで切り捨てる。
 * 例: preciseFloor(333.29999999999995) -> 333 ではなく 333 のままだが、
 *     preciseFloor(333.29999999999995, 6) は 333.3 相当に丸めてから floor するため
 *     意図しない 1 円のズレを防ぐ。
 */
export function preciseFloor(value: number, precision = 6): number {
  const factor = Math.pow(10, precision);
  const rounded = Math.round(value * factor) / factor;
  return Math.floor(rounded);
}

/**
 * カテゴリー配列の割合合計が 100% (許容誤差内) かどうかを検証する。
 * ルール永続化モジュールの保存時バリデーションからも再利用される。
 */
export function validatePercentageSum(
  categories: ReadonlyArray<Pick<AllocationCategoryInput, 'percentage'>>,
  epsilon: number = PERCENTAGE_SUM_EPSILON
): Result<{ sum: number }> {
  if (categories.length === 0) {
    return makeError('EMPTY_CATEGORIES', 'カテゴリーが1件も指定されていません。');
  }

  for (const category of categories) {
    const { percentage } = category;
    if (
      typeof percentage !== 'number' ||
      !Number.isFinite(percentage) ||
      percentage <= MIN_PERCENTAGE ||
      percentage > MAX_PERCENTAGE
    ) {
      return makeError(
        'INVALID_PERCENTAGE_VALUE',
        `割合は 0 より大きく 100 以下の数値である必要があります (受け取った値: ${percentage})。`
      );
    }
  }

  const sum = categories.reduce((acc, c) => acc + c.percentage, 0);
  if (Math.abs(sum - 100) > epsilon) {
    return makeError(
      'PERCENTAGE_SUM_MISMATCH',
      `割合の合計は100%である必要があります (現在の合計: ${sum}%)。`
    );
  }

  return { success: true, data: { sum } };
}

/**
 * 手取り給料と割合配列から、各カテゴリーへの配分金額(円)を計算する。
 *
 * @param netSalaryYen 手取り給料(円)。0以上の整数であること。
 * @param categories   配分先カテゴリー配列 (割合合計は100%である必要がある)。
 * @returns 成功時は各カテゴリーの配分金額を含む `AllocationOutcome`、
 *          失敗時はエラーコード付きの `CoreError` を持つ `Result`。
 *
 * 呼び出し例:
 * ```ts
 * const result = allocateSalary(300000, [
 *   { id: 'c1', name: '貯蓄', percentage: 33.33 },
 *   { id: 'c2', name: '生活費', percentage: 33.33 },
 *   { id: 'c3', name: '趣味', percentage: 33.34 },
 * ]);
 * if (result.success) {
 *   console.log(result.data.allocations);
 * } else {
 *   console.error(result.error.code, result.error.message);
 * }
 * ```
 */
export function allocateSalary(
  netSalaryYen: number,
  categories: ReadonlyArray<AllocationCategoryInput>
): Result<AllocationOutcome> {
  if (
    typeof netSalaryYen !== 'number' ||
    !Number.isFinite(netSalaryYen) ||
    netSalaryYen < 0 ||
    !Number.isInteger(netSalaryYen)
  ) {
    return makeError(
      'INVALID_SALARY',
      `手取り給料は0以上の整数(円)である必要があります (受け取った値: ${netSalaryYen})。`
    );
  }

  const sumValidation = validatePercentageSum(categories);
  if (!sumValidation.success) {
    return sumValidation;
  }

  // 手取り額が 0 の場合は全カテゴリー 0 円で確定させる(端数処理不要)。
  if (netSalaryYen === 0) {
    const allocations: CategoryAllocation[] = categories.map((c) => ({
      categoryId: c.id,
      categoryName: c.name,
      percentage: c.percentage,
      amount: 0,
    }));
    return { success: true, data: { netSalary: 0, allocations, totalAllocated: 0 } };
  }

  const flooredAmounts = categories.map((c) =>
    preciseFloor((netSalaryYen * c.percentage) / 100)
  );

  const flooredTotal = flooredAmounts.reduce((acc, v) => acc + v, 0);
  const remainder = netSalaryYen - flooredTotal;

  // 割合が最大のカテゴリーのインデックスを求める (同率の場合は先に出現した方)。
  let maxIndex = 0;
  for (let i = 1; i < categories.length; i += 1) {
    if (categories[i]!.percentage > categories[maxIndex]!.percentage) {
      maxIndex = i;
    }
  }

  const finalAmounts = [...flooredAmounts];
  finalAmounts[maxIndex] = finalAmounts[maxIndex]! + remainder;

  const allocations: CategoryAllocation[] = categories.map((c, i) => ({
    categoryId: c.id,
    categoryName: c.name,
    percentage: c.percentage,
    amount: finalAmounts[i]!,
  }));

  const totalAllocated = allocations.reduce((acc, a) => acc + a.amount, 0);

  return {
    success: true,
    data: { netSalary: netSalaryYen, allocations, totalAllocated },
  };
}
