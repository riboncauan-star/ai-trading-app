/**
 * ============================================================================
 * Module 3: ルール永続化モジュール (Default Rule Persistence Module)
 * ============================================================================
 * デフォルトルール(カテゴリー名・割合の組み合わせ)を読み書き・削除する。
 * 「デフォルトルール」とは、ユーザーがよく使う配分設定(例: 生活費50%・
 * 貯蓄30%・娯楽費20%)をテンプレートとして保存し、次回以降の給料入力時に
 * 再利用できるようにするためのものである(Module2のカテゴリー実体とは
 * 独立した、軽量な永続化専用データ構造)。
 *
 * 【暫定仕様(ASSUMPTION) - 詳細は src/types.ts, storage/ruleStorageAdapter.ts 冒頭コメントを参照】
 * - 採用永続化方式: localStorage (`RuleStorageAdapter` 経由)。
 * - 保存時、割合合計が100%(許容誤差1e-6)であることを検証する
 *   (Module1と同一の検証ロジックを共有し、不正な状態を保存させない)。
 * - 保存対象が0件の場合は明確なエラーとする(意図的に空にする場合は
 *   `clearDefaultRules` を使用することを想定しているため)。
 */

import type { DefaultAllocationRule } from "./types.js";
import {
  ValidationError,
  assertPercentageSumIsHundred,
  isValidPercentageValue,
} from "./validation.js";
import {
  createLocalStorageAdapter,
  type RuleStorageAdapter,
} from "./storage/ruleStorageAdapter.js";

/** localStorage 等に保存する際のキー。バージョン番号を含め、将来のスキーマ変更に備える。 */
export const DEFAULT_RULES_STORAGE_KEY =
  "household-budget/default-allocation-rules/v1";

/** 保存/読み込みしようとしたデータの形式が不正な場合に投げられるエラー。 */
export class InvalidDefaultRuleError extends ValidationError {
  constructor(message: string) {
    super(message);
    this.name = "InvalidDefaultRuleError";
  }
}

/** 永続化ストア内のデータが破損している(パース不能・スキーマ不一致)場合に投げられるエラー。 */
export class CorruptedRuleStorageError extends ValidationError {
  constructor(message: string) {
    super(message);
    this.name = "CorruptedRuleStorageError";
  }
}

/**
 * デフォルトの `RuleStorageAdapter` を取得する。
 * 呼び出し時点で遅延生成するため、モジュール読み込み時に
 * localStorage が存在しない環境(Node.js等)でエラーにならない。
 */
function resolveAdapter(adapter?: RuleStorageAdapter): RuleStorageAdapter {
  return adapter ?? createLocalStorageAdapter();
}

function isPlainRuleShape(value: unknown): value is {
  categoryName: unknown;
  percentage: unknown;
} {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** 保存前に、渡されたルール配列がスキーマとして正しいかを検証する。 */
function assertValidRuleShape(rules: readonly DefaultAllocationRule[]): void {
  if (rules.length === 0) {
    throw new InvalidDefaultRuleError(
      "保存するルールが0件です。デフォルトルールを削除する場合は clearDefaultRules() を使用してください。"
    );
  }

  rules.forEach((rule, index) => {
    if (
      typeof rule.categoryName !== "string" ||
      rule.categoryName.trim().length === 0
    ) {
      throw new InvalidDefaultRuleError(
        `ルール[${index}] の categoryName は空でない文字列である必要があります。`
      );
    }
    if (!isValidPercentageValue(rule.percentage)) {
      throw new InvalidDefaultRuleError(
        `ルール[${index}] (${rule.categoryName}) の percentage は0以上100以下の有限数である必要があります。入力値: ${String(rule.percentage)}`
      );
    }
  });

  assertPercentageSumIsHundred(rules.map((r) => r.percentage));
}

/**
 * デフォルトルール(カテゴリー名・割合の配列)を保存する。
 * 割合合計が100%でない場合、またはルールが0件の場合はエラーを投げ、保存しない。
 *
 * @param rules 保存するデフォルトルールの配列。割合合計は100%である必要がある。
 * @param adapter 使用するストレージアダプタ。省略時は localStorage を使用する。
 *
 * @throws {InvalidDefaultRuleError} rules が0件、または各要素の形式が不正な場合。
 * @throws {PercentageSumError} 割合合計が100%でない場合。
 * @throws {StorageUnavailableError} adapter省略時に localStorage が利用できない場合。
 *
 * @example
 * ```ts
 * saveDefaultRules([
 *   { categoryName: "生活費", percentage: 50 },
 *   { categoryName: "貯蓄",   percentage: 30 },
 *   { categoryName: "娯楽費", percentage: 20 },
 * ]);
 * ```
 */
export function saveDefaultRules(
  rules: readonly DefaultAllocationRule[],
  adapter?: RuleStorageAdapter
): void {
  assertValidRuleShape(rules);

  const storage = resolveAdapter(adapter);
  const serialized = JSON.stringify(
    rules.map((r) => ({
      categoryName: r.categoryName,
      percentage: r.percentage,
    }))
  );
  storage.setItem(DEFAULT_RULES_STORAGE_KEY, serialized);
}

/**
 * 保存済みのデフォルトルールを読み込む。
 * 何も保存されていない場合は空配列を返す(エラーにはしない)。
 *
 * @param adapter 使用するストレージアダプタ。省略時は localStorage を使用する。
 * @returns 保存されているデフォルトルールの配列。未保存時は `[]`。
 *
 * @throws {CorruptedRuleStorageError} 保存データがJSONとして解釈できない、
 *   またはスキーマに一致しない場合。
 * @throws {StorageUnavailableError} adapter省略時に localStorage が利用できない場合。
 *
 * @example
 * ```ts
 * const rules = loadDefaultRules();
 * if (rules.length === 0) {
 *   // 未設定 → UI側で初期設定を促す
 * }
 * ```
 */
export function loadDefaultRules(
  adapter?: RuleStorageAdapter
): DefaultAllocationRule[] {
  const storage = resolveAdapter(adapter);
  const raw = storage.getItem(DEFAULT_RULES_STORAGE_KEY);

  if (raw === null) {
    return [];
  }

  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new CorruptedRuleStorageError(
      "保存されているデフォルトルールのデータが破損しています(JSON解析エラー)。"
    );
  }

  if (!Array.isArray(parsed)) {
    throw new CorruptedRuleStorageError(
      "保存されているデフォルトルールのデータ形式が不正です(配列ではありません)。"
    );
  }

  return parsed.map((item, index) => {
    if (
      !isPlainRuleShape(item) ||
      typeof item.categoryName !== "string" ||
      typeof item.percentage !== "number"
    ) {
      throw new CorruptedRuleStorageError(
        `保存されているデフォルトルール[${index}]の形式が不正です。`
      );
    }
    return {
      categoryName: item.categoryName,
      percentage: item.percentage,
    };
  });
}

/**
 * 保存済みのデフォルトルールを削除する。
 * 何も保存されていない状態で呼び出してもエラーにはならない(冪等)。
 *
 * @param adapter 使用するストレージアダプタ。省略時は localStorage を使用する。
 *
 * @throws {StorageUnavailableError} adapter省略時に localStorage が利用できない場合。
 *
 * @example
 * ```ts
 * clearDefaultRules();
 * ```
 */
export function clearDefaultRules(adapter?: RuleStorageAdapter): void {
  const storage = resolveAdapter(adapter);
  storage.removeItem(DEFAULT_RULES_STORAGE_KEY);
}
