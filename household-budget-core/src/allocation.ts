/**
 * ============================================================================
 * Module 1: 振り分け計算モジュール (Salary Allocation Module)
 * ============================================================================
 * 手取り給料と割合配列を受け取り、各カテゴリーへの配分金額(円)を返す。
 * 純粋関数のみで構成されており、外部状態(DOM・ストレージ等)には依存しない。
 *
 * 【暫定仕様(ASSUMPTION) - 詳細は src/types.ts 冒頭コメントを参照】
 * - 端数処理: 各カテゴリー金額は切り捨て(floor)。切り捨てで生じた残余(円)は
 *   金額が最大のカテゴリー1件にまとめて加算する(同額最大時は先頭要素を採用)。
 * - 割合合計チェック: |合計 - 100| が PERCENTAGE_SUM_TOLERANCE(1e-6) を超える場合はエラー。
 */

import type {
  CategoryAllocationInput,
  CategoryAllocationResult,
  DistributeSalaryResult,
  RoundingAdjustment,
  Yen,
} from "./types.js";
import {
  ValidationError,
  assertPercentageSumIsHundred,
  isFiniteNumber,
  isValidPercentageValue,
  roundToPrecision,
} from "./validation.js";

/** 手取り給料の値が不正な場合に投げられるエラー。 */
export class InvalidNetSalaryError extends ValidationError {
  constructor(message: string) {
    super(message);
    this.name = "InvalidNetSalaryError";
  }
}

/** カテゴリー入力(id・名称・割合)が不正な場合に投げられるエラー。 */
export class InvalidCategoryAllocationInputError extends ValidationError {
  constructor(message: string) {
    super(message);
    this.name = "InvalidCategoryAllocationInputError";
  }
}

/**
 * 手取り給料(円)が計算可能な値かどうかを検証する。
 * 要件: 有限数・0以上・整数(1円未満の給料は想定しない)であること。
 */
function assertValidNetSalary(netSalary: unknown): asserts netSalary is Yen {
  if (!isFiniteNumber(netSalary)) {
    throw new InvalidNetSalaryError(
      `手取り給料は有限な数値である必要があります。入力値: ${String(netSalary)}`
    );
  }
  if (netSalary < 0) {
    throw new InvalidNetSalaryError(
      `手取り給料は0以上である必要があります。入力値: ${netSalary}`
    );
  }
  if (!Number.isInteger(netSalary)) {
    throw new InvalidNetSalaryError(
      `手取り給料は円単位の整数である必要があります。入力値: ${netSalary}`
    );
  }
}

/** カテゴリー入力配列の各要素が妥当な形式であることを検証する。 */
function assertValidCategoryInputs(
  categories: readonly CategoryAllocationInput[]
): void {
  const seenIds = new Set<string>();

  categories.forEach((category, index) => {
    if (
      typeof category.categoryId !== "string" ||
      category.categoryId.trim().length === 0
    ) {
      throw new InvalidCategoryAllocationInputError(
        `カテゴリー[${index}]の categoryId は空でない文字列である必要があります。`
      );
    }
    if (seenIds.has(category.categoryId)) {
      throw new InvalidCategoryAllocationInputError(
        `categoryId が重複しています: ${category.categoryId}`
      );
    }
    seenIds.add(category.categoryId);

    if (
      typeof category.categoryName !== "string" ||
      category.categoryName.trim().length === 0
    ) {
      throw new InvalidCategoryAllocationInputError(
        `カテゴリー[${index}] (id: ${category.categoryId}) の categoryName は空でない文字列である必要があります。`
      );
    }

    if (!isValidPercentageValue(category.percentage)) {
      throw new InvalidCategoryAllocationInputError(
        `カテゴリー「${category.categoryName}」の percentage は0以上100以下の有限数である必要があります。入力値: ${String(category.percentage)}`
      );
    }
  });
}

