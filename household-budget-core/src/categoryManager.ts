/**
 * モジュール(2): カテゴリーCRUDモジュール
 *
 * カテゴリー配列に対する 追加/編集/削除/一覧取得 を行う純粋関数群。
 * すべての関数は入力配列を変更せず、新しい配列を返す(イミュータブル)。
 * 状態管理(どこに配列を保持するか)はUI層/呼び出し側の責務とする。
 *
 * --- 削除時の割合再配分ロジック (設計判断) ---
 * 前フェーズの「エッジケース対処方針」にカテゴリー削除時の挙動が定義されていな
 * かったため、本セッションでは以下を確定して実装した (README.md も参照)。
 *
 *   - デフォルト('proportional'): 削除するカテゴリーの割合を、残りのカテゴリー
 *     に "現在の割合の比率" で按分して加算する。例えば A:60% B:40% のときに
 *     割合0%のカテゴリーCを追加した後Cを削除しても A:B の比率(60:40)は保たれる。
 *   - 'equal': 削除する割合を残りのカテゴリーに均等に加算する。
 *   - 'none': 残りのカテゴリーの割合はそのまま(合計が100%でなくなる可能性がある)。
 *   - 按分計算は小数第2位に丸めるため生じ得る ±0.01%程度の丸め誤差は、
 *     再配分後に割合が最大のカテゴリーへ寄せて吸収し、合計を100%に一致させる。
 */

import {
  Category,
  CategoryInput,
  CategoryUpdateInput,
  CoreError,
  Result,
} from './types';
import { MAX_PERCENTAGE, MIN_PERCENTAGE } from './allocation';

const NAME_MAX_LENGTH = 30;

function makeError(code: CoreError['code'], message: string): Result<never> {
  return { success: false, error: { code, message } };
}

function nowIso(): string {
  return new Date().toISOString();
}

