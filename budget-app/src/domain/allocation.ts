/**
 * モジュール(1) 振り分け計算モジュール（設計書 §4.5-2 `domain/allocate.ts` + §4.5-4 `domain/validate.ts`）
 *
 * 手取り給料と割合配列を受け取り、各カテゴリーの金額（円）を返す。
 * 副作用・外部依存を一切持たない純粋関数のみで構成する（NFR-05）。
 *
 * 責務:
 * - 割合合計 100%（10000bp）チェック。違反時は計算を実行せずエラーを返す（EC-01 / EC-02）
 * - 端数処理（最大剰余法）。配分額の合計が手取り額に厳密一致する（EC-03）
 * - 100% への按分正規化（ユーザー承認後に呼ぶ補助関数）
 */

import {
  BP_TOTAL,
  DEFAULT_ROUNDING_POLICY,
  MAX_NET_INCOME_YEN,
  type Bp,
  type DomainError,
  type DomainWarning,
  type Result,
  type RoundingPolicy,
  type Yen,
  createError,
  createWarning,
  err,
  ok,
} from './types.js';
import {
  bpToPercentString,
  distributeByLargestRemainder,
  isSafeInt,
  isValidBp,
  type ShareInput,
} from './money.js';

/**
 * 配分計算の入力 1 件（設計書 §1.7 `RuleItemInput`）。
 * 永続化された `AllocationRuleItem` から必要な項目だけを写したビュー。
 */
export interface RuleItemInput {
  readonly categoryId: string;
  /** 割合（bp）。`0 ≤ ratioBp ≤ 10000`。全件の合計が 10000 でなければ計算しない。 */
  readonly ratioBp: Bp;
  /** 表示順。端数配分のタイブレークにも使う（EC-03）。 */
  readonly sortOrder: number;
  /** 自動調整時の下限（円）。`computeAllocation` は参照しない（次フェーズ `rebalance` 用）。 */
  readonly minAmountYen?: Yen | null;
  /** 自動調整時の上限（円）。`computeAllocation` は参照しない（次フェーズ `rebalance` 用）。 */
  readonly maxAmountYen?: Yen | null;
  /** 生成される明細を初期ロック状態にするか（§2.6 `is_locked_by_default`）。 */
  readonly isLockedByDefault?: boolean;
}

/** 配分結果の明細 1 行（設計書 §1.7 `AllocationLineDraft` + §2.10 の一部）。 */
export interface AllocationLine {
  readonly categoryId: string;
  /** 適用された設定割合（bp）。FR-03 の「設定%」。 */
  readonly ratioBp: Bp;
  /** ルール適用直後の金額（円）。以後不変。 */
  readonly calculatedAmountYen: Yen;
  /** 手動調整後の金額（円）。`computeAllocation` の時点では `calculatedAmountYen` と同値。 */
  readonly adjustedAmountYen: Yen;
  /** 自動調整の対象外か（§2.10 `is_locked`）。 */
  readonly isLocked: boolean;
  /** 表示順。 */
  readonly sortOrder: number;
  /** 端数配分で加算された額（0 または 1 円）。合計一致の根拠を UI 側で説明するための監査値。 */
  readonly roundingDeltaYen: Yen;
}

/** 配分計算の結果全体（設計書 §1.7 `AllocationResult`）。 */
export interface AllocationResult {
  /** 計算基準となった手取り額（円）。 */
  readonly netIncomeYen: Yen;
  /** 明細。`sortOrder` 昇順 →`categoryId` 昇順で並ぶ。 */
  readonly lines: readonly AllocationLine[];
  /** `Σ adjustedAmountYen`。`computeAllocation` の直後は必ず `netIncomeYen` に一致する。 */
  readonly allocatedTotalYen: Yen;
  /** `netIncomeYen − allocatedTotalYen`。`computeAllocation` の直後は必ず 0。 */
  readonly diffYen: Yen;
  /** 端数として 1 円ずつ配った件数。`0 ≤ x < lines.length`。 */
  readonly roundingUnitsDistributed: number;
  /** 適用された端数処理方式。 */
  readonly roundingPolicy: RoundingPolicy;
  /** 値は変えずに利用者へ提示すべき事項（EC-06 など）。 */
  readonly warnings: readonly DomainWarning[];
}

