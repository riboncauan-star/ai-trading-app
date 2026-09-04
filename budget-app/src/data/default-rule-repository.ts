/**
 * モジュール(3) ルール永続化モジュール（設計書 §4.4 `BudgetRepository` の
 * うち既定ルールに関わる部分 / §2.5 `AllocationRuleSet` / §2.6 `AllocationRuleItem`）
 *
 * デフォルトルール（カテゴリー名・割合）の読み書き・削除を行う。
 * 採用した永続化方式は IndexedDB だが、`StorageDriver` 越しにアクセスするため
 * このクラス自体はストレージ実装に依存しない（テストではインメモリを注入する）。
 *
 * 設計上の要点:
 * - 割合合計が 100% でなくても**保存はブロックしない**（EC-01 / EC-02。下書きとして許可）。
 *   代わりに `isValid` を false で保存し、結果画面への遷移可否は上位が判断する。
 * - 保存のたびに `version` を +1 する（§2.5）。変更検知とスナップショット比較に使う。
 * - 書き込み失敗・容量超過は例外ではなく `STORAGE_WRITE_FAILED` として返す（EC-18）。
 */

import {
  BP_TOTAL,
  RULE_SET_NAME_MAX_LENGTH,
  SCHEMA_VERSION,
  type Bp,
  type DomainError,
  type Result,
  type Yen,
  createError,
  err,
  ok,
} from '../domain/types.js';
import { isSafeInt, isValidBp } from '../domain/money.js';
import { createId } from '../domain/id.js';
import type { Category } from '../domain/categories.js';
import type { RuleItemInput } from '../domain/allocation.js';
import { createDefaultStorageDriver, type StorageDriver } from './storage-driver.js';

/** 永続化キー。単一の既定ルールセットを 1 キーに格納する。 */
export const DEFAULT_RULE_KEY = 'default-rule';

/**
 * 永続化されるルール明細 1 件（設計書 §2.8 `RuleSetSnapshot.items_json` の要素と同形）。
 * カテゴリー名と色を同梱するため、カテゴリーが後に削除されても
 * ルール単体で表示・復元できる。
 */
export interface DefaultRuleItem {
  readonly categoryId: string;
  readonly categoryName: string;
  readonly colorHex: string;
  readonly ratioBp: Bp;
  readonly sortOrder: number;
  readonly minAmountYen: Yen | null;
  readonly maxAmountYen: Yen | null;
}

/** 永続化される既定ルール全体（設計書 §2.5 `AllocationRuleSet` + 明細）。 */
export interface DefaultRule {
  readonly ruleSetId: string;
  /** ルールセット名。1〜30 文字。 */
  readonly name: string;
  /** 保存のたびに +1 される。 */
  readonly version: number;
  /** 明細。`sortOrder` 昇順で保存される。 */
  readonly items: readonly DefaultRuleItem[];
  /** `Σ ratioBp`。非正規化キャッシュ。 */
  readonly totalRatioBp: Bp;
  /** `totalRatioBp === 10000` かつ明細 1 件以上のとき true。配分計算の実行可否。 */
  readonly isValid: boolean;
  /** 永続化スキーマのバージョン（NFR-07）。 */
  readonly schemaVersion: number;
  readonly createdAt: string;
  readonly updatedAt: string;
}

/** `save` の入力。`version` / `totalRatioBp` / `isValid` はリポジトリが算出する。 */
export interface SaveDefaultRuleInput {
  readonly items: readonly DefaultRuleItem[];
  /** ルールセット名。省略時は既存値、初回保存時は `'標準'`。 */
  readonly name?: string;
  /** ルールセット ID を明示指定する場合（インポート時）。省略時は既存値か新規 ULID。 */
  readonly ruleSetId?: string;
}

/** リポジトリの依存注入。テストでは固定時刻・固定 ID を注入する。 */
export interface RepositoryContext {
  readonly now: () => string;
  readonly generateId: () => string;
}

