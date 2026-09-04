/**
 * モジュール(2) カテゴリー CRUD モジュール
 *
 * カテゴリーの追加・編集・削除・一覧取得を行う純粋関数群。
 * すべての変更関数は入力配列を破壊せず、新しい配列を返す（イミュータブル）。
 * 状態そのものは保持しないため、UI 層は「現在のカテゴリー配列」を渡し、
 * 返ってきた配列を次の状態として保持する（Redux の reducer と同じ使い方）。
 *
 * 設計書との対応:
 * - エンティティ定義は §2.4 `Category` と §2.6 `AllocationRuleItem` を合成したビュー。
 *   v1 は既定ルールセットが 1 件だけなので、設定画面が扱う単位（カテゴリー＋割合）を
 *   1 つの型にまとめ、永続化時にルール項目へ写す。
 * - 削除は物理削除ではなく論理削除（アーカイブ）が既定（§2.1 / EC-13）。
 * - 割合合計が 100% でなくても保存はブロックしない。警告を返すだけに留める（EC-01 / EC-02）。
 */

import {
  BP_TOTAL,
  CATEGORY_NAME_MAX_LENGTH,
  type Bp,
  type CategoryKind,
  type DomainError,
  type DomainWarning,
  type Result,
  type Yen,
  createError,
  createWarning,
  err,
  ok,
} from './types.js';
import { bpToPercentString, distributeByLargestRemainder, isSafeInt, isValidBp } from './money.js';
import { createId } from './id.js';

/** カテゴリー（設計書 §2.4 + §2.6 の合成ビュー）。 */
export interface Category {
  /** ULID。 */
  readonly id: string;
  /** カテゴリー名。1〜20 文字。未アーカイブ内で一意（EC-14）。 */
  readonly name: string;
  /** 種別。集計と既定色の決定に使う。 */
  readonly kind: CategoryKind;
  /** 円グラフ・一覧の識別色。`#RRGGBB`。 */
  readonly colorHex: string;
  /** アイコン識別子。未設定時は `kind` の既定アイコンを使う。 */
  readonly iconKey: string | null;
  /** 既定ルールにおける割合（bp）。`0 ≤ x ≤ 10000`。 */
  readonly ratioBp: Bp;
  /** 自動調整時の下限（円）。 */
  readonly minAmountYen: Yen | null;
  /** 自動調整時の上限（円）。 */
  readonly maxAmountYen: Yen | null;
  /** 表示順。未アーカイブ内で連番になるよう維持される。 */
  readonly sortOrder: number;
  /** 論理削除フラグ（EC-13）。 */
  readonly isArchived: boolean;
  /** アーカイブ日時（ISO 8601）。未アーカイブなら null。 */
  readonly archivedAt: string | null;
  readonly createdAt: string;
  readonly updatedAt: string;
}

/** `addCategory` の入力。`id` / `sortOrder` / 各種既定値は省略できる。 */
export interface AddCategoryInput {
  readonly name: string;
  readonly kind?: CategoryKind;
  readonly colorHex?: string;
  readonly iconKey?: string | null;
  /** 割合（bp）。省略時は 0（＝未配分のまま追加）。 */
  readonly ratioBp?: Bp;
  readonly minAmountYen?: Yen | null;
  readonly maxAmountYen?: Yen | null;
  /** 表示順。省略時は未アーカイブの末尾に追加する。 */
  readonly sortOrder?: number;
  /** ID を明示指定する場合（インポートや復元時）。省略時は `MutationContext.generateId`。 */
  readonly id?: string;
}

/** `updateCategory` の入力。指定したフィールドのみ更新する。 */
export interface UpdateCategoryPatch {
  readonly name?: string;
  readonly kind?: CategoryKind;
  readonly colorHex?: string;
  readonly iconKey?: string | null;
  readonly ratioBp?: Bp;
  readonly minAmountYen?: Yen | null;
  readonly maxAmountYen?: Yen | null;
  readonly sortOrder?: number;
}