/** `computeAllocation` の任意オプション。 */
export interface ComputeAllocationOptions {
  /**
   * 端数処理方式。既定は `LARGEST_REMAINDER`（設計書 EC-03）。
   * `FLOOR_TO_FIRST` は §2.3 の予約値で v1 では未実装のため、
   * 指定すると `UNSUPPORTED_ROUNDING_POLICY` エラーを返す。
   */
  readonly roundingPolicy?: RoundingPolicy;
}

/** `validateRuleSet` の検証結果。 */
export interface RuleSetValidation {
  /** 配分計算を実行できる状態か。 */
  readonly ok: boolean;
  /** 割合の合計（bp）。 */
  readonly totalBp: Bp;
  /** `totalBp − 10000`。正なら超過（EC-02）、負なら不足（EC-01）、0 なら適正。 */
  readonly diffBp: number;
  /** 検出された全エラー。`ok === true` のとき空配列。 */
  readonly errors: readonly DomainError[];
}

/**
 * 割合配列の合計（bp）を返す。空配列では 0。
 * 設定画面のヘッダに合計値を常時表示する用途（設計書 FR-05）。
 */
export function sumRatioBp(items: readonly RuleItemInput[]): Bp {
  return items.reduce((sum, item) => sum + (isSafeInt(item.ratioBp) ? item.ratioBp : 0), 0);
}

/**
 * 未配分額（円）を返す。割合合計が 100% 未満のとき EC-01 の
 * 「残り 10.00%（¥30,000 未配分）」表示に使う。
 *
 * 合計が 100% を超えている場合は負値（超過額）を返す。
 */
export function computeUnallocatedYen(netIncomeYen: Yen, items: readonly RuleItemInput[]): Yen {
  if (!isNetIncomeValid(netIncomeYen)) return 0;
  const totalBp = sumRatioBp(items);
  const allocatable = Math.floor((netIncomeYen * totalBp) / BP_TOTAL);
  return netIncomeYen - allocatable;
}

/**
 * 保存前バリデーション（設計書 §1.7 `validateRuleSet` / EC-01・EC-02・EC-12・§2.6）
 *
 * 設定画面での「保存」自体はブロックしない設計のため、この関数の結果は
 * 「結果画面へ遷移できるか」の判定に使う。`computeAllocation` は内部で
 * 同じ検証を行うので、UI 側は遷移可否の事前判定だけに使えばよい。
 *
 * 検出する違反:
 * - カテゴリー 0 件（EC-04）
 * - `ratioBp` が整数でない・範囲外
 * - `categoryId` の重複
 * - `minAmountYen > maxAmountYen`（EC-12）
 * - 割合合計 ≠ 10000bp（EC-01 / EC-02）
 *
 * @param items 検証対象の割合配列
 * @returns 合計値と全エラーを含む検証結果。エラーは 1 件目で打ち切らず全件返す。
 */
export function validateRuleSet(items: readonly RuleItemInput[]): RuleSetValidation {
  const errors: DomainError[] = [];
  const totalBp = sumRatioBp(items);
  const diffBp = totalBp - BP_TOTAL;

  if (items.length === 0) {
    errors.push(
      createError(
        'NO_CATEGORIES',
        'カテゴリーが登録されていません。振り分け設定画面でカテゴリーを作成してください。',
      ),
    );
  }

  const seenIds = new Set<string>();
  for (const item of items) {
    if (typeof item.categoryId !== 'string' || item.categoryId.length === 0) {
      errors.push(createError('DUPLICATE_CATEGORY_ID', 'カテゴリー ID が指定されていません。'));
      continue;
    }
    if (seenIds.has(item.categoryId)) {
      errors.push(
        createError('DUPLICATE_CATEGORY_ID', '同じカテゴリーが重複して指定されています。', {
          categoryId: item.categoryId,
        }),
      );
    }
    seenIds.add(item.categoryId);

    if (!isValidBp(item.ratioBp)) {
      errors.push(
        createError('INVALID_RATIO', '割合は 0% 〜 100% の範囲で 0.01% 単位で指定してください。', {
          categoryId: item.categoryId,
          ratioBp: item.ratioBp,
        }),
      );
    }

    const min = item.minAmountYen ?? null;
    const max = item.maxAmountYen ?? null;
    if (min !== null && !isSafeInt(min)) {
      errors.push(
        createError('INVALID_AMOUNT_BOUNDS', '下限金額は整数で指定してください。', {
          categoryId: item.categoryId,
        }),
      );
    }
    if (max !== null && !isSafeInt(max)) {
      errors.push(
        createError('INVALID_AMOUNT_BOUNDS', '上限金額は整数で指定してください。', {
          categoryId: item.categoryId,
        }),
      );
    }
    if (min !== null && max !== null && isSafeInt(min) && isSafeInt(max) && min > max) {
      errors.push(
        createError('INVALID_AMOUNT_BOUNDS', '下限は上限以下にしてください。', {
          categoryId: item.categoryId,
          minAmountYen: min,
          maxAmountYen: max,
        }),
      );
    }
  }

  if (items.length > 0 && totalBp !== BP_TOTAL) {
    errors.push(ratioSumMismatchError(totalBp));
  }

  return { ok: errors.length === 0, totalBp, diffBp, errors };
}

