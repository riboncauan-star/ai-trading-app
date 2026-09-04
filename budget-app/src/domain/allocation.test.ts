/**
 * モジュール(1) 振り分け計算モジュールの単体テスト
 *
 * 網羅する観点:
 * - 正常系（設計書 FR-02 の受入基準を含む）
 * - 割合合計 100% 制約違反（不足・超過の両方）
 * - 端数処理（最大剰余法・合計一致・決定性・タイブレーク）
 * - カテゴリー 0 件
 * - 手取り額の境界値（0 円・上限・上限超過・負数・小数）
 */

import { describe, expect, it } from 'vitest';
import {
  computeAllocation,
  computeUnallocatedYen,
  normalizeRatios,
  sumRatioBp,
  validateRuleSet,
  type RuleItemInput,
} from './allocation.js';
import { BP_TOTAL, MAX_NET_INCOME_YEN } from './types.js';

/** テスト用の割合配列を組み立てる。`sortOrder` は指定順に 0 から振る。 */
function items(...ratios: readonly (readonly [string, number])[]): RuleItemInput[] {
  return ratios.map(([categoryId, ratioBp], index) => ({
    categoryId,
    ratioBp,
    sortOrder: index,
  }));
}

/** 設計書 EC-17 のおすすめ配分（生活費 50 / 貯金 20 / 投資 15 / 娯楽 10 / 予備 5）。 */
const RECOMMENDED = items(
  ['living', 5000],
  ['saving', 2000],
  ['investment', 1500],
  ['leisure', 1000],
  ['reserve', 500],
);

/** 明細を `categoryId -> 金額` のマップに変換する。 */
function amountsById(lines: readonly { categoryId: string; calculatedAmountYen: number }[]) {
  return Object.fromEntries(lines.map((line) => [line.categoryId, line.calculatedAmountYen]));
}

