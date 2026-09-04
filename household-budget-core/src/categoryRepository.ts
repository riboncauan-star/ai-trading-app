/**
 * ============================================================================
 * Module 2: カテゴリーCRUDモジュール (Category CRUD Module)
 * ============================================================================
 * カテゴリー(費目)の追加・編集・削除・一覧取得を行う純粋関数群。
 * すべての関数は「現在のカテゴリー配列」を受け取り、「新しいカテゴリー配列」を
 * 返す(元の配列は変更しない、イミュータブルな設計)。状態の保持はこのモジュールの
 * 責務ではなく、呼び出し側(UI層のstate管理やModule3の永続化層)が担う。
 *
 * 【暫定仕様(ASSUMPTION) - 詳細は src/types.ts 冒頭コメントを参照】
 * - CRUD操作(追加・編集)そのものは割合合計100%の制約を強制しない。
 *   100%チェックは Module1 (振り分け計算実行時) の責務とする。
 *   これは、UI編集中に一時的に合計が100%から外れる状態を許容するため。
 * - カテゴリー削除時、削除対象の割合(%)は残りカテゴリーの「現在の割合に
 *   比例して」再配分する。残りカテゴリーの割合合計が0の場合は等分する。
 *   丸め誤差は再配分後に最大カテゴリーへ加算し、割合合計を保存する。
 */

import type {
  Category,
  IsoDateTimeString,
  NewCategoryInput,
  Percentage,
  UpdateCategoryInput,
} from "./types.js";
import {
  ValidationError,
  isValidPercentageValue,
  roundToPrecision,
  sumPercentages,
} from "./validation.js";
import { generateId } from "./idGenerator.js";

/** カテゴリー名・割合の形式が不正な場合に投げられるエラー。 */
export class InvalidCategoryInputError extends ValidationError {
  constructor(message: string) {
    super(message);
    this.name = "InvalidCategoryInputError";
  }
}

/** 同名のカテゴリーが既に存在する場合に投げられるエラー。 */
export class DuplicateCategoryNameError extends ValidationError {
  constructor(name: string) {
    super(`カテゴリー名「${name}」は既に使用されています。`);
    this.name = "DuplicateCategoryNameError";
  }
}

/** 指定した categoryId のカテゴリーが見つからない場合に投げられるエラー。 */
export class CategoryNotFoundError extends ValidationError {
  constructor(categoryId: string) {
    super(`カテゴリーが見つかりません。categoryId: ${categoryId}`);
    this.name = "CategoryNotFoundError";
  }
}

function normalizeNameForComparison(name: string): string {
  return name.trim().toLowerCase();
}

function assertValidName(
  name: unknown,
  excludeCategoryId: string | null,
  existingCategories: readonly Category[]
): string {
  if (typeof name !== "string" || name.trim().length === 0) {
    throw new InvalidCategoryInputError(
      "カテゴリー名は空でない文字列である必要があります。"
    );
  }
  const trimmedName = name.trim();
  const normalized = normalizeNameForComparison(trimmedName);
  const duplicate = existingCategories.find(
    (c) =>
      c.id !== excludeCategoryId &&
      normalizeNameForComparison(c.name) === normalized
  );
  if (duplicate) {
    throw new DuplicateCategoryNameError(trimmedName);
  }
  return trimmedName;
}

function assertValidPercentage(percentage: unknown): number {
  if (!isValidPercentageValue(percentage)) {
    throw new InvalidCategoryInputError(
      `カテゴリーの割合(percentage)は0以上100以下の有限数である必要があります。入力値: ${String(percentage)}`
    );
  }
  return percentage;
}

function findCategoryOrThrow(
  categories: readonly Category[],
  categoryId: string
): Category {
  const found = categories.find((c) => c.id === categoryId);
  if (!found) {
    throw new CategoryNotFoundError(categoryId);
  }
  return found;
}

/**
 * カテゴリー一覧を取得する。
 * 呼び出し側の配列を直接変更できないよう、防御的コピー(浅いコピー)を返す。
 *
 * @param categories 現在のカテゴリー配列。
 * @returns カテゴリー配列のコピー(登録順)。
 *
 * @example
 * ```ts
 * const all = listCategories(categories);
 * ```
 */
export function listCategories(
  categories: readonly Category[]
): Category[] {
  return [...categories];
}

/**
 * 新規カテゴリーを追加する。
 *
 * @param categories 現在のカテゴリー配列。
 * @param input 追加するカテゴリーの名称・割合。
 * @returns 追加後の新しいカテゴリー配列(元の配列は変更されない)。
 *
 * @throws {InvalidCategoryInputError} name が空文字、または percentage が0〜100の範囲外の場合。
 * @throws {DuplicateCategoryNameError} 同名のカテゴリーが既に存在する場合。
 *
 * @example
 * ```ts
 * const updated = addCategory(categories, { name: "生活費", percentage: 50 });
 * ```
 */
export function addCategory(
  categories: readonly Category[],
  input: NewCategoryInput
): Category[] {
  const name = assertValidName(input.name, null, categories);
  const percentage = assertValidPercentage(input.percentage);

  const now: IsoDateTimeString = new Date().toISOString();
  const newCategory: Category = {
    id: generateId(),
    name,
    percentage,
    createdAt: now,
    updatedAt: now,
  };

  return [...categories, newCategory];
}