/**
 * モジュール(1) の主関数。手取り給料と割合配列から各カテゴリーの金額（円）を算出する。
 * 設計書 FR-02 / §1.7 `computeAllocation` に対応。
 *
 * **割合合計が 10000bp（100%）でない場合は計算を一切実行せず、
 * `RATIO_SUM_MISMATCH` エラーを返す。**
 *
 * 端数は最大剰余法で決定的に配分するため、`Σ calculatedAmountYen === netIncomeYen`
 * が常に成立する（1 円の欠損・過剰も発生しない）。
 *
 * @param netIncomeYen 手取り給料（円）。`0 ≤ x ≤ 999,999,999` の整数。
 *   小数・負数・上限超過は `INVALID_NET_INCOME` エラー（EC-07 / EC-08）。
 * @param items 割合配列。合計が 10000bp である必要がある。空配列は `NO_CATEGORIES`（EC-04）。
 * @param options 端数処理方式の指定（既定は最大剰余法）。
 * @returns 成功時は明細・合計・警告を含む `AllocationResult`、失敗時は `DomainError`。
 *
 * @example
 * const result = computeAllocation(100_000, [
 *   { categoryId: 'c1', ratioBp: 3334, sortOrder: 0 },
 *   { categoryId: 'c2', ratioBp: 3333, sortOrder: 1 },
 *   { categoryId: 'c3', ratioBp: 3333, sortOrder: 2 },
 * ]);
 * // result.ok === true
 * // 金額: 33,340 / 33,330 / 33,330（合計 100,000）
 */
export function computeAllocation(
  netIncomeYen: Yen,
  items: readonly RuleItemInput[],
  options?: ComputeAllocationOptions,
): Result<AllocationResult, DomainError> {
  const roundingPolicy = options?.roundingPolicy ?? DEFAULT_ROUNDING_POLICY;
  if (roundingPolicy !== 'LARGEST_REMAINDER') {
    return err(
      createError(
        'UNSUPPORTED_ROUNDING_POLICY',
        `端数処理方式 '${roundingPolicy}' は現行バージョンでは利用できません。`,
        { roundingPolicy },
      ),
    );
  }

  if (!isNetIncomeValid(netIncomeYen)) {
    return err(
      createError(
        'INVALID_NET_INCOME',
        `手取り額は 0 〜 ${MAX_NET_INCOME_YEN.toLocaleString('ja-JP')} 円の整数で入力してください。`,
        { netIncomeYen, maxNetIncomeYen: MAX_NET_INCOME_YEN },
      ),
    );
  }

  // 割合合計 100% チェックを含む全事前条件。1 件でも違反すれば計算に進まない。
  const validation = validateRuleSet(items);
  if (!validation.ok) {
    return err(validation.errors[0]!);
  }

  const shareInputs: ShareInput[] = items.map((item) => ({
    id: item.categoryId,
    weight: item.ratioBp,
    sortOrder: item.sortOrder,
  }));
  const shares = distributeByLargestRemainder(netIncomeYen, shareInputs);

  const lines: AllocationLine[] = items
    .map((item, index) => {
      const share = shares[index]!;
      return {
        categoryId: item.categoryId,
        ratioBp: item.ratioBp,
        calculatedAmountYen: share.amount,
        adjustedAmountYen: share.amount,
        isLocked: item.isLockedByDefault ?? false,
        sortOrder: item.sortOrder,
        roundingDeltaYen: share.bonusUnit,
      };
    })
    .sort(compareBySortOrderThenId);

  const allocatedTotalYen = lines.reduce((sum, line) => sum + line.adjustedAmountYen, 0);
  const roundingUnitsDistributed = shares.reduce((count, share) => count + share.bonusUnit, 0);

  const warnings: DomainWarning[] = [];
  if (netIncomeYen === 0) {
    warnings.push(
      createWarning('ZERO_NET_INCOME', '0 円では配分は行われません。', {
        details: { netIncomeYen },
      }),
    );
  } else if (lines.some((line) => line.calculatedAmountYen === 0)) {
    // 例: 手取り 2 円に対しカテゴリー 5 件。合計一致は維持されるが 0 円の行が生じる。
    warnings.push(
      createWarning(
        'CATEGORIES_EXCEED_NET_INCOME',
        '手取り額に対してカテゴリー数が多いため、0 円のカテゴリーがあります。',
        { details: { netIncomeYen, categoryCount: lines.length } },
      ),
    );
  }

  return ok({
    netIncomeYen,
    lines,
    allocatedTotalYen,
    diffYen: netIncomeYen - allocatedTotalYen,
    roundingUnitsDistributed,
    roundingPolicy,
    warnings,
  });
}

