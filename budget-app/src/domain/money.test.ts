/**
 * 金額・割合ユーティリティの単体テスト
 *
 * 最大剰余法は配分計算と割合正規化の両方から共有される中核なので、
 * 「合計が入力どおりになる」「決定的である」という不変条件を単体で固める。
 */

import { describe, expect, it } from 'vitest';
import {
  bpToPercentString,
  distributeByLargestRemainder,
  formatYen,
  isValidBp,
  percentToBp,
  type ShareInput,
} from './money.js';
import { BP_TOTAL, MAX_NET_INCOME_YEN } from './types.js';

function entries(...weights: readonly number[]): ShareInput[] {
  return weights.map((weight, index) => ({ id: `c${index}`, weight, sortOrder: index }));
}

describe('distributeByLargestRemainder', () => {
  it('割り切れる場合は剰余なしで配分する', () => {
    const shares = distributeByLargestRemainder(100, entries(5000, 3000, 2000));

    expect(shares.map((s) => s.amount)).toEqual([50, 30, 20]);
    expect(shares.every((s) => s.bonusUnit === 0)).toBe(true);
  });

  it('端数は剰余降順に 1 単位ずつ配る', () => {
    const shares = distributeByLargestRemainder(10, entries(3333, 3333, 3334));

    expect(shares.map((s) => s.amount)).toEqual([3, 3, 4]);
    expect(shares.map((s) => s.bonusUnit)).toEqual([0, 0, 1]);
  });

  it('剰余が同値なら weight 降順 → sortOrder 昇順でタイブレークする', () => {
    const shares = distributeByLargestRemainder(11, entries(3333, 3333, 3334));

    expect(shares.map((s) => s.amount)).toEqual([4, 3, 4]);
  });

  it('合計は常に total に厳密一致する（0〜500 円 × 不規則な割合）', () => {
    const input = entries(1234, 4321, 2222, 1111, 1112);
    expect(input.reduce((sum, e) => sum + e.weight, 0)).toBe(BP_TOTAL);

    for (let total = 0; total <= 500; total += 1) {
      const shares = distributeByLargestRemainder(total, input);
      expect(shares.reduce((sum, s) => sum + s.amount, 0)).toBe(total);
    }
  });

  it('手取り上限でも安全な整数の範囲に収まる', () => {
    const shares = distributeByLargestRemainder(MAX_NET_INCOME_YEN, entries(3333, 3333, 3334));

    expect(shares.reduce((sum, s) => sum + s.amount, 0)).toBe(MAX_NET_INCOME_YEN);
    expect(shares.every((s) => Number.isSafeInteger(s.amount))).toBe(true);
  });

  it('total が 0 なら全て 0 を返す', () => {
    const shares = distributeByLargestRemainder(0, entries(5000, 5000));

    expect(shares.map((s) => s.amount)).toEqual([0, 0]);
  });

  it('空配列では空配列を返す', () => {
    expect(distributeByLargestRemainder(1000, [])).toEqual([]);
  });

  it('同一入力に対して常に同一結果を返す', () => {
    const input = entries(1234, 4321, 2222, 1111, 1112);

    expect(distributeByLargestRemainder(7777, input)).toEqual(
      distributeByLargestRemainder(7777, input),
    );
  });

  it('重み合計が 0 なら事前条件違反として RangeError を投げる', () => {
    expect(() => distributeByLargestRemainder(100, entries(0, 0))).toThrow(RangeError);
  });

  it('total が負数・小数なら RangeError を投げる', () => {
    expect(() => distributeByLargestRemainder(-1, entries(BP_TOTAL))).toThrow(RangeError);
    expect(() => distributeByLargestRemainder(1.5, entries(BP_TOTAL))).toThrow(RangeError);
  });
});

describe('bpToPercentString', () => {
  it('小数第 2 位まで表示し、末尾の 0 を省略する', () => {
    expect(bpToPercentString(3333)).toBe('33.33');
    expect(bpToPercentString(3330)).toBe('33.3');
    expect(bpToPercentString(5000)).toBe('50');
    expect(bpToPercentString(BP_TOTAL)).toBe('100');
    expect(bpToPercentString(1)).toBe('0.01');
    expect(bpToPercentString(0)).toBe('0');
  });

  it('負値には符号を付ける（差分表示用）', () => {
    expect(bpToPercentString(-1000)).toBe('-10');
  });
});

describe('percentToBp', () => {
  it('小数第 3 位以下を四捨五入して bp へ変換する（EC-16）', () => {
    expect(percentToBp(33.33)).toBe(3333);
    expect(percentToBp(33.333)).toBe(3333);
    expect(percentToBp(33.336)).toBe(3334);
    expect(percentToBp(100)).toBe(BP_TOTAL);
    expect(percentToBp(0)).toBe(0);
  });

  it('float 誤差が出やすい値でも整数の bp を返す', () => {
    expect(percentToBp(0.07)).toBe(7);
    expect(percentToBp(1.1)).toBe(110);
    expect(percentToBp(29.7)).toBe(2970);
  });

  it('非数値は 0 として扱う', () => {
    expect(percentToBp(Number.NaN)).toBe(0);
    expect(percentToBp(Number.POSITIVE_INFINITY)).toBe(0);
  });
});

describe('isValidBp', () => {
  it('0〜10000 の整数のみ true', () => {
    expect(isValidBp(0)).toBe(true);
    expect(isValidBp(BP_TOTAL)).toBe(true);
    expect(isValidBp(-1)).toBe(false);
    expect(isValidBp(BP_TOTAL + 1)).toBe(false);
    expect(isValidBp(33.5)).toBe(false);
    expect(isValidBp(Number.NaN)).toBe(false);
    expect(isValidBp('5000')).toBe(false);
  });
});

describe('formatYen', () => {
  it('カンマ区切りに整形する', () => {
    expect(formatYen(300_000)).toBe('300,000');
    expect(formatYen(0)).toBe('0');
    expect(formatYen(-3000)).toBe('-3,000');
  });
});