/**
 * 既存カテゴリーを編集する(名称・割合のうち指定したフィールドのみ更新)。
 *
 * @param categories 現在のカテゴリー配列。
 * @param categoryId 編集対象のカテゴリーID。
 * @param updates 更新するフィールド(name・percentageのいずれも省略可)。
 * @returns 更新後の新しいカテゴリー配列(元の配列は変更されない)。
 *
 * @throws {CategoryNotFoundError} categoryId に対応するカテゴリーが存在しない場合。
 * @throws {InvalidCategoryInputError} name が空文字、または percentage が0〜100の範囲外の場合。
 * @throws {DuplicateCategoryNameError} 更新後の名称が他のカテゴリーと重複する場合。
 *
 * @example
 * ```ts
 * const updated = updateCategory(categories, "c1", { percentage: 40 });
 * ```
 */
export function updateCategory(
  categories: readonly Category[],
  categoryId: string,
  updates: UpdateCategoryInput
): Category[] {
  const target = findCategoryOrThrow(categories, categoryId);

  const nextName =
    updates.name !== undefined
      ? assertValidName(updates.name, categoryId, categories)
      : target.name;
  const nextPercentage =
    updates.percentage !== undefined
      ? assertValidPercentage(updates.percentage)
      : target.percentage;

  const updatedCategory: Category = {
    ...target,
    name: nextName,
    percentage: nextPercentage,
    updatedAt: new Date().toISOString(),
  };

  return categories.map((c) => (c.id === categoryId ? updatedCategory : c));
}

/**
 * カテゴリーを削除する。削除したカテゴリーの割合(%)は、残りカテゴリーの
 * 現在の割合に比例して再配分される(割合合計を保つため)。
 *
 * 再配分ルール:
 * - 残りカテゴリーが0件になる場合、再配分は行わず空配列を返す。
 * - 残りカテゴリーの割合合計が0%超の場合、各カテゴリーの現在割合に
 *   比例して削除分を配分する。
 * - 残りカテゴリーの割合合計が0%の場合(すべて0%)、削除分を等分する。
 * - 小数第2位に丸めた際の誤差は、再配分後の割合が最大のカテゴリーに
 *   加算し、割合合計を厳密に保存する。
 *
 * @param categories 現在のカテゴリー配列。
 * @param categoryId 削除対象のカテゴリーID。
 * @returns 削除・再配分後の新しいカテゴリー配列。
 *
 * @throws {CategoryNotFoundError} categoryId に対応するカテゴリーが存在しない場合。
 *
 * @example
 * ```ts
 * // categories = [ {id:"a", percentage:50}, {id:"b", percentage:25}, {id:"c", percentage:25} ]
 * const updated = deleteCategory(categories, "a");
 * // "a" の50%が b, c の割合比(25:25 = 1:1)で再配分され、
 * // updated = [ {id:"b", percentage:50}, {id:"c", percentage:50} ]
 * ```
 */
export function deleteCategory(
  categories: readonly Category[],
  categoryId: string
): Category[] {
  const target = findCategoryOrThrow(categories, categoryId);
  const remaining = categories.filter((c) => c.id !== categoryId);

  if (remaining.length === 0) {
    return [];
  }

  return redistributePercentage(remaining, target.percentage);
}

/**
 * 残りカテゴリーへ、削除されたカテゴリー分の割合(%)を再配分する内部関数。
 * (このモジュール外にも有用なため named export しているが、通常は
 *  `deleteCategory` 経由で使用することを想定している。)
 */
export function redistributePercentage(
  remaining: readonly Category[],
  removedPercentage: Percentage
): Category[] {
  if (remaining.length === 0 || removedPercentage === 0) {
    return [...remaining];
  }

  const remainingTotal = sumPercentages(remaining.map((c) => c.percentage));
  const now: IsoDateTimeString = new Date().toISOString();

  const rawNewPercentages: number[] = remaining.map((category) => {
    const share =
      remainingTotal > 0
        ? (category.percentage / remainingTotal) * removedPercentage
        : removedPercentage / remaining.length;
    return category.percentage + share;
  });

  // 小数第2位に丸め、丸め誤差(合計のズレ)を計算する。
  const roundedPercentages = rawNewPercentages.map((p) =>
    roundToPrecision(p, 2)
  );
  const targetTotal = roundToPrecision(
    sumPercentages(remaining.map((c) => c.percentage)) + removedPercentage,
    2
  );
  const roundedTotal = roundToPrecision(sumPercentages(roundedPercentages), 2);
  const drift = roundToPrecision(targetTotal - roundedTotal, 2);

  if (drift !== 0) {
    let largestIndex = 0;
    for (let i = 1; i < roundedPercentages.length; i += 1) {
      const current = roundedPercentages[i] as number;
      const largestSoFar = roundedPercentages[largestIndex] as number;
      if (current > largestSoFar) {
        largestIndex = i;
      }
    }
    roundedPercentages[largestIndex] = roundToPrecision(
      (roundedPercentages[largestIndex] as number) + drift,
      2
    );
  }

  return remaining.map((category, index) => ({
    ...category,
    percentage: roundedPercentages[index] as number,
    updatedAt: now,
  }));
}