/**
 * 手取り給料を、設定済みカテゴリーの割合に従って各カテゴリーへ振り分ける。
 *
 * @param netSalary 手取り給料(円、0以上の整数)。
 * @param categories 振り分け先カテゴリーの配列(id・名称・割合)。
 *   割合の合計は100%(許容誤差 1e-6)である必要がある。
 *
 * @returns 各カテゴリーへの配分結果と、端数処理でどのカテゴリーに
 *   残余が加算されたかを示す `roundingAdjustment` を含む結果オブジェクト。
 *
 * @throws {InvalidNetSalaryError} netSalary が不正な場合(負数・非整数・非数値)。
 * @throws {InvalidCategoryAllocationInputError} カテゴリー入力の形式が不正な場合。
 * @throws {PercentageSumError} 割合合計が100%でない場合(カテゴリー0件を含む)。
 *
 * @example
 * ```ts
 * const result = distributeSalary(300000, [
 *   { categoryId: "c1", categoryName: "生活費", percentage: 50 },
 *   { categoryId: "c2", categoryName: "貯蓄",   percentage: 30 },
 *   { categoryId: "c3", categoryName: "娯楽費", percentage: 20 },
 * ]);
 * // result.allocations => [
 * //   { categoryId: "c1", categoryName: "生活費", percentage: 50, amount: 150000 },
 * //   { categoryId: "c2", categoryName: "貯蓄",   percentage: 30, amount: 90000 },
 * //   { categoryId: "c3", categoryName: "娯楽費", percentage: 20, amount: 60000 },
 * // ]
 * ```
 */
export function distributeSalary(
  netSalary: number,
  categories: readonly CategoryAllocationInput[]
): DistributeSalaryResult {
  assertValidNetSalary(netSalary);
  assertValidCategoryInputs(categories);
  // カテゴリー0件の場合、割合合計は0%となり必ずここでエラーとなる。
  assertPercentageSumIsHundred(categories.map((c) => c.percentage));

  // Step 1: 各カテゴリーの「切り捨て後」金額を算出する。
  // 浮動小数点誤差(例: 33.3 * 1000 / 100 が 332.99999999999994 になる等)を
  // 除去するため、floor する前に roundToPrecision で誤差を補正する。
  const flooredAmounts: Yen[] = categories.map((category) => {
    const rawAmount = (netSalary * category.percentage) / 100;
    return Math.floor(roundToPrecision(rawAmount, 6));
  });

  const flooredTotal = flooredAmounts.reduce((sum, amount) => sum + amount, 0);
  const remainder = netSalary - flooredTotal;

  // Step 2: 切り捨てで生じた残余(円)を「金額が最大のカテゴリー」に加算する。
  // 同額で最大が複数存在する場合は、配列内で最初に出現した要素を採用する。
  let largestIndex: number | null = null;
  if (categories.length > 0) {
    largestIndex = 0;
    for (let i = 1; i < flooredAmounts.length; i += 1) {
      const current = flooredAmounts[i] as number;
      const largestSoFar = flooredAmounts[largestIndex] as number;
      if (current > largestSoFar) {
        largestIndex = i;
      }
    }
  }

  const finalAmounts = [...flooredAmounts];
  let roundingAdjustment: RoundingAdjustment = { categoryId: null, amount: 0 };

  if (remainder > 0 && largestIndex !== null) {
    finalAmounts[largestIndex] =
      (finalAmounts[largestIndex] as number) + remainder;
    roundingAdjustment = {
      categoryId: (categories[largestIndex] as CategoryAllocationInput)
        .categoryId,
      amount: remainder,
    };
  }

  const allocations: CategoryAllocationResult[] = categories.map(
    (category, index) => ({
      categoryId: category.categoryId,
      categoryName: category.categoryName,
      percentage: category.percentage,
      amount: finalAmounts[index] as number,
    })
  );

  // 防御的チェック: 計算結果の合計が入力給料と厳密に一致することを保証する。
  // (通常のロジックでは常に一致するはずだが、将来の改変で不整合が入り込んだ場合に
  //  早期検出できるようにするための内部整合性チェック。)
  const finalTotal = allocations.reduce((sum, a) => sum + a.amount, 0);
  if (finalTotal !== netSalary) {
    throw new Error(
      `[internal] 振り分け結果の合計(${finalTotal}円)が手取り給料(${netSalary}円)と一致しません。実装を確認してください。`
    );
  }

  return {
    netSalary,
    allocations,
    roundingAdjustment,
  };
}