/**
 * 削除時の割合再配分方式。
 *
 * 設計書 EC-13 の既定は `NONE`（削除された割合は再配分せず未配分として警告する）。
 * `PROPORTIONAL` / `TO_CATEGORY` は EC-01 のワンタップ修正に相当し、
 * 利用者が明示的に選んだ場合にのみ指定する。
 */
export type RatioRedistribution =
  /** 再配分しない。合計が 100% を下回り `RATIO_SUM_NOT_100` 警告が返る（既定）。 */
  | { readonly kind: 'NONE' }
  /** 残存カテゴリーへ現在の割合比で按分し、合計を厳密に 10000bp へ正規化する。 */
  | { readonly kind: 'PROPORTIONAL' }
  /** 削除分の割合を指定カテゴリー 1 件へ全額寄せる（例: 予備費へ充当）。 */
  | { readonly kind: 'TO_CATEGORY'; readonly categoryId: string };

/** `deleteCategory` のオプション。 */
export interface DeleteCategoryOptions {
  /** 割合の再配分方式。既定は `{ kind: 'NONE' }`（EC-13）。 */
  readonly redistribution?: RatioRedistribution;
  /**
   * 配列から物理的に取り除くか。既定は false（アーカイブのみ）。
   * 設計書 §2.1 の通り、物理削除は過去の配分履歴から参照されていない場合のみ許可される。
   * 参照有無をこのモジュールは判定できないため、呼び出し側が確認したうえで true を渡す。
   */
  readonly physicalDelete?: boolean;
}

/** `listCategories` のオプション。 */
export interface ListCategoriesOptions {
  /** アーカイブ済みも含めるか。既定は false。 */
  readonly includeArchived?: boolean;
}

/** 変更系関数の戻り値。更新後の全件と、UI が使う派生情報をまとめて返す。 */
export interface CategoryMutation {
  /** 更新後の全カテゴリー（アーカイブ済みを含む）。 */
  readonly categories: readonly Category[];
  /** 今回の操作で追加・変更された行。差分描画やログ記録に使う。 */
  readonly changed: readonly Category[];
  /** 未アーカイブの割合合計（bp）。10000 でなければ結果画面へ遷移させない。 */
  readonly totalRatioBp: Bp;
  /** 値は変えずに提示すべき事項、および自動調整を行った旨の通知。 */
  readonly warnings: readonly DomainWarning[];
}

/**
 * 時刻と ID の生成を注入するためのコンテキスト。
 * 既定実装は現在時刻と ULID を使うが、テストでは固定値を注入して
 * 変更系関数を完全に決定的な純粋関数として扱える。
 */
export interface MutationContext {
  readonly now: () => string;
  readonly generateId: () => string;
}

/** 既定のコンテキスト（現在時刻・ULID）。 */
export const defaultMutationContext: MutationContext = {
  now: () => new Date().toISOString(),
  generateId: () => createId(),
};

/** `kind` ごとの既定色（設計書 §2.4「kind 別既定」）。 */
const DEFAULT_COLOR_BY_KIND: Readonly<Record<CategoryKind, string>> = {
  LIVING: '#4F86C6',
  SAVING: '#3FA372',
  INVESTMENT: '#7A5AF8',
  LEISURE: '#E8873A',
  RESERVE: '#8A94A6',
  CUSTOM: '#5B6472',
};

const COLOR_HEX_PATTERN = /^#[0-9A-Fa-f]{6}$/;

/**
 * カテゴリー一覧を取得する。
 *
 * 既定では未アーカイブのみを `sortOrder` 昇順（同値なら `id` 昇順）で返す。
 * 元の配列は変更しない。
 *
 * @example
 * const active = listCategories(categories);
 * const all = listCategories(categories, { includeArchived: true });
 */
export function listCategories(
  categories: readonly Category[],
  options?: ListCategoriesOptions,
): Category[] {
  const includeArchived = options?.includeArchived ?? false;
  return categories
    .filter((category) => includeArchived || !category.isArchived)
    .slice()
    .sort(compareBySortOrderThenId);
}