const defaultRepositoryContext: RepositoryContext = {
  now: () => new Date().toISOString(),
  generateId: () => createId(),
};

/**
 * `Category[]`（モジュール(2) の状態）を永続化用のルール明細へ変換する。
 *
 * アーカイブ済みカテゴリーは既定ルールから自動的に除外される（EC-19）。
 * 明細は `sortOrder` 昇順に整列される。
 */
export function toDefaultRuleItems(categories: readonly Category[]): DefaultRuleItem[] {
  return categories
    .filter((category) => !category.isArchived)
    .slice()
    .sort((a, b) => (a.sortOrder !== b.sortOrder ? a.sortOrder - b.sortOrder : a.id < b.id ? -1 : 1))
    .map((category) => ({
      categoryId: category.id,
      categoryName: category.name,
      colorHex: category.colorHex,
      ratioBp: category.ratioBp,
      sortOrder: category.sortOrder,
      minAmountYen: category.minAmountYen,
      maxAmountYen: category.maxAmountYen,
    }));
}

/**
 * 永続化されたルールを配分計算モジュールの入力へ変換する。
 * `computeAllocation(netIncomeYen, toRuleItemInputs(rule))` の形で使う。
 */
export function toRuleItemInputs(rule: DefaultRule): RuleItemInput[] {
  return rule.items.map((item) => ({
    categoryId: item.categoryId,
    ratioBp: item.ratioBp,
    sortOrder: item.sortOrder,
    minAmountYen: item.minAmountYen,
    maxAmountYen: item.maxAmountYen,
  }));
}

/**
 * デフォルトルールの永続化リポジトリ。
 *
 * 単一の既定ルールセットのみを扱う（設計書 §2.5 の `is_default = 1` は全体で 1 行）。
 * 複数プリセット保持（OP-06）が要件化した場合は、キーに ID を含める形へ拡張する。
 *
 * @example
 * const repo = new DefaultRuleRepository();          // 既定は IndexedDB
 * const saved = await repo.save({ items });          // 保存（version が +1 される）
 * const rule = await repo.load();                    // 読み出し（未保存なら null）
 * await repo.delete();                               // 削除
 */
export class DefaultRuleRepository {
  private readonly driver: StorageDriver;
  private readonly context: RepositoryContext;

  /**
   * @param driver 永続化ドライバ。省略時は IndexedDB（利用不能ならインメモリ）。
   * @param context 時刻・ID 生成の注入。省略時は現在時刻と ULID。
   */
  constructor(driver: StorageDriver = createDefaultStorageDriver(), context?: Partial<RepositoryContext>) {
    this.driver = driver;
    this.context = { ...defaultRepositoryContext, ...context };
  }

  /**
   * 既定ルールを読み出す。
   *
   * @returns 保存済みなら `DefaultRule`、未保存なら `null`。
   *   読み出し失敗は `STORAGE_READ_FAILED`、保存データが壊れている場合は
   *   `STORAGE_CORRUPTED`、スキーマが未対応なら `UNSUPPORTED_SCHEMA_VERSION`。
   */
  async load(): Promise<Result<DefaultRule | null, DomainError>> {
    let raw: unknown;
    try {
      raw = await this.driver.get<unknown>(DEFAULT_RULE_KEY);
    } catch (cause) {
      return err(
        createError('STORAGE_READ_FAILED', '保存されたルールを読み込めませんでした。', {
          cause: describeCause(cause),
        }),
      );
    }

    if (raw === null || raw === undefined) return ok(null);
    return parseDefaultRule(raw);
  }