/**
 * 割合を合計 10000bp（100%）へ按分正規化する（設計書 EC-01 / EC-02 のワンタップ修正）。
 *
 * `ratioBp × 10000 / totalBp` を最大剰余法で丸めるため、戻り値の合計は
 * 厳密に 10000bp になる。**利用者が正規化を承認した後にのみ呼ぶこと**
 * （設計上、アプリが勝手に 100% へ補完してはならない）。
 *
 * @param items 正規化対象。合計が 0bp のときは比率を決められないため
 *   `CANNOT_NORMALIZE_ZERO_TOTAL` エラーを返す。
 * @returns 入力と同じ順序・同じ付随項目を保ち、`ratioBp` のみ書き換えた新しい配列。
 */
export function normalizeRatios(
  items: readonly RuleItemInput[],
): Result<RuleItemInput[], DomainError> {
  if (items.length === 0) {
    return err(
      createError('NO_CATEGORIES', 'カテゴリーが登録されていないため正規化できません。'),
    );
  }
  for (const item of items) {
    if (!isValidBp(item.ratioBp)) {
      return err(
        createError('INVALID_RATIO', '割合は 0% 〜 100% の範囲で 0.01% 単位で指定してください。', {
          categoryId: item.categoryId,
          ratioBp: item.ratioBp,
        }),
      );
    }
  }
  if (sumRatioBp(items) === 0) {
    return err(
      createError(
        'CANNOT_NORMALIZE_ZERO_TOTAL',
        '割合がすべて 0% のため 100% へ正規化できません。いずれかのカテゴリーに割合を設定してください。',
      ),
    );
  }

  const shares = distributeByLargestRemainder(
    BP_TOTAL,
    items.map((item) => ({
      id: item.categoryId,
      weight: item.ratioBp,
      sortOrder: item.sortOrder,
    })),
  );

  return ok(items.map((item, index) => ({ ...item, ratioBp: shares[index]!.amount })));
}

/** 手取り額が有効な整数値かを判定する（EC-07 / EC-08）。 */
function isNetIncomeValid(netIncomeYen: unknown): netIncomeYen is Yen {
  return isSafeInt(netIncomeYen) && netIncomeYen >= 0 && netIncomeYen <= MAX_NET_INCOME_YEN;
}

/** 割合合計の不一致エラーを、UI が文言を組み立てられる `details` 付きで生成する。 */
function ratioSumMismatchError(totalBp: Bp): DomainError {
  const diffBp = totalBp - BP_TOTAL;
  const message =
    diffBp < 0
      ? `割合の合計が ${bpToPercentString(totalBp)}% です。残り ${bpToPercentString(-diffBp)}% が未配分です。`
      : `割合の合計が ${bpToPercentString(totalBp)}% です。${bpToPercentString(diffBp)}% 超過しています。`;
  return createError('RATIO_SUM_MISMATCH', message, {
    totalBp,
    expectedBp: BP_TOTAL,
    diffBp,
    kind: diffBp < 0 ? 'SHORTAGE' : 'EXCESS',
  });
}

/** 表示順の全順序比較。同一 `sortOrder` でも結果が揺れないよう `categoryId` を第 2 キーにする。 */
function compareBySortOrderThenId(
  a: { readonly sortOrder: number; readonly categoryId: string },
  b: { readonly sortOrder: number; readonly categoryId: string },
): number {
  if (a.sortOrder !== b.sortOrder) return a.sortOrder - b.sortOrder;
  return a.categoryId < b.categoryId ? -1 : a.categoryId > b.categoryId ? 1 : 0;
}