/**
 * ID でカテゴリー 1 件を取得する。存在しなければ `undefined`。
 */
export function findCategory(
  categories: readonly Category[],
  categoryId: string,
): Category | undefined {
  return categories.find((category) => category.id === categoryId);
}

/**
 * カテゴリーを追加する。
 *
 * 割合合計が 100% を超える追加もブロックしない（EC-02。保存は許可し警告のみ）。
 * 名前は前後空白をトリムしてから検証・保存する。
 *
 * @returns 成功時は追加後の全件と警告、失敗時は検証エラー。
 *   `INVALID_CATEGORY_NAME` / `DUPLICATE_CATEGORY_NAME` / `INVALID_COLOR_HEX` /
 *   `INVALID_RATIO` / `INVALID_AMOUNT_BOUNDS` のいずれか。
 */
export function addCategory(
  categories: readonly Category[],
  input: AddCategoryInput,
  context: MutationContext = defaultMutationContext,
): Result<CategoryMutation, DomainError> {
  const nameResult = validateName(input.name);
  if (!nameResult.ok) return nameResult;
  const name = nameResult.value;

  if (findDuplicateName(categories, name, null) !== undefined) {
    return err(
      createError('DUPLICATE_CATEGORY_NAME', '同じ名前のカテゴリーが既にあります。', { name }),
    );
  }

  const kind = input.kind ?? 'CUSTOM';
  const colorHex = input.colorHex ?? DEFAULT_COLOR_BY_KIND[kind];
  if (!COLOR_HEX_PATTERN.test(colorHex)) {
    return err(
      createError('INVALID_COLOR_HEX', '色は #RRGGBB 形式で指定してください。', { colorHex }),
    );
  }

  const ratioBp = input.ratioBp ?? 0;
  if (!isValidBp(ratioBp)) {
    return err(
      createError('INVALID_RATIO', '割合は 0% 〜 100% の範囲で 0.01% 単位で指定してください。', {
        ratioBp,
      }),
    );
  }

  const boundsResult = validateBounds(input.minAmountYen ?? null, input.maxAmountYen ?? null);
  if (!boundsResult.ok) return boundsResult;

  const timestamp = context.now();
  const created: Category = {
    id: input.id ?? context.generateId(),
    name,
    kind,
    colorHex,
    iconKey: input.iconKey ?? null,
    ratioBp,
    minAmountYen: input.minAmountYen ?? null,
    maxAmountYen: input.maxAmountYen ?? null,
    sortOrder: input.sortOrder ?? nextSortOrder(categories),
    isArchived: false,
    archivedAt: null,
    createdAt: timestamp,
    updatedAt: timestamp,
  };

  return ok(buildMutation([...categories, created], [created.id]));
}

/**
 * カテゴリーを編集する（名称・割合・色・表示順・上下限）。
 *
 * アーカイブ済みのカテゴリーも編集自体は許可する（復元時の名称修正などに使う）が、
 * 名前の重複検証は未アーカイブ同士でのみ行う（EC-14）。
 *
 * @param patch 更新したいフィールドのみを含むオブジェクト。未指定のフィールドは現状維持。
 * @returns 成功時は更新後の全件と警告、失敗時は `CATEGORY_NOT_FOUND` などの検証エラー。
 */