  /**
   * 既定ルールを保存する。
   *
   * 明細の形式（ID・割合の範囲・重複）は検証するが、**割合合計が 100% でなくても
   * 保存は成功する**（EC-01 / EC-02）。その場合 `isValid` が false になる。
   *
   * @returns 成功時は保存後の `DefaultRule`（`version` は +1 済み）。
   *   検証失敗は `INVALID_RATIO` / `DUPLICATE_CATEGORY_ID` / `INVALID_CATEGORY_NAME` など、
   *   書き込み失敗は `STORAGE_WRITE_FAILED`（容量超過を含む。EC-18）。
   */
  async save(input: SaveDefaultRuleInput): Promise<Result<DefaultRule, DomainError>> {
    const validation = validateItems(input.items);
    if (!validation.ok) return validation;

    const nameResult = validateRuleSetName(input.name);
    if (!nameResult.ok) return nameResult;

    const existingResult = await this.load();
    // 既存データが壊れていても保存で上書きできるようにする（復旧経路を塞がない）。
    const existing = existingResult.ok ? existingResult.value : null;

    const timestamp = this.context.now();
    const items = [...input.items]
      .sort((a, b) =>
        a.sortOrder !== b.sortOrder
          ? a.sortOrder - b.sortOrder
          : a.categoryId < b.categoryId
            ? -1
            : 1,
      )
      .map((item) => ({ ...item }));
    const total = items.reduce((sum, item) => sum + item.ratioBp, 0);

    const rule: DefaultRule = {
      ruleSetId: input.ruleSetId ?? existing?.ruleSetId ?? this.context.generateId(),
      name: nameResult.value ?? existing?.name ?? '標準',
      version: (existing?.version ?? 0) + 1,
      items,
      totalRatioBp: total,
      isValid: items.length > 0 && total === BP_TOTAL,
      schemaVersion: SCHEMA_VERSION,
      createdAt: existing?.createdAt ?? timestamp,
      updatedAt: timestamp,
    };

    try {
      await this.driver.put(DEFAULT_RULE_KEY, rule);
    } catch (cause) {
      return err(
        createError(
          'STORAGE_WRITE_FAILED',
          '保存できませんでした。空き容量を確認してください。',
          { cause: describeCause(cause) },
        ),
      );
    }

    return ok(rule);
  }

  /**
   * 既定ルールを削除する。
   *
   * @returns 削除対象が存在した場合 `true`、元々未保存だった場合 `false`。
   *   削除失敗は `STORAGE_WRITE_FAILED`。
   */
  async delete(): Promise<Result<boolean, DomainError>> {
    try {
      return ok(await this.driver.delete(DEFAULT_RULE_KEY));
    } catch (cause) {
      return err(
        createError('STORAGE_WRITE_FAILED', 'ルールを削除できませんでした。', {
          cause: describeCause(cause),
        }),
      );
    }
  }

  /**
   * 既定ルールが保存済みかを返す（初回起動判定に使う。EC-17）。
   */
  async exists(): Promise<Result<boolean, DomainError>> {
    try {
      return ok(await this.driver.has(DEFAULT_RULE_KEY));
    } catch (cause) {
      return err(
        createError('STORAGE_READ_FAILED', 'ルールの存在確認に失敗しました。', {
          cause: describeCause(cause),
        }),
      );
    }
  }
}

