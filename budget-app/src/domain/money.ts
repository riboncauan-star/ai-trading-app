/**
 * 金額・割合の整数演算ユーティリティ（設計書 §4.5-1 `domain/money.ts`）
 *
 * float 誤差対策の中核。`net × ratioBp / 10000` を浮動小数で計算せず、
 * 「先に乗算 → 整数除算（floor）→ 剰余を別途配分」の順で処理することで
 * 中間結果を常に整数に保つ。
 *
 * 桁あふれの検証: 乗算の最大値は
 * `MAX_NET_INCOME_YEN × BP_TOTAL = 999,999,999 × 10,000 ≈ 1.0e13` であり、
 * `Number.MAX_SAFE_INTEGER ≈ 9.0e15` の 1/900 以下に収まる。
 * したがって BigInt を用いずとも精度が失われない。
 */

import { BP_TOTAL, type Bp, type Yen } from './types.js';

/** 安全な整数（`Number.isSafeInteger`）かを判定する。`NaN` / `Infinity` / 小数は false。 */
export function isSafeInt(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value);
}

/** 0 以上の安全な整数かを判定する。 */
export function isNonNegativeInt(value: unknown): value is number {
  return isSafeInt(value) && value >= 0;
}

/** `0 ≤ value ≤ 10000` の整数（有効な bp 値）かを判定する。 */
export function isValidBp(value: unknown): value is Bp {
  return isSafeInt(value) && value >= 0 && value <= BP_TOTAL;
}

/**
 * bp を表示用のパーセント文字列に変換する（設計書 FR-03）。
 * 小数第 2 位までを表示し、末尾の 0 は省略する。
 *
 * @example bpToPercentString(3333) // "33.33"
 * @example bpToPercentString(5000) // "50"
 * @example bpToPercentString(10000) // "100"
 */
export function bpToPercentString(bp: Bp): string {
  const sign = bp < 0 ? '-' : '';
  const abs = Math.abs(bp);
  const integerPart = Math.trunc(abs / 100);
  const fractionPart = abs % 100;
  if (fractionPart === 0) return `${sign}${integerPart}`;
  const fraction = fractionPart.toString().padStart(2, '0').replace(/0$/, '');
  return `${sign}${integerPart}.${fraction}`;
}

/**
 * パーセント値（小数入力）を bp へ丸める（設計書 EC-16）。
 * 小数第 3 位以下は四捨五入する。`33.333` → `3333`。
 *
 * 浮動小数入力を受ける唯一の関数であり、境界で整数へ確定させる責務を持つ。
 */
export function percentToBp(percent: number): Bp {
  if (!Number.isFinite(percent)) return 0;
  return Math.round(percent * 100);
}

/** 円を表示用にカンマ区切りへ整形する。記号は付けない。 */
export function formatYen(yen: Yen): string {
  return yen.toLocaleString('ja-JP', { maximumFractionDigits: 0 });
}

/**
 * 最大剰余法の入力単位。
 * `weight` の比で `total` を分け、端数のタイブレークに `sortOrder` と `id` を使う。
 */
export interface ShareInput {
  readonly id: string;
  /** 配分の重み。bp（配分計算時）または現在の割合（正規化時）。0 以上の整数。 */
  readonly weight: number;
  /** 剰余が同値の場合のタイブレーク。昇順で優先。 */
  readonly sortOrder: number;
}

/** 最大剰余法の配分結果 1 件。 */
export interface Share {
  readonly id: string;
  /** 最終的な配分値（`baseAmount + bonusUnit`）。 */
  readonly amount: number;
  /** floor による基本配分額。 */
  readonly baseAmount: number;
  /** 剰余（`total × weight − baseAmount × weightSum`）。タイブレークの一次キー。 */
  readonly remainder: number;
  /** 端数配分で加算された 1 単位（0 または 1）。監査・表示用。 */
  readonly bonusUnit: 0 | 1;
}

/**
 * 最大剰余法（largest remainder method）で `total` を `weight` 比に配分する。
 *
 * 設計書 §1.7 の擬似コードをそのまま実装したもので、配分計算（円）と
 * 割合の 100% 正規化（bp）の両方から共有される。
 *
 * アルゴリズム:
 * 1. `base[i] = floor(total × weight[i] / weightSum)` を基本額とする
 * 2. `remainder[i] = total × weight[i] − base[i] × weightSum` を剰余とする
 * 3. 不足分 `total − Σ base` を、剰余降順 → weight 降順 → sortOrder 昇順 → id 昇順
 *    のタイブレークで 1 単位ずつ配る
 *
 * `Σ base` は必ず `total` 以下、かつ不足分は要素数未満になるため、
 * 戻り値の合計は常に `total` に厳密一致する（設計書 FR-01 受入基準）。
 * タイブレークが全順序であるため、同一入力に対し常に同一結果を返す（F-203 相当）。
 *
 * @param total 配分する総量。0 以上の整数。
 * @param entries 配分先。`weight` の合計は 1 以上でなければならない。
 * @returns 入力と同じ順序の配分結果。`Σ amount === total` が保証される。
 * @throws {RangeError} 事前条件（total ≥ 0 / weightSum ≥ 1）に違反した場合。
 *   公開 API は呼び出し前に必ず検証するため、UI 層に到達することはない。
 */
export function distributeByLargestRemainder(
  total: number,
  entries: readonly ShareInput[],
): Share[] {
  if (!isNonNegativeInt(total)) {
    throw new RangeError(`total must be a non-negative safe integer, got ${String(total)}`);
  }
  if (entries.length === 0) return [];

  let weightSum = 0;
  for (const entry of entries) {
    if (!isNonNegativeInt(entry.weight)) {
      throw new RangeError(`weight must be a non-negative safe integer, got ${String(entry.weight)}`);
    }
    weightSum += entry.weight;
  }
  if (weightSum <= 0) {
    throw new RangeError('weightSum must be greater than 0');
  }

  const bases = entries.map((entry) => {
    const scaled = total * entry.weight;
    const baseAmount = Math.floor(scaled / weightSum);
    return { baseAmount, remainder: scaled - baseAmount * weightSum };
  });

  const allocatedBase = bases.reduce((sum, base) => sum + base.baseAmount, 0);
  const shortage = total - allocatedBase;

  // 剰余降順 → weight 降順 → sortOrder 昇順 → id 昇順（設計書 EC-03 のタイブレーク）
  const priority = entries
    .map((entry, index) => ({ entry, index }))
    .sort((a, b) => {
      const remainderDiff = bases[b.index]!.remainder - bases[a.index]!.remainder;
      if (remainderDiff !== 0) return remainderDiff;
      const weightDiff = b.entry.weight - a.entry.weight;
      if (weightDiff !== 0) return weightDiff;
      const sortOrderDiff = a.entry.sortOrder - b.entry.sortOrder;
      if (sortOrderDiff !== 0) return sortOrderDiff;
      return a.entry.id < b.entry.id ? -1 : a.entry.id > b.entry.id ? 1 : 0;
    });

  const bonusIndexes = new Set<number>();
  for (let i = 0; i < shortage; i += 1) {
    bonusIndexes.add(priority[i]!.index);
  }

  return entries.map((entry, index) => {
    const base = bases[index]!;
    const bonusUnit: 0 | 1 = bonusIndexes.has(index) ? 1 : 0;
    return {
      id: entry.id,
      amount: base.baseAmount + bonusUnit,
      baseAmount: base.baseAmount,
      remainder: base.remainder,
      bonusUnit,
    };
  });
}