export function updateCategory(
  categories: readonly Category[],
  categoryId: string,
  patch: UpdateCategoryPatch,
  context: MutationContext = defaultMutationContext,
): Result<CategoryMutation, DomainError> {
  const target = findCategory(categories, categoryId);
  if (target === undefined) {
    return err(
      createError('CATEGORY_NOT_FOUND', '対象のカテゴリーが見つかりません。', { categoryId }),
    );
  }

  let name = target.name;
  if (patch.name !== undefined) {
    const nameResult = validateName(patch.name);
    if (!nameResult.ok) return nameResult;
    name = nameResult.value;
    if (findDuplicateName(categories, name, categoryId) !== undefined) {
      return err(
        createError('DUPLICATE_CATEGORY_NAME', '同じ名前のカテゴリーが既にあります。', { name }),
      );
    }
  }

  const kind = patch.kind ?? target.kind;
  const colorHex = patch.colorHex ?? target.colorHex;
  if (!COLOR_HEX_PATTERN.test(colorHex)) {
    return err(
      createError('INVALID_COLOR_HEX', '色は #RRGGBB 形式で指定してください。', { colorHex }),
    );
  }

  const ratioBp = patch.ratioBp ?? target.ratioBp;
  if (!isValidBp(ratioBp)) {
    return err(
      createError('INVALID_RATIO', '割合は 0% 〜 100% の範囲で 0.01% 単位で指定してください。', {
        categoryId,
        ratioBp,
      }),
    );
  }

  const minAmountYen = patch.minAmountYen !== undefined ? patch.minAmountYen : target.minAmountYen;
  const maxAmountYen = patch.maxAmountYen !== undefined ? patch.maxAmountYen : target.maxAmountYen;
  const boundsResult = validateBounds(minAmountYen, maxAmountYen);
  if (!boundsResult.ok) return boundsResult;

  const sortOrder = patch.sortOrder ?? target.sortOrder;
  if (!isSafeInt(sortOrder) || sortOrder < 0) {
    return err(
      createError('INVALID_SORT_ORDER', '表示順は 0 以上の整数で指定してください。', { sortOrder }),
    );
  }

  const timestamp = context.now();
  const updated: Category = {
    ...target,
    name,
    kind,
    colorHex,
    iconKey: patch.iconKey !== undefined ? patch.iconKey : target.iconKey,
    ratioBp,
    minAmountYen,
    maxAmountYen,
    sortOrder,
    updatedAt: timestamp,
  };

  const next = categories.map((category) => (category.id === categoryId ? updated : category));
  return ok(buildMutation(next, [categoryId]));
}

/**
 * カテゴリーを削除し、削除された割合を指定方式で再配分する。
 *
 * 既定は論理削除（アーカイブ）で、`ratioBp` は 0 に落として既定ルールから外す（EC-13）。
 * 過去の配分明細は名称・色のスナップショットを持つため、アーカイブ後も履歴表示は壊れない。
 *
 * 再配分方式（`options.redistribution`）:
 * - `NONE`（既定）: 再配分しない。合計が 100% を下回るため `RATIO_SUM_NOT_100` 警告を返す。
 * - `PROPORTIONAL`: 残存カテゴリーへ現在の割合比で按分し、最大剰余法で合計を厳密に 10000bp にする。
 * - `TO_CATEGORY`: 削除分を指定カテゴリー 1 件へ全額加算する。
 *
 * 残った未アーカイブが 1 件だけになった場合、その 1 件の割合を 10000bp に強制する（EC-05）。
 *
 * @returns 成功時は削除後の全件と警告、失敗時は
 *   `CATEGORY_NOT_FOUND` / `CATEGORY_ALREADY_ARCHIVED` / `INVALID_REDISTRIBUTION_TARGET`。
 */