/** ブラウザ/Node/テスト環境のいずれでも動作する UUID v4 生成。 */
function generateId(): string {
  const cryptoObj: { randomUUID?: () => string } | undefined = (
    globalThis as unknown as { crypto?: { randomUUID?: () => string } }
  ).crypto;
  if (cryptoObj?.randomUUID) {
    return cryptoObj.randomUUID();
  }
  // フォールバック(暗号強度は求めないアプリ内一意ID用途のため許容する)。
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (ch) => {
    const r = (Math.random() * 16) | 0;
    const v = ch === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

function roundTo2(value: number): number {
  return Math.round(value * 100) / 100;
}

function normalizeName(name: unknown): Result<string> {
  if (typeof name !== 'string') {
    return makeError('INVALID_CATEGORY_NAME', 'カテゴリー名は文字列で指定してください。');
  }
  const trimmed = name.trim();
  if (trimmed.length === 0) {
    return makeError('INVALID_CATEGORY_NAME', 'カテゴリー名を空にすることはできません。');
  }
  if (trimmed.length > NAME_MAX_LENGTH) {
    return makeError(
      'INVALID_CATEGORY_NAME',
      `カテゴリー名は${NAME_MAX_LENGTH}文字以内で指定してください。`
    );
  }
  return { success: true, data: trimmed };
}

function validatePercentageValue(percentage: unknown): Result<number> {
  if (typeof percentage !== 'number' || !Number.isFinite(percentage)) {
    return makeError(
      'INVALID_PERCENTAGE_VALUE',
      '割合は数値で指定してください。'
    );
  }
  if (percentage <= MIN_PERCENTAGE || percentage > MAX_PERCENTAGE) {
    return makeError(
      'INVALID_PERCENTAGE_VALUE',
      `割合は0より大きく100以下で指定してください (受け取った値: ${percentage})。`
    );
  }
  return { success: true, data: roundTo2(percentage) };
}

function isDuplicateName(
  categories: ReadonlyArray<Category>,
  name: string,
  excludeId?: string
): boolean {
  const lower = name.toLowerCase();
  return categories.some(
    (c) => c.id !== excludeId && c.name.toLowerCase() === lower
  );
}

/** 現在のカテゴリー一覧を取得する(渡された配列のシャローコピーを返す)。 */
export function listCategories(categories: ReadonlyArray<Category>): Category[] {
  return [...categories];
}

/**
 * カテゴリーを新規追加する。
 *
 * 注意: 本関数は割合合計が100%になることを強制しない。
 * 100%チェックは「振り分け計算モジュール」の実行時、および
 * 「ルール永続化モジュール」の保存時に行われる。
 *
 * @param categories 現在のカテゴリー配列。
 * @param input      追加するカテゴリーの名前と割合。
 * @param options    テスト用に id / 現在時刻を注入するためのオプション。
 */
export function addCategory(
  categories: ReadonlyArray<Category>,
  input: CategoryInput,
  options?: { id?: string; now?: () => string }
): Result<Category[]> {
  const nameResult = normalizeName(input?.name);
  if (!nameResult.success) return nameResult;

  const percentageResult = validatePercentageValue(input?.percentage);
  if (!percentageResult.success) return percentageResult;

  if (isDuplicateName(categories, nameResult.data)) {
    return makeError(
      'DUPLICATE_CATEGORY_NAME',
      `カテゴリー名「${nameResult.data}」は既に使用されています。`
    );
  }

  const timestamp = (options?.now ?? nowIso)();
  const newCategory: Category = {
    id: options?.id ?? generateId(),
    name: nameResult.data,
    percentage: percentageResult.data,
    createdAt: timestamp,
    updatedAt: timestamp,
  };

  return { success: true, data: [...categories, newCategory] };
}

/**
 * 既存カテゴリーを編集する(名前・割合のいずれか、または両方)。
 */
export function updateCategory(
  categories: ReadonlyArray<Category>,
  categoryId: string,
  changes: CategoryUpdateInput,
  options?: { now?: () => string }
): Result<Category[]> {
  const index = categories.findIndex((c) => c.id === categoryId);
  if (index === -1) {
    return makeError('CATEGORY_NOT_FOUND', `カテゴリーID「${categoryId}」が見つかりません。`);
  }

  const target = categories[index]!;
  let nextName = target.name;
  let nextPercentage = target.percentage;

  if (changes.name !== undefined) {
    const nameResult = normalizeName(changes.name);
    if (!nameResult.success) return nameResult;
    if (isDuplicateName(categories, nameResult.data, categoryId)) {
      return makeError(
        'DUPLICATE_CATEGORY_NAME',
        `カテゴリー名「${nameResult.data}」は既に使用されています。`
      );
    }
    nextName = nameResult.data;
  }

  if (changes.percentage !== undefined) {
    const percentageResult = validatePercentageValue(changes.percentage);
    if (!percentageResult.success) return percentageResult;
    nextPercentage = percentageResult.data;
  }

  const updated: Category = {
    ...target,
    name: nextName,
    percentage: nextPercentage,
    updatedAt: (options?.now ?? nowIso)(),
  };

  const next = [...categories];
  next[index] = updated;
  return { success: true, data: next };
}

/** カテゴリー削除時、残りカテゴリーへ割合をどう再配分するか。 */
export type RedistributionStrategy = 'proportional' | 'equal' | 'none';

export interface RemoveCategoryOptions {
  /** 再配分方式。省略時は 'proportional'。 */
  redistribution?: RedistributionStrategy;
  now?: () => string;
}

/**
 * カテゴリーを削除する。デフォルトでは削除されるカテゴリーの割合を、
 * 残りのカテゴリーへ現在の割合比率に応じて按分再配分する。
 */
export function removeCategory(
  categories: ReadonlyArray<Category>,
  categoryId: string,
  options?: RemoveCategoryOptions
): Result<Category[]> {
  const target = categories.find((c) => c.id === categoryId);
  if (!target) {
    return makeError('CATEGORY_NOT_FOUND', `カテゴリーID「${categoryId}」が見つかりません。`);
  }

  const remaining = categories.filter((c) => c.id !== categoryId);
  if (remaining.length === 0) {
    // カテゴリー0件のケース: 再配分対象が無いためそのまま空配列を返す。
    return { success: true, data: [] };
  }

  const strategy = options?.redistribution ?? 'proportional';
  const timestamp = (options?.now ?? nowIso)();

  if (strategy === 'none') {
    return {
      success: true,
      data: remaining.map((c) => ({ ...c })),
    };
  }

  const deletedPercentage = target.percentage;
  const remainingTotal = remaining.reduce((acc, c) => acc + c.percentage, 0);

  const redistributed = remaining.map((c) => {
    const share =
      strategy === 'equal' || remainingTotal <= 0
        ? deletedPercentage / remaining.length
        : deletedPercentage * (c.percentage / remainingTotal);
    return roundTo2(c.percentage + share);
  });

  // 丸め誤差(合計が100.00%からわずかにズレる場合)を、割合が最大の
  // カテゴリーに寄せて吸収し、合計を可能な限り100%に近づける。
  const newTotal = redistributed.reduce((acc, v) => acc + v, 0);
  const drift = roundTo2(100 - newTotal);
  if (drift !== 0) {
    let maxIndex = 0;
    for (let i = 1; i < redistributed.length; i += 1) {
      if (redistributed[i]! > redistributed[maxIndex]!) {
        maxIndex = i;
      }
    }
    redistributed[maxIndex] = roundTo2(redistributed[maxIndex]! + drift);
  }

  const data = remaining.map((c, i) => ({
    ...c,
    percentage: redistributed[i]!,
    updatedAt: timestamp,
  }));

  return { success: true, data };
}
