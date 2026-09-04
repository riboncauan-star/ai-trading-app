/**
 * コアロジック層の公開エントリポイント。
 * 次フェーズの UI 実装はこのファイルからのみ import すればよい。
 *
 * 構成:
 * - モジュール(1) 振り分け計算: `computeAllocation` / `validateRuleSet` / `normalizeRatios`
 * - モジュール(2) カテゴリー CRUD: `listCategories` / `addCategory` / `updateCategory` / `deleteCategory`
 * - モジュール(3) ルール永続化: `DefaultRuleRepository`
 */

// --- 共通型 ---
export {
  BP_TOTAL,
  CATEGORY_NAME_MAX_LENGTH,
  DEFAULT_ROUNDING_POLICY,
  MAX_NET_INCOME_YEN,
  RULE_SET_NAME_MAX_LENGTH,
  SCHEMA_VERSION,
  createError,
  createWarning,
  err,
  ok,
  type AdjustmentMode,
  type Bp,
  type CategoryKind,
  type DomainError,
  type DomainWarning,
  type ErrorCode,
  type Result,
  type RoundingPolicy,
  type WarningCode,
  type Yen,
} from './domain/types.js';

// --- 金額・割合ユーティリティ ---
export {
  bpToPercentString,
  distributeByLargestRemainder,
  formatYen,
  isNonNegativeInt,
  isSafeInt,
  isValidBp,
  percentToBp,
  type Share,
  type ShareInput,
} from './domain/money.js';

export { createId } from './domain/id.js';

// --- モジュール(1) 振り分け計算 ---
export {
  computeAllocation,
  computeUnallocatedYen,
  normalizeRatios,
  sumRatioBp,
  validateRuleSet,
  type AllocationLine,
  type AllocationResult,
  type ComputeAllocationOptions,
  type RuleItemInput,
  type RuleSetValidation,
} from './domain/allocation.js';

// --- モジュール(2) カテゴリー CRUD ---
export {
  addCategory,
  defaultMutationContext,
  deleteCategory,
  findCategory,
  listCategories,
  reorderCategories,
  totalRatioBp,
  updateCategory,
  type AddCategoryInput,
  type Category,
  type CategoryMutation,
  type DeleteCategoryOptions,
  type ListCategoriesOptions,
  type MutationContext,
  type RatioRedistribution,
  type UpdateCategoryPatch,
} from './domain/categories.js';

// --- モジュール(3) ルール永続化 ---
export {
  DEFAULT_RULE_KEY,
  DefaultRuleRepository,
  toDefaultRuleItems,
  toRuleItemInputs,
  type DefaultRule,
  type DefaultRuleItem,
  type RepositoryContext,
  type SaveDefaultRuleInput,
} from './data/default-rule-repository.js';

export {
  DB_NAME,
  DB_VERSION,
  IndexedDbStorageDriver,
  MemoryStorageDriver,
  STORE_NAME,
  createDefaultStorageDriver,
  type StorageDriver,
} from './data/storage-driver.js';