export function deleteCategory(
  categories: readonly Category[],
  categoryId: string,
  options?: DeleteCategoryOptions,
  context: MutationContext = defaultMutationContext,
): Result<CategoryMutation, DomainError> {
  const target = findCategory(categories, categoryId);
  if (target === undefined) {
    return err(
      createError('CATEGORY_NOT_FOUND', '対象のカテゴリーが見つかりません。', { categoryId }),
    );
  }
  if (target.isArchived) {
    return err(
      createError('CATEGORY_ALREADY_ARCHIVED', 'このカテゴリーは既に削除されています。', {
        categoryId,
      }),
    );
  }

  const redistribution = options?.redistribution ?? { kind: 'NONE' };
  const physicalDelete = options?.physicalDelete ?? false;
  const releasedBp = target.ratioBp;

  const survivors = categories.filter(
    (category) => !category.isArchived && category.id !== categoryId,
  );

  if (redistribution.kind === 'TO_CATEGORY') {
    const receiver = survivors.find((category) => category.id === redistribution.categoryId);
    if (receiver === undefined) {
      return err(
        createError(
          'INVALID_REDISTRIBUTION_TARGET',
          '再配分先のカテゴリーが見つかりません。削除対象以外の有効なカテゴリーを指定してください。',
          { categoryId: redistribution.categoryId },
        ),
      );
    }
    if (receiver.ratioBp + releasedBp > BP_TOTAL) {
      return err(
        createError(
          'INVALID_RATIO',
          `再配分すると「${receiver.name}」の割合が 100% を超えます。別の再配分方式を選んでください。`,
          { categoryId: receiver.id, ratioBp: receiver.ratioBp + releasedBp },
        ),
      );
    }
  }

  const timestamp = context.now();
  const warnings: DomainWarning[] = [];
  const changedIds = new Set<string>();

  // 削除対象を論理削除（または物理削除）する。
  let next: Category[];
  if (physicalDelete) {
    next = categories.filter((category) => category.id !== categoryId);
  } else {
    next = categories.map((category) =>
      category.id === categoryId
        ? {
            ...category,
            ratioBp: 0,
            isArchived: true,
            archivedAt: timestamp,
            updatedAt: timestamp,
          }
        : category,
    );
    changedIds.add(categoryId);
    warnings.push(
      createWarning(
        'CATEGORY_ARCHIVED',
        `「${target.name}」を削除しました。過去の履歴には削除前の名称で残ります。`,
        { categoryId, details: { releasedBp } },
      ),
    );
  }

  // 解放された割合を再配分する。
  const redistributed = redistributeRatio(next, categoryId, releasedBp, redistribution, timestamp);
  next = redistributed.categories;
  for (const id of redistributed.changedIds) changedIds.add(id);
  warnings.push(...redistributed.warnings);

  const mutation = buildMutation(next, [...changedIds]);
  return ok({ ...mutation, warnings: [...warnings, ...mutation.warnings] });
}

/**
 * 未アーカイブのカテゴリーを指定された順序に並び替える（設計書 FR-05 の並び替え）。
 *
 * `sortOrder` は 0 から連番で振り直される。表示順は端数配分のタイブレークにも
 * 使われるため（EC-03）、並び替えは配分結果の再現性に影響する。
 *
 * @param orderedIds 並び替え後の順序で並んだ未アーカイブカテゴリーの ID。
 *   現在の未アーカイブ集合と完全に一致していなければ `INVALID_SORT_ORDER` エラー。
 */
export function reorderCategories(
  categories: readonly Category[],
  orderedIds: readonly string[],
  context: MutationContext = defaultMutationContext,
): Result<CategoryMutation, DomainError> {
  const activeIds = new Set(
    categories.filter((category) => !category.isArchived).map((category) => category.id),
  );
  const uniqueOrdered = new Set(orderedIds);
  const matches =
    uniqueOrdered.size === orderedIds.length &&
    orderedIds.length === activeIds.size &&
    orderedIds.every((id) => activeIds.has(id));
  if (!matches) {
    return err(
      createError(
        'INVALID_SORT_ORDER',
        '並び替えの指定が現在のカテゴリー一覧と一致しません。',
        { expected: [...activeIds], received: [...orderedIds] },
      ),
    );
  }

  const timestamp = context.now();
  const orderById = new Map(orderedIds.map((id, index) => [id, index]));
  const next = categories.map((category) => {
    const sortOrder = orderById.get(category.id);
    if (sortOrder === undefined || sortOrder === category.sortOrder) return category;
    return { ...category, sortOrder, updatedAt: timestamp };
  });

  return ok(buildMutation(next, orderedIds));
}

/**
 * 未アーカイブカテゴリーの割合合計（bp）を返す。設定画面のヘッダ表示用。
 */