describe('computeAllocation - 正常系', () => {
  it('割り切れる割合では設定どおりの金額を返し、合計が手取りに一致する', () => {
    const result = computeAllocation(300_000, RECOMMENDED);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(amountsById(result.value.lines)).toEqual({
      living: 150_000,
      saving: 60_000,
      investment: 45_000,
      leisure: 30_000,
      reserve: 15_000,
    });
    expect(result.value.allocatedTotalYen).toBe(300_000);
    expect(result.value.diffYen).toBe(0);
    expect(result.value.roundingUnitsDistributed).toBe(0);
    expect(result.value.warnings).toEqual([]);
  });

  it('設計書 FR-02 の受入基準（100,000 円 / 3334・3333・3333bp）を満たす', () => {
    const result = computeAllocation(100_000, items(['a', 3334], ['b', 3333], ['c', 3333]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(amountsById(result.value.lines)).toEqual({ a: 33_340, b: 33_330, c: 33_330 });
    expect(result.value.allocatedTotalYen).toBe(100_000);
  });

  it('adjustedAmountYen は calculatedAmountYen と同値で初期化される', () => {
    const result = computeAllocation(123_456, RECOMMENDED);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    for (const line of result.value.lines) {
      expect(line.adjustedAmountYen).toBe(line.calculatedAmountYen);
    }
  });

  it('明細は sortOrder 昇順で返る（入力順が逆でも整列される）', () => {
    const result = computeAllocation(100_000, [
      { categoryId: 'third', ratioBp: 2000, sortOrder: 2 },
      { categoryId: 'first', ratioBp: 5000, sortOrder: 0 },
      { categoryId: 'second', ratioBp: 3000, sortOrder: 1 },
    ]);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.lines.map((line) => line.categoryId)).toEqual([
      'first',
      'second',
      'third',
    ]);
  });

  it('isLockedByDefault が明細の isLocked に引き継がれる', () => {
    const result = computeAllocation(100_000, [
      { categoryId: 'a', ratioBp: 5000, sortOrder: 0, isLockedByDefault: true },
      { categoryId: 'b', ratioBp: 5000, sortOrder: 1 },
    ]);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.lines.map((line) => line.isLocked)).toEqual([true, false]);
  });

  it('カテゴリー 1 件で 100% のとき全額が配分される', () => {
    const result = computeAllocation(250_000, items(['only', BP_TOTAL]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.lines[0]?.calculatedAmountYen).toBe(250_000);
  });

  it('割合 0% のカテゴリーは 0 円で明細に残る', () => {
    const result = computeAllocation(100_000, items(['a', BP_TOTAL], ['zero', 0]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(amountsById(result.value.lines)).toEqual({ a: 100_000, zero: 0 });
  });
});

describe('computeAllocation - 割合合計 100% 制約違反', () => {
  it('合計が 100% 未満のとき計算せず RATIO_SUM_MISMATCH を返す', () => {
    const result = computeAllocation(300_000, items(['a', 5000], ['b', 4000]));

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('RATIO_SUM_MISMATCH');
    expect(result.error.details).toMatchObject({
      totalBp: 9000,
      expectedBp: BP_TOTAL,
      diffBp: -1000,
      kind: 'SHORTAGE',
    });
    expect(result.error.message).toContain('90%');
  });

  it('合計が 100% 超過のとき計算せず RATIO_SUM_MISMATCH を返す', () => {
    const result = computeAllocation(300_000, items(['a', 6000], ['b', 5000]));

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('RATIO_SUM_MISMATCH');
    expect(result.error.details).toMatchObject({ totalBp: 11_000, diffBp: 1000, kind: 'EXCESS' });
    expect(result.error.message).toContain('10%');
  });

  it('1bp（0.01%）の不足でも計算を実行しない', () => {
    const result = computeAllocation(300_000, items(['a', 5000], ['b', 4999]));

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('RATIO_SUM_MISMATCH');
    expect(result.error.details).toMatchObject({ diffBp: -1 });
  });

  it('割合が範囲外（負数・10000 超・小数）のとき INVALID_RATIO を返す', () => {
    for (const badRatio of [-1, BP_TOTAL + 1, 3333.5]) {
      const result = computeAllocation(
        100_000,
        items(['a', badRatio], ['b', BP_TOTAL - Math.trunc(badRatio)]),
      );
      expect(result.ok).toBe(false);
      if (result.ok) continue;
      expect(result.error.code).toBe('INVALID_RATIO');
    }
  });

  it('カテゴリー ID が重複しているとき DUPLICATE_CATEGORY_ID を返す', () => {
    const result = computeAllocation(100_000, items(['dup', 5000], ['dup', 5000]));

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('DUPLICATE_CATEGORY_ID');
  });

  it('下限が上限を超えているとき INVALID_AMOUNT_BOUNDS を返す（EC-12）', () => {
    const result = computeAllocation(100_000, [
      { categoryId: 'a', ratioBp: BP_TOTAL, sortOrder: 0, minAmountYen: 5000, maxAmountYen: 1000 },
    ]);

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_AMOUNT_BOUNDS');
  });
});

describe('computeAllocation - カテゴリー 0 件', () => {
  it('空配列では NO_CATEGORIES を返し、計算を実行しない（EC-04）', () => {
    const result = computeAllocation(300_000, []);

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('NO_CATEGORIES');
    expect(result.error.message).toContain('カテゴリー');
  });

  it('カテゴリー 0 件かつ手取り 0 円でも NO_CATEGORIES を優先して返す', () => {
    const result = computeAllocation(0, []);

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('NO_CATEGORIES');
  });

  it('割合合計違反より先にカテゴリー 0 件が報告される', () => {
    const validation = validateRuleSet([]);

    expect(validation.ok).toBe(false);
    expect(validation.errors[0]?.code).toBe('NO_CATEGORIES');
    expect(validation.totalBp).toBe(0);
  });
});

describe('computeAllocation - 端数処理（最大剰余法）', () => {
  it('割り切れない場合も合計が手取りに厳密一致する', () => {
    const result = computeAllocation(10, items(['a', 3333], ['b', 3333], ['c', 3334]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    // 基本額は 3/3/3、剰余最大の c に 1 円が加算される。
    expect(amountsById(result.value.lines)).toEqual({ a: 3, b: 3, c: 4 });
    expect(result.value.allocatedTotalYen).toBe(10);
    expect(result.value.diffYen).toBe(0);
    expect(result.value.roundingUnitsDistributed).toBe(1);
  });

  it('剰余が同値のときは sortOrder 昇順でタイブレークする', () => {
    const result = computeAllocation(11, items(['a', 3333], ['b', 3333], ['c', 3334]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    // 不足 2 円。剰余降順で c（6674）→ a と b は同値 6663 なので sortOrder の小さい a。
    expect(amountsById(result.value.lines)).toEqual({ a: 4, b: 3, c: 4 });
    expect(result.value.allocatedTotalYen).toBe(11);
    expect(result.value.roundingUnitsDistributed).toBe(2);
  });

  it('端数が加算された行に roundingDeltaYen = 1 が立つ', () => {
    const result = computeAllocation(10, items(['a', 3333], ['b', 3333], ['c', 3334]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const deltas = Object.fromEntries(
      result.value.lines.map((line) => [line.categoryId, line.roundingDeltaYen]),
    );
    expect(deltas).toEqual({ a: 0, b: 0, c: 1 });
  });

  it('同一入力に対して常に同一結果を返す（決定的）', () => {
    const input = items(['a', 3333], ['b', 3333], ['c', 3334]);
    const first = computeAllocation(253_678, input);
    const second = computeAllocation(253_678, input);

    expect(first).toEqual(second);
  });

  it('入力順が変わっても配分金額は変わらない（順序非依存）', () => {
    const forward = computeAllocation(253_678, [
      { categoryId: 'a', ratioBp: 3333, sortOrder: 0 },
      { categoryId: 'b', ratioBp: 3333, sortOrder: 1 },
      { categoryId: 'c', ratioBp: 3334, sortOrder: 2 },
    ]);
    const reversed = computeAllocation(253_678, [
      { categoryId: 'c', ratioBp: 3334, sortOrder: 2 },
      { categoryId: 'b', ratioBp: 3333, sortOrder: 1 },
      { categoryId: 'a', ratioBp: 3333, sortOrder: 0 },
    ]);

    expect(forward.ok && reversed.ok).toBe(true);
    if (!forward.ok || !reversed.ok) return;
    expect(amountsById(forward.value.lines)).toEqual(amountsById(reversed.value.lines));
  });

  it('端数配分は最大でも「カテゴリー数 − 1」円に収まる', () => {
    const input = items(['a', 3333], ['b', 3333], ['c', 3334]);
    for (let net = 0; net <= 200; net += 1) {
      const result = computeAllocation(net, input);
      expect(result.ok).toBe(true);
      if (!result.ok) return;
      expect(result.value.allocatedTotalYen).toBe(net);
      expect(result.value.roundingUnitsDistributed).toBeLessThan(input.length);
    }
  });

  it('カテゴリー 50 件・不規則な割合でも合計が一致する', () => {
    // 50 件の合計をちょうど 10000bp にする（199bp × 49 + 端数）。
    const ratios: [string, number][] = [];
    let remaining = BP_TOTAL;
    for (let i = 0; i < 49; i += 1) {
      ratios.push([`c${String(i).padStart(2, '0')}`, 199]);
      remaining -= 199;
    }
    ratios.push(['c49', remaining]);
    const input = items(...ratios);
    expect(sumRatioBp(input)).toBe(BP_TOTAL);

    for (const net of [1, 7, 999, 123_457, MAX_NET_INCOME_YEN]) {
      const result = computeAllocation(net, input);
      expect(result.ok).toBe(true);
      if (!result.ok) return;
      expect(result.value.allocatedTotalYen).toBe(net);
      expect(result.value.lines).toHaveLength(50);
    }
  });

  it('手取り上限（999,999,999 円）でも float 誤差なく合計が一致する', () => {
    const result = computeAllocation(
      MAX_NET_INCOME_YEN,
      items(['a', 3333], ['b', 3333], ['c', 3334]),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.allocatedTotalYen).toBe(MAX_NET_INCOME_YEN);
    for (const line of result.value.lines) {
      expect(Number.isSafeInteger(line.calculatedAmountYen)).toBe(true);
    }
  });

  it('カテゴリー数が手取り額（円）を超える場合、0 円の行が出るが合計は一致する', () => {
    const result = computeAllocation(2, items(['a', 2000], ['b', 2000], ['c', 2000], ['d', 2000], ['e', 2000]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.allocatedTotalYen).toBe(2);
    expect(result.value.lines.filter((line) => line.calculatedAmountYen === 0)).toHaveLength(3);
    expect(result.value.warnings.map((warning) => warning.code)).toContain(
      'CATEGORIES_EXCEED_NET_INCOME',
    );
  });

  it('予約値 FLOOR_TO_FIRST を指定すると UNSUPPORTED_ROUNDING_POLICY を返す', () => {
    const result = computeAllocation(100_000, RECOMMENDED, { roundingPolicy: 'FLOOR_TO_FIRST' });

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('UNSUPPORTED_ROUNDING_POLICY');
  });
});

describe('computeAllocation - 手取り額の境界値', () => {
  it('手取り 0 円では全カテゴリー 0 円になり、情報警告を返す（EC-06）', () => {
    const result = computeAllocation(0, RECOMMENDED);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.lines.every((line) => line.calculatedAmountYen === 0)).toBe(true);
    expect(result.value.allocatedTotalYen).toBe(0);
    expect(result.value.warnings.map((warning) => warning.code)).toEqual(['ZERO_NET_INCOME']);
  });

  it('手取り 1 円は割合最大のカテゴリーへ配分される', () => {
    const result = computeAllocation(1, RECOMMENDED);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(amountsById(result.value.lines).living).toBe(1);
    expect(result.value.allocatedTotalYen).toBe(1);
  });

  it('負数・小数・非数値・上限超過は INVALID_NET_INCOME を返す（EC-07 / EC-08）', () => {
    const invalidInputs = [-1, 0.5, 300_000.01, Number.NaN, Number.POSITIVE_INFINITY, MAX_NET_INCOME_YEN + 1];

    for (const netIncomeYen of invalidInputs) {
      const result = computeAllocation(netIncomeYen, RECOMMENDED);
      expect(result.ok).toBe(false);
      if (result.ok) continue;
      expect(result.error.code).toBe('INVALID_NET_INCOME');
    }
  });

  it('手取り額が無効なときは割合検証より先にエラーを返す', () => {
    const result = computeAllocation(-1, []);

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_NET_INCOME');
  });
});

describe('validateRuleSet', () => {
  it('合計 100% の正常なルールでは ok = true', () => {
    const validation = validateRuleSet(RECOMMENDED);

    expect(validation.ok).toBe(true);
    expect(validation.totalBp).toBe(BP_TOTAL);
    expect(validation.diffBp).toBe(0);
    expect(validation.errors).toEqual([]);
  });

  it('不足時は diffBp が負、超過時は正になる', () => {
    expect(validateRuleSet(items(['a', 9000])).diffBp).toBe(-1000);
    expect(validateRuleSet(items(['a', 10_000], ['b', 500])).diffBp).toBe(500);
  });

  it('複数の違反をすべて報告する（1 件目で打ち切らない）', () => {
    const validation = validateRuleSet([
      { categoryId: 'a', ratioBp: -5, sortOrder: 0 },
      { categoryId: 'a', ratioBp: 5000, sortOrder: 1 },
    ]);

    const codes = validation.errors.map((error) => error.code);
    expect(codes).toContain('INVALID_RATIO');
    expect(codes).toContain('DUPLICATE_CATEGORY_ID');
    expect(codes).toContain('RATIO_SUM_MISMATCH');
  });
});

describe('computeUnallocatedYen', () => {
  it('合計 90% のとき残り 10% 相当の未配分額を返す（EC-01 の表示用）', () => {
    expect(computeUnallocatedYen(300_000, items(['a', 5000], ['b', 4000]))).toBe(30_000);
  });

  it('合計 100% のとき 0 を返す', () => {
    expect(computeUnallocatedYen(300_000, RECOMMENDED)).toBe(0);
  });

  it('合計が 100% を超えるとき負値（超過額）を返す', () => {
    expect(computeUnallocatedYen(300_000, items(['a', 6000], ['b', 5000]))).toBe(-30_000);
  });

  it('カテゴリー 0 件では手取り全額が未配分になる（EC-04 の表示用）', () => {
    expect(computeUnallocatedYen(300_000, [])).toBe(300_000);
  });
});

describe('normalizeRatios', () => {
  it('合計 90% を厳密に 100% へ按分する', () => {
    const result = normalizeRatios(items(['a', 4500], ['b', 4500]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.map((item) => item.ratioBp)).toEqual([5000, 5000]);
    expect(sumRatioBp(result.value)).toBe(BP_TOTAL);
  });

  it('按分で端数が出る場合も合計は厳密に 10000bp になる', () => {
    const result = normalizeRatios(items(['a', 3000], ['b', 3000], ['c', 3000]));

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    // 10000 × 3000 / 9000 = 3333.33... → 剰余同値なので sortOrder 昇順で a に +1。
    expect(result.value.map((item) => item.ratioBp)).toEqual([3334, 3333, 3333]);
    expect(sumRatioBp(result.value)).toBe(BP_TOTAL);
  });

  it('正規化後の割合は配分計算をそのまま通せる', () => {
    const normalized = normalizeRatios(items(['a', 6000], ['b', 5000]));
    expect(normalized.ok).toBe(true);
    if (!normalized.ok) return;

    const allocation = computeAllocation(300_000, normalized.value);
    expect(allocation.ok).toBe(true);
    if (!allocation.ok) return;
    expect(allocation.value.allocatedTotalYen).toBe(300_000);
  });

  it('ratioBp 以外のフィールドは保持される', () => {
    const result = normalizeRatios([
      { categoryId: 'a', ratioBp: 4000, sortOrder: 3, minAmountYen: 1000, maxAmountYen: 9000 },
    ]);

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value[0]).toEqual({
      categoryId: 'a',
      ratioBp: BP_TOTAL,
      sortOrder: 3,
      minAmountYen: 1000,
      maxAmountYen: 9000,
    });
  });

  it('カテゴリー 0 件では NO_CATEGORIES を返す', () => {
    const result = normalizeRatios([]);

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('NO_CATEGORIES');
  });

  it('全カテゴリーが 0% のときは CANNOT_NORMALIZE_ZERO_TOTAL を返す', () => {
    const result = normalizeRatios(items(['a', 0], ['b', 0]));

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('CANNOT_NORMALIZE_ZERO_TOTAL');
  });

  it('入力配列を変更しない（イミュータブル）', () => {
    const input = items(['a', 4500], ['b', 4500]);
    const snapshot = structuredClone(input);
    normalizeRatios(input);

    expect(input).toEqual(snapshot);
  });
});
