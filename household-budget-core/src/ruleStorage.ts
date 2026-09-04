/**
 * モジュール(3): ルール永続化モジュール
 *
 * デフォルトルール(カテゴリー名・割合の組み合わせ)の 読み込み/書き込み/削除
 * を行う。永続化方式は `localStorage` (詳細は storageAdapter.ts を参照)。
 *
 * 保存前には振り分け計算モジュールと同じ「割合合計100%チェック」
 * (`validatePercentageSum`) を再利用してバリデーションを行い、
 * 不正な状態のルールが永続化されることを防ぐ。
 */

import { Category, CoreError, DefaultAllocationRule, Result } from './types';
import { validatePercentageSum } from './allocation';
import { StorageAdapter, getDefaultStorageAdapter } from './storageAdapter';

/** 永続化に使用する localStorage キー。 */
export const DEFAULT_RULE_STORAGE_KEY = 'household-budget/default-allocation-rule/v1';

/** 現在のルールスキーマバージョン(将来のマイグレーション用)。 */
export const RULE_SCHEMA_VERSION = 1;

export interface RuleStorageOptions {
  /** 注入するストレージ実装。省略時は環境に応じたデフォルトを利用する。 */
  storage?: StorageAdapter;
  /** 保存キー。省略時は `DEFAULT_RULE_STORAGE_KEY`。 */
  key?: string;
  /** テスト用に現在時刻を注入するためのオプション。 */
  now?: () => string;
}

function makeError(code: CoreError['code'], message: string): Result<never> {
  return { success: false, error: { code, message } };
}

function resolveStorage(options?: RuleStorageOptions): StorageAdapter {
  return options?.storage ?? getDefaultStorageAdapter();
}

function resolveKey(options?: RuleStorageOptions): string {
  return options?.key ?? DEFAULT_RULE_STORAGE_KEY;
}

function isValidStoredShape(value: unknown): value is DefaultAllocationRule {
  if (typeof value !== 'object' || value === null) return false;
  const record = value as Record<string, unknown>;
  return (
    typeof record.version === 'number' &&
    Array.isArray(record.categories) &&
    typeof record.updatedAt === 'string'
  );
}

/**
 * デフォルトルール(カテゴリー配列)を保存する。
 * 割合合計が100%でない場合や、カテゴリーが0件の場合は保存を行わずエラーを返す。
 *
 * @param categories 保存するカテゴリー配列(割合合計は100%である必要がある)。
 */
export function saveDefaultRule(
  categories: ReadonlyArray<Category>,
  options?: RuleStorageOptions
): Result<DefaultAllocationRule> {
  const validation = validatePercentageSum(categories);
  if (!validation.success) {
    return validation;
  }

  const rule: DefaultAllocationRule = {
    version: RULE_SCHEMA_VERSION,
    categories: categories.map((c) => ({ ...c })),
    updatedAt: (options?.now ?? (() => new Date().toISOString()))(),
  };

  try {
    resolveStorage(options).setItem(resolveKey(options), JSON.stringify(rule));
  } catch (err) {
    return makeError(
      'STORAGE_UNAVAILABLE',
      `デフォルトルールの保存に失敗しました: ${(err as Error)?.message ?? String(err)}`
    );
  }

  return { success: true, data: rule };
}

/**
 * 保存済みのデフォルトルールを読み込む。
 * 未保存の場合は成功扱いで `data: null` を返す(呼び出し側でハンドリング可能)。
 */
export function loadDefaultRule(
  options?: RuleStorageOptions
): Result<DefaultAllocationRule | null> {
  let raw: string | null;
  try {
    raw = resolveStorage(options).getItem(resolveKey(options));
  } catch (err) {
    return makeError(
      'STORAGE_UNAVAILABLE',
      `デフォルトルールの読み込みに失敗しました: ${(err as Error)?.message ?? String(err)}`
    );
  }

  if (raw === null) {
    return { success: true, data: null };
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return makeError(
      'INVALID_STORED_DATA',
      '保存されているデフォルトルールのデータが破損しています(JSON解析エラー)。'
    );
  }

  if (!isValidStoredShape(parsed)) {
    return makeError(
      'INVALID_STORED_DATA',
      '保存されているデフォルトルールのデータ形式が不正です。'
    );
  }

  return { success: true, data: parsed };
}

/** 保存済みのデフォルトルールを削除する。未保存でもエラーにはならない。 */
export function deleteDefaultRule(options?: RuleStorageOptions): Result<void> {
  try {
    resolveStorage(options).removeItem(resolveKey(options));
  } catch (err) {
    return makeError(
      'STORAGE_UNAVAILABLE',
      `デフォルトルールの削除に失敗しました: ${(err as Error)?.message ?? String(err)}`
    );
  }
  return { success: true, data: undefined };
}

/** デフォルトルールが保存済みかどうかを返す。 */
export function hasDefaultRule(options?: RuleStorageOptions): Result<boolean> {
  const result = loadDefaultRule(options);
  if (!result.success) return result;
  return { success: true, data: result.data !== null };
}