export function totalRatioBp(categories: readonly Category[]): Bp {
  return categories
    .filter((category) => !category.isArchived)
    .reduce((sum, category) => sum + category.ratioBp, 0);
}

/**
 * 解放された割合を再配分方式に従って残存カテゴリーへ割り当てる。
 * 再配分しない場合も、EC-05（1 件のみなら 100% 強制）はここで適用する。
 */
function redistributeRatio(
  categories: readonly Category[],
  deletedCategoryId: string,
  releasedBp: Bp,
  redistribution: RatioRedistribution,
  timestamp: string,
): {
  categories: Category[];
  changedIds: string[];
  warnings: DomainWarning[];
} {
  const warnings: DomainWarning[] = [];
  const changedIds: string[] = [];
  const survivors = categories.filter(
    (category) => !category.isArchived && category.id !== deletedCategoryId,
  );

  if (survivors.length === 0) {
    return { categories: [...categories], changedIds, warnings };
  }

  const nextRatioById = new Map<string, Bp>();

  if (redistribution.kind === 'PROPORTIONAL' && releasedBp > 0) {
    const survivorTotal = survivors.reduce((sum, category) => sum + category.ratioBp, 0);
    if (survivorTotal > 0) {
      const shares = distributeByLargestRemainder(
        BP_TOTAL,
        survivors.map((category) => ({
          id: category.id,
          weight: category.ratioBp,
          sortOrder: category.sortOrder,
        })),
      );
      for (const share of shares) nextRatioById.set(share.id, share.amount);
    } else {
      // 残存カテゴリーの割合が全て 0% のときは比率が決められないため均等按分する。
      const shares = distributeByLargestRemainder(
        BP_TOTAL,
        survivors.map((category) => ({
          id: category.id,
          weight: 1,
          sortOrder: category.sortOrder,
        })),
      );
      for (const share of shares) nextRatioById.set(share.id, share.amount);
    }
    warnings.push(
      createWarning(
        'RATIO_REDISTRIBUTED',
        `削除した ${bpToPercentString(releasedBp)}% を残りのカテゴリーへ按分しました。`,
        { details: { releasedBp, mode: 'PROPORTIONAL' } },
      ),
    );
  } else if (redistribution.kind === 'TO_CATEGORY' && releasedBp > 0) {
    const receiver = survivors.find((category) => category.id === redistribution.categoryId);
    if (receiver !== undefined) {
      nextRatioById.set(receiver.id, receiver.ratioBp + releasedBp);
      warnings.push(
        createWarning(
          'RATIO_REDISTRIBUTED',
          `削除した ${bpToPercentString(releasedBp)}% を「${receiver.name}」へ加算しました。`,
          {
            categoryId: receiver.id,
            details: { releasedBp, mode: 'TO_CATEGORY' },
          },
        ),
      );
    }
  }

  // EC-05: 未アーカイブが 1 件だけなら 100% 以外になり得ないため強制する。
  if (survivors.length === 1) {
    const only = survivors[0]!;
    const current = nextRatioById.get(only.id) ?? only.ratioBp;
    if (current !== BP_TOTAL) {
      nextRatioById.set(only.id, BP_TOTAL);
      warnings.push(
        createWarning(
          'SINGLE_CATEGORY_RATIO_FORCED',
          `カテゴリーが「${only.name}」のみになったため、割合を 100% に設定しました。`,
          { categoryId: only.id, details: { previousRatioBp: current } },
        ),
      );
    }
  }

  const next = categories.map((category) => {
    const ratioBp = nextRatioById.get(category.id);
    if (ratioBp === undefined || ratioBp === category.ratioBp) return category;
    changedIds.push(category.id);
    return { ...category, ratioBp, updatedAt: timestamp };
  });

  return { categories: next, changedIds, warnings };
}