/** 保存済みデータを検証しながら `DefaultRule` へ復元する。 */
function parseDefaultRule(raw: unknown): Result<DefaultRule, DomainError> {
  if (typeof raw !== 'object' || raw === null || Array.isArray(raw)) {
    return err(
      createError('STORAGE_CORRUPTED', '保存されたルールの形式が不正です。'),
    );
  }
  const candidate = raw as Partial<DefaultRule>;

  if (!isSafeInt(candidate.schemaVersion)) {
    return err(createError('STORAGE_CORRUPTED', '保存されたルールの形式が不正です。'));
  }
  if (candidate.schemaVersion > SCHEMA_VERSION) {
    return err(
      createError(
        'UNSUPPORTED_SCHEMA_VERSION',
        'このアプリのバージョンでは読み込めないデータ形式です。アプリを更新してください。',
        { schemaVersion: candidate.schemaVersion, supported: SCHEMA_VERSION },
      ),
    );
  }
  if (!Array.isArray(candidate.items) || typeof candidate.ruleSetId !== 'string') {
    return err(createError('STORAGE_CORRUPTED', '保存されたルールの形式が不正です。'));
  }

  const itemsValidation = validateItems(candidate.items as readonly DefaultRuleItem[]);
  if (!itemsValidation.ok) {
    return err(
      createError('STORAGE_CORRUPTED', '保存されたルールの明細が不正です。', {
        reason: itemsValidation.error.code,
      }),
    );
  }

  const items = candidate.items as DefaultRuleItem[];
  const total = items.reduce((sum, item) => sum + item.ratioBp, 0);
  return ok({
    ruleSetId: candidate.ruleSetId,
    name: typeof candidate.name === 'string' ? candidate.name : '標準',
    version: isSafeInt(candidate.version) ? candidate.version : 1,
    items,
    totalRatioBp: total,
    isValid: items.length > 0 && total === BP_TOTAL,
    schemaVersion: candidate.schemaVersion,
    createdAt: typeof candidate.createdAt === 'string' ? candidate.createdAt : '',
    updatedAt: typeof candidate.updatedAt === 'string' ? candidate.updatedAt : '',
  });
}

/** 明細の形式を検証する。割合合計は検証対象に含めない（EC-01 / EC-02）。 */
function validateItems(items: readonly DefaultRuleItem[]): Result<true, DomainError> {
  if (!Array.isArray(items)) {
    return err(createError('STORAGE_CORRUPTED', 'ルール明細が配列ではありません。'));
  }

  const seen = new Set<string>();
  for (const item of items) {
    if (typeof item?.categoryId !== 'string' || item.categoryId.length === 0) {
      return err(
        createError('DUPLICATE_CATEGORY_ID', 'カテゴリー ID が指定されていない明細があります。'),
      );
    }
    if (seen.has(item.categoryId)) {
      return err(
        createError('DUPLICATE_CATEGORY_ID', '同じカテゴリーが重複しています。', {
          categoryId: item.categoryId,
        }),
      );
    }
    seen.add(item.categoryId);

    if (typeof item.categoryName !== 'string' || item.categoryName.trim().length === 0) {
      return err(
        createError('INVALID_CATEGORY_NAME', 'カテゴリー名が設定されていない明細があります。', {
          categoryId: item.categoryId,
        }),
      );
    }
    if (!isValidBp(item.ratioBp)) {
      return err(
        createError('INVALID_RATIO', '割合は 0% 〜 100% の範囲で 0.01% 単位で指定してください。', {
          categoryId: item.categoryId,
          ratioBp: item.ratioBp,
        }),
      );
    }
    if (!isSafeInt(item.sortOrder) || item.sortOrder < 0) {
      return err(
        createError('INVALID_SORT_ORDER', '表示順は 0 以上の整数で指定してください。', {
          categoryId: item.categoryId,
        }),
      );
    }
  }

  return ok(true);
}

/** ルールセット名を検証する。`undefined` は「既存値を維持」を意味する。 */
function validateRuleSetName(name: string | undefined): Result<string | undefined, DomainError> {
  if (name === undefined) return ok(undefined);
  const trimmed = name.trim();
  if (trimmed.length === 0 || [...trimmed].length > RULE_SET_NAME_MAX_LENGTH) {
    return err(
      createError(
        'INVALID_CATEGORY_NAME',
        `ルール名は 1 〜 ${RULE_SET_NAME_MAX_LENGTH} 文字で入力してください。`,
        { name },
      ),
    );
  }
  return ok(trimmed);
}

/** 例外を `details` に載せられる文字列へ変換する。 */
function describeCause(cause: unknown): string {
  if (cause instanceof Error) return `${cause.name}: ${cause.message}`;
  return String(cause);
}