/** 変更後の状態から `CategoryMutation` を組み立て、割合合計の警告を付与する。 */
function buildMutation(
  categories: readonly Category[],
  changedIds: readonly string[],
): CategoryMutation {
  const total = totalRatioBp(categories);
  const warnings: DomainWarning[] = [];
  const activeCount = categories.filter((category) => !category.isArchived).length;

  if (activeCount > 0 && total !== BP_TOTAL) {
    const diffBp = total - BP_TOTAL;
    warnings.push(
      createWarning(
        'RATIO_SUM_NOT_100',
        diffBp < 0
          ? `割合の合計が ${bpToPercentString(total)}% です。残り ${bpToPercentString(-diffBp)}% が未配分です。`
          : `割合の合計が ${bpToPercentString(total)}% です。${bpToPercentString(diffBp)}% 超過しています。`,
        { details: { totalBp: total, expectedBp: BP_TOTAL, diffBp } },
      ),
    );
  }

  const changedSet = new Set(changedIds);
  return {
    categories: [...categories].sort(compareBySortOrderThenId),
    changed: categories.filter((category) => changedSet.has(category.id)),
    totalRatioBp: total,
    warnings,
  };
}

/** カテゴリー名を検証し、トリム済みの名前を返す（設計書 §2.4 / EC-14）。 */
function validateName(rawName: unknown): Result<string, DomainError> {
  if (typeof rawName !== 'string') {
    return err(createError('INVALID_CATEGORY_NAME', 'カテゴリー名を入力してください。'));
  }
  const name = rawName.trim();
  if (name.length === 0) {
    return err(createError('INVALID_CATEGORY_NAME', 'カテゴリー名を入力してください。'));
  }
  if ([...name].length > CATEGORY_NAME_MAX_LENGTH) {
    return err(
      createError(
        'INVALID_CATEGORY_NAME',
        `カテゴリー名は ${CATEGORY_NAME_MAX_LENGTH} 文字以内で入力してください。`,
        { name, maxLength: CATEGORY_NAME_MAX_LENGTH },
      ),
    );
  }
  return ok(name);
}

/** 上下限金額の整合性を検証する（設計書 EC-12）。 */
function validateBounds(min: Yen | null, max: Yen | null): Result<true, DomainError> {
  if (min !== null && (!isSafeInt(min) || min < 0)) {
    return err(createError('INVALID_AMOUNT_BOUNDS', '下限金額は 0 以上の整数で指定してください。'));
  }
  if (max !== null && (!isSafeInt(max) || max < 0)) {
    return err(createError('INVALID_AMOUNT_BOUNDS', '上限金額は 0 以上の整数で指定してください。'));
  }
  if (min !== null && max !== null && min > max) {
    return err(
      createError('INVALID_AMOUNT_BOUNDS', '下限は上限以下にしてください。', {
        minAmountYen: min,
        maxAmountYen: max,
      }),
    );
  }
  return ok(true);
}

/**
 * 名前の重複を検索する（EC-14）。
 * 前後空白のトリム後、Unicode 正規化（NFKC）と小文字化を経て比較するため、
 * 全角/半角・大文字/小文字の違いは同一名として扱う。
 */
function findDuplicateName(
  categories: readonly Category[],
  name: string,
  excludeId: string | null,
): Category | undefined {
  const normalized = normalizeName(name);
  return categories.find(
    (category) =>
      !category.isArchived &&
      category.id !== excludeId &&
      normalizeName(category.name) === normalized,
  );
}

function normalizeName(name: string): string {
  return name.trim().normalize('NFKC').toLowerCase();
}

/** 未アーカイブの末尾に追加するための `sortOrder` を返す。 */
function nextSortOrder(categories: readonly Category[]): number {
  const active = categories.filter((category) => !category.isArchived);
  if (active.length === 0) return 0;
  return Math.max(...active.map((category) => category.sortOrder)) + 1;
}

function compareBySortOrderThenId(a: Category, b: Category): number {
  if (a.sortOrder !== b.sortOrder) return a.sortOrder - b.sortOrder;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}
