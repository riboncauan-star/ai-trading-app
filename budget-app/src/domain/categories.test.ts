/**
 * モジュール(2) カテゴリー CRUD モジュールの単体テスト
 *
 * 網羅する観点:
 * - 正常系（追加・編集・削除・一覧取得・並び替え）
 * - 割合合計 100% 制約違反（保存はブロックせず警告のみ返すこと）
 * - 削除時の割合再配分 3 方式と、再配分の端数処理
 * - カテゴリー 0 件（初期状態・全件削除後）
 * - イミュータブル性
 */

import { describe, expect, it } from 'vitest';
import {
  addCategory,
  deleteCategory,
  findCategory,
  listCategories,
  reorderCategories,
  totalRatioBp,
  updateCategory,
  type Category,
  type MutationContext,
} from './categories.js';
import { computeAllocation } from './allocation.js';
import { BP_TOTAL } from './types.js';

/** 連番 ID と固定時刻を返す決定的なコンテキスト。 */
function testContext(prefix = 'id'): MutationContext {
  let counter = 0;
  return {
    now: () => '2026-09-04T00:00:00.000Z',
    generateId: () => `${prefix}-${(counter += 1)}`,
  };
}

/** 検証用のカテゴリーを組み立てる。 */
function category(overrides: Partial<Category> & Pick<Category, 'id' | 'name' | 'ratioBp'>): Category {
  return {
    kind: 'CUSTOM',
    colorHex: '#123456',
    iconKey: null,
    minAmountYen: null,
    maxAmountYen: null,
    sortOrder: 0,
    isArchived: false,
    archivedAt: null,
    createdAt: '2026-09-01T00:00:00.000Z',
    updatedAt: '2026-09-01T00:00:00.000Z',
    ...overrides,
  };
}

/** 生活費 50% / 貯金 30% / 投資 20% の 3 件構成（合計 100%）。 */
function threeCategories(): Category[] {
  return [
    category({ id: 'living', name: '生活費', ratioBp: 5000, sortOrder: 0 }),
    category({ id: 'saving', name: '貯金', ratioBp: 3000, sortOrder: 1 }),
    category({ id: 'investment', name: '投資', ratioBp: 2000, sortOrder: 2 }),
  ];
}

/** `id -> ratioBp` のマップに変換する。 */
function ratiosById(categories: readonly Category[]): Record<string, number> {
  return Object.fromEntries(categories.map((c) => [c.id, c.ratioBp]));
}

describe('listCategories', () => {
  it('既定ではアーカイブ済みを除外し sortOrder 昇順で返す', () => {
    const categories = [
      category({ id: 'c', name: 'C', ratioBp: 2000, sortOrder: 2 }),
      category({ id: 'a', name: 'A', ratioBp: 5000, sortOrder: 0 }),
      category({ id: 'gone', name: '削除済み', ratioBp: 0, sortOrder: 1, isArchived: true }),
    ];

    expect(listCategories(categories).map((c) => c.id)).toEqual(['a', 'c']);
  });

  it('includeArchived でアーカイブ済みも含めて返す', () => {
    const categories = [
      category({ id: 'a', name: 'A', ratioBp: 5000, sortOrder: 0 }),
      category({ id: 'gone', name: '削除済み', ratioBp: 0, sortOrder: 1, isArchived: true }),
    ];

    expect(listCategories(categories, { includeArchived: true }).map((c) => c.id)).toEqual([
      'a',
      'gone',
    ]);
  });

  it('カテゴリー 0 件では空配列を返す', () => {
    expect(listCategories([])).toEqual([]);
    expect(totalRatioBp([])).toBe(0);
  });

  it('元の配列を変更しない', () => {
    const categories = threeCategories();
    const snapshot = structuredClone(categories);
    listCategories(categories);

    expect(categories).toEqual(snapshot);
  });

  it('findCategory はアーカイブ済みも検索できる', () => {
    const categories = [category({ id: 'gone', name: '削除済み', ratioBp: 0, isArchived: true })];

    expect(findCategory(categories, 'gone')?.id).toBe('gone');
    expect(findCategory(categories, 'missing')).toBeUndefined();
  });
});

describe('addCategory - 正常系', () => {
  it('カテゴリー 0 件の状態から追加できる（初回起動）', () => {
    const result = addCategory([], { name: '生活費', ratioBp: BP_TOTAL, kind: 'LIVING' }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.categories).toHaveLength(1);
    expect(result.value.categories[0]).toMatchObject({
      id: 'id-1',
      name: '生活費',
      kind: 'LIVING',
      ratioBp: BP_TOTAL,
      sortOrder: 0,
      isArchived: false,
      archivedAt: null,
      createdAt: '2026-09-04T00:00:00.000Z',
    });
    expect(result.value.totalRatioBp).toBe(BP_TOTAL);
    expect(result.value.warnings).toEqual([]);
  });

  it('sortOrder は未アーカイブの末尾に自動採番される', () => {
    const result = addCategory(threeCategories(), { name: '娯楽費' }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(findCategory(result.value.categories, 'id-1')?.sortOrder).toBe(3);
  });

  it('割合を省略すると 0% で追加される（未配分のまま追加）', () => {
    const result = addCategory([], { name: '予備費' }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.categories[0]?.ratioBp).toBe(0);
  });

  it('色を省略すると kind 別の既定色が入る', () => {
    const result = addCategory([], { name: '貯金', kind: 'SAVING' }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.categories[0]?.colorHex).toMatch(/^#[0-9A-Fa-f]{6}$/);
  });

  it('名前の前後空白はトリムして保存する', () => {
    const result = addCategory([], { name: '  生活費  ' }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.categories[0]?.name).toBe('生活費');
  });

  it('changed には追加された行のみが入る', () => {
    const result = addCategory(threeCategories(), { name: '娯楽費' }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.changed.map((c) => c.id)).toEqual(['id-1']);
  });

  it('入力配列を変更しない（イミュータブル）', () => {
    const categories = threeCategories();
    const snapshot = structuredClone(categories);
    addCategory(categories, { name: '娯楽費' }, testContext());

    expect(categories).toEqual(snapshot);
  });
});

describe('addCategory - 割合合計 100% 制約違反', () => {
  it('合計が 100% 未満になる追加は成功し、警告のみを返す（EC-01）', () => {
    const result = addCategory([], { name: '生活費', ratioBp: 5000 }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.totalRatioBp).toBe(5000);
    expect(result.value.warnings.map((w) => w.code)).toEqual(['RATIO_SUM_NOT_100']);
    expect(result.value.warnings[0]?.message).toContain('50%');
    expect(result.value.warnings[0]?.details).toMatchObject({ diffBp: -5000 });
  });

  it('合計が 100% を超える追加も成功し、超過を警告する（EC-02）', () => {
    const result = addCategory(threeCategories(), { name: '娯楽費', ratioBp: 1000 }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.totalRatioBp).toBe(11_000);
    expect(result.value.warnings.map((w) => w.code)).toEqual(['RATIO_SUM_NOT_100']);
    expect(result.value.warnings[0]?.details).toMatchObject({ diffBp: 1000 });
  });

  it('制約違反状態のカテゴリー集合は配分計算に渡すと拒否される', () => {
    const result = addCategory([], { name: '生活費', ratioBp: 5000 }, testContext());
    expect(result.ok).toBe(true);
    if (!result.ok) return;

    const allocation = computeAllocation(
      300_000,
      listCategories(result.value.categories).map((c) => ({
        categoryId: c.id,
        ratioBp: c.ratioBp,
        sortOrder: c.sortOrder,
      })),
    );
    expect(allocation.ok).toBe(false);
    if (allocation.ok) return;
    expect(allocation.error.code).toBe('RATIO_SUM_MISMATCH');
  });
});

describe('addCategory - 検証エラー', () => {
  it('空文字・空白のみの名前は INVALID_CATEGORY_NAME', () => {
    for (const name of ['', '   ']) {
      const result = addCategory([], { name }, testContext());
      expect(result.ok).toBe(false);
      if (result.ok) continue;
      expect(result.error.code).toBe('INVALID_CATEGORY_NAME');
    }
  });

  it('21 文字以上の名前は INVALID_CATEGORY_NAME', () => {
    const result = addCategory([], { name: 'あ'.repeat(21) }, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_CATEGORY_NAME');
    expect(result.error.details).toMatchObject({ maxLength: 20 });
  });

  it('20 文字ちょうどは許可される', () => {
    const result = addCategory([], { name: 'あ'.repeat(20) }, testContext());
    expect(result.ok).toBe(true);
  });

  it('未アーカイブ内の名前重複は DUPLICATE_CATEGORY_NAME（EC-14）', () => {
    const result = addCategory(threeCategories(), { name: '生活費' }, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('DUPLICATE_CATEGORY_NAME');
  });

  it('大文字小文字・全角半角の違いは同一名として扱う（EC-14）', () => {
    const base = [category({ id: 'a', name: 'Food', ratioBp: BP_TOTAL })];

    for (const name of ['food', 'FOOD', 'Ｆｏｏｄ', ' Food ']) {
      const result = addCategory(base, { name }, testContext());
      expect(result.ok).toBe(false);
      if (result.ok) continue;
      expect(result.error.code).toBe('DUPLICATE_CATEGORY_NAME');
    }
  });

  it('アーカイブ済みと同名は追加できる（論理削除済みは重複判定の対象外）', () => {
    const base = [category({ id: 'gone', name: '生活費', ratioBp: 0, isArchived: true })];
    const result = addCategory(base, { name: '生活費' }, testContext());

    expect(result.ok).toBe(true);
  });

  it('色が #RRGGBB 形式でないと INVALID_COLOR_HEX', () => {
    const result = addCategory([], { name: '生活費', colorHex: 'red' }, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_COLOR_HEX');
  });

  it('割合が範囲外・小数だと INVALID_RATIO', () => {
    for (const ratioBp of [-1, BP_TOTAL + 1, 12.5]) {
      const result = addCategory([], { name: '生活費', ratioBp }, testContext());
      expect(result.ok).toBe(false);
      if (result.ok) continue;
      expect(result.error.code).toBe('INVALID_RATIO');
    }
  });

  it('下限 > 上限は INVALID_AMOUNT_BOUNDS（EC-12）', () => {
    const result = addCategory(
      [],
      { name: '生活費', minAmountYen: 50_000, maxAmountYen: 10_000 },
      testContext(),
    );

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_AMOUNT_BOUNDS');
  });
});

describe('updateCategory', () => {
  it('名前と割合を更新できる', () => {
    const result = updateCategory(
      threeCategories(),
      'saving',
      { name: '貯蓄', ratioBp: 3500 },
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(findCategory(result.value.categories, 'saving')).toMatchObject({
      name: '貯蓄',
      ratioBp: 3500,
      updatedAt: '2026-09-04T00:00:00.000Z',
    });
  });

  it('指定しなかったフィールドは現状維持される', () => {
    const before = threeCategories();
    const result = updateCategory(before, 'saving', { ratioBp: 3500 }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const after = findCategory(result.value.categories, 'saving');
    expect(after?.name).toBe('貯金');
    expect(after?.colorHex).toBe('#123456');
    expect(after?.createdAt).toBe('2026-09-01T00:00:00.000Z');
  });

  it('自分自身と同じ名前への更新は重複扱いにしない', () => {
    const result = updateCategory(threeCategories(), 'saving', { name: '貯金' }, testContext());

    expect(result.ok).toBe(true);
  });

  it('他カテゴリーと同名への更新は DUPLICATE_CATEGORY_NAME', () => {
    const result = updateCategory(threeCategories(), 'saving', { name: '生活費' }, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('DUPLICATE_CATEGORY_NAME');
  });

  it('存在しない ID は CATEGORY_NOT_FOUND', () => {
    const result = updateCategory(threeCategories(), 'missing', { ratioBp: 100 }, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('CATEGORY_NOT_FOUND');
  });

  it('合計が 100% から外れる更新も成功し、警告のみ返す', () => {
    const result = updateCategory(threeCategories(), 'saving', { ratioBp: 3500 }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.totalRatioBp).toBe(10_500);
    expect(result.value.warnings.map((w) => w.code)).toEqual(['RATIO_SUM_NOT_100']);
  });

  it('iconKey は null への更新も反映される', () => {
    const base = [category({ id: 'a', name: 'A', ratioBp: BP_TOTAL, iconKey: 'wallet' })];
    const result = updateCategory(base, 'a', { iconKey: null }, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(findCategory(result.value.categories, 'a')?.iconKey).toBeNull();
  });

  it('入力配列を変更しない（イミュータブル）', () => {
    const categories = threeCategories();
    const snapshot = structuredClone(categories);
    updateCategory(categories, 'saving', { ratioBp: 9999 }, testContext());

    expect(categories).toEqual(snapshot);
  });
});

describe('deleteCategory - 既定（再配分なし・論理削除）', () => {
  it('アーカイブされ割合が 0 になる（EC-13）', () => {
    const result = deleteCategory(threeCategories(), 'living', undefined, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    const archived = findCategory(result.value.categories, 'living');
    expect(archived).toMatchObject({
      isArchived: true,
      ratioBp: 0,
      archivedAt: '2026-09-04T00:00:00.000Z',
    });
    expect(archived?.name).toBe('生活費');
  });

  it('削除された割合は再配分されず未配分として警告される（EC-13 の既定）', () => {
    const result = deleteCategory(threeCategories(), 'living', undefined, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(ratiosById(listCategories(result.value.categories))).toEqual({
      saving: 3000,
      investment: 2000,
    });
    expect(result.value.totalRatioBp).toBe(5000);
    expect(result.value.warnings.map((w) => w.code)).toEqual([
      'CATEGORY_ARCHIVED',
      'RATIO_SUM_NOT_100',
    ]);
  });

  it('一覧からは消えるがアーカイブ込みでは残る（履歴表示のため）', () => {
    const result = deleteCategory(threeCategories(), 'living', undefined, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(listCategories(result.value.categories).map((c) => c.id)).toEqual([
      'saving',
      'investment',
    ]);
    expect(listCategories(result.value.categories, { includeArchived: true })).toHaveLength(3);
  });

  it('physicalDelete で配列から取り除ける', () => {
    const result = deleteCategory(
      threeCategories(),
      'living',
      { physicalDelete: true },
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(listCategories(result.value.categories, { includeArchived: true })).toHaveLength(2);
    expect(findCategory(result.value.categories, 'living')).toBeUndefined();
  });

  it('存在しない ID は CATEGORY_NOT_FOUND', () => {
    const result = deleteCategory(threeCategories(), 'missing', undefined, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('CATEGORY_NOT_FOUND');
  });

  it('既にアーカイブ済みなら CATEGORY_ALREADY_ARCHIVED', () => {
    const base = [category({ id: 'gone', name: '削除済み', ratioBp: 0, isArchived: true })];
    const result = deleteCategory(base, 'gone', undefined, testContext());

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('CATEGORY_ALREADY_ARCHIVED');
  });

  it('入力配列を変更しない（イミュータブル）', () => {
    const categories = threeCategories();
    const snapshot = structuredClone(categories);
    deleteCategory(categories, 'living', { redistribution: { kind: 'PROPORTIONAL' } }, testContext());

    expect(categories).toEqual(snapshot);
  });
});

describe('deleteCategory - 割合再配分', () => {
  it('PROPORTIONAL は残存カテゴリーへ現在比で按分し合計を 100% に戻す', () => {
    const result = deleteCategory(
      threeCategories(),
      'living',
      { redistribution: { kind: 'PROPORTIONAL' } },
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    // 貯金 3000 : 投資 2000 = 3:2 → 6000 / 4000
    expect(ratiosById(listCategories(result.value.categories))).toEqual({
      saving: 6000,
      investment: 4000,
    });
    expect(result.value.totalRatioBp).toBe(BP_TOTAL);
    expect(result.value.warnings.map((w) => w.code)).toEqual([
      'CATEGORY_ARCHIVED',
      'RATIO_REDISTRIBUTED',
    ]);
  });

  it('PROPORTIONAL の按分で端数が出ても合計は厳密に 10000bp になる', () => {
    const base = [
      category({ id: 'a', name: 'A', ratioBp: 2500, sortOrder: 0 }),
      category({ id: 'b', name: 'B', ratioBp: 2500, sortOrder: 1 }),
      category({ id: 'c', name: 'C', ratioBp: 2500, sortOrder: 2 }),
      category({ id: 'd', name: 'D', ratioBp: 2500, sortOrder: 3 }),
    ];
    const result = deleteCategory(
      base,
      'd',
      { redistribution: { kind: 'PROPORTIONAL' } },
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    // 10000 / 3 は割り切れないため最大剰余法で 3334 / 3333 / 3333。
    expect(ratiosById(listCategories(result.value.categories))).toEqual({
      a: 3334,
      b: 3333,
      c: 3333,
    });
    expect(result.value.totalRatioBp).toBe(BP_TOTAL);
  });

  it('PROPORTIONAL で残存カテゴリーが全て 0% のときは均等按分する', () => {
    const base = [
      category({ id: 'a', name: 'A', ratioBp: BP_TOTAL, sortOrder: 0 }),
      category({ id: 'b', name: 'B', ratioBp: 0, sortOrder: 1 }),
      category({ id: 'c', name: 'C', ratioBp: 0, sortOrder: 2 }),
    ];
    const result = deleteCategory(
      base,
      'a',
      { redistribution: { kind: 'PROPORTIONAL' } },
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(ratiosById(listCategories(result.value.categories))).toEqual({ b: 5000, c: 5000 });
  });

  it('TO_CATEGORY は削除分を指定カテゴリーへ全額寄せる', () => {
    const result = deleteCategory(
      threeCategories(),
      'living',
      { redistribution: { kind: 'TO_CATEGORY', categoryId: 'investment' } },
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(ratiosById(listCategories(result.value.categories))).toEqual({
      saving: 3000,
      investment: 7000,
    });
    expect(result.value.totalRatioBp).toBe(BP_TOTAL);
  });

  it('TO_CATEGORY の宛先が存在しないと INVALID_REDISTRIBUTION_TARGET', () => {
    const result = deleteCategory(
      threeCategories(),
      'living',
      { redistribution: { kind: 'TO_CATEGORY', categoryId: 'missing' } },
      testContext(),
    );

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_REDISTRIBUTION_TARGET');
  });

  it('TO_CATEGORY の宛先に削除対象自身を指定すると INVALID_REDISTRIBUTION_TARGET', () => {
    const result = deleteCategory(
      threeCategories(),
      'living',
      { redistribution: { kind: 'TO_CATEGORY', categoryId: 'living' } },
      testContext(),
    );

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_REDISTRIBUTION_TARGET');
  });

  it('TO_CATEGORY で宛先が 100% を超える場合は INVALID_RATIO で拒否する', () => {
    const base = [
      category({ id: 'a', name: 'A', ratioBp: 5000, sortOrder: 0 }),
      category({ id: 'b', name: 'B', ratioBp: 6000, sortOrder: 1 }),
    ];
    const result = deleteCategory(
      base,
      'a',
      { redistribution: { kind: 'TO_CATEGORY', categoryId: 'b' } },
      testContext(),
    );

    expect(result.ok).toBe(false);
    if (result.ok) return;
    expect(result.error.code).toBe('INVALID_RATIO');
  });

  it('再配分後の割合は配分計算をそのまま通せる', () => {
    const result = deleteCategory(
      threeCategories(),
      'living',
      { redistribution: { kind: 'PROPORTIONAL' } },
      testContext(),
    );
    expect(result.ok).toBe(true);
    if (!result.ok) return;

    const allocation = computeAllocation(
      300_000,
      listCategories(result.value.categories).map((c) => ({
        categoryId: c.id,
        ratioBp: c.ratioBp,
        sortOrder: c.sortOrder,
      })),
    );
    expect(allocation.ok).toBe(true);
    if (!allocation.ok) return;
    expect(allocation.value.allocatedTotalYen).toBe(300_000);
  });
});

describe('deleteCategory - 残り 1 件・0 件', () => {
  it('残りが 1 件になったら割合を 100% に強制する（EC-05）', () => {
    const base = [
      category({ id: 'a', name: 'A', ratioBp: 5000, sortOrder: 0 }),
      category({ id: 'b', name: 'B', ratioBp: 5000, sortOrder: 1 }),
    ];
    const result = deleteCategory(base, 'a', undefined, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(ratiosById(listCategories(result.value.categories))).toEqual({ b: BP_TOTAL });
    expect(result.value.totalRatioBp).toBe(BP_TOTAL);
    expect(result.value.warnings.map((w) => w.code)).toEqual([
      'CATEGORY_ARCHIVED',
      'SINGLE_CATEGORY_RATIO_FORCED',
    ]);
  });

  it('残りが 1 件で既に 100% なら強制の警告は出ない', () => {
    const base = [
      category({ id: 'a', name: 'A', ratioBp: 0, sortOrder: 0 }),
      category({ id: 'b', name: 'B', ratioBp: BP_TOTAL, sortOrder: 1 }),
    ];
    const result = deleteCategory(base, 'a', undefined, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value.warnings.map((w) => w.code)).toEqual(['CATEGORY_ARCHIVED']);
  });

  it('最後の 1 件を削除するとカテゴリー 0 件になる（EC-04 の空状態へ）', () => {
    const base = [category({ id: 'only', name: '生活費', ratioBp: BP_TOTAL, sortOrder: 0 })];
    const result = deleteCategory(base, 'only', undefined, testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(listCategories(result.value.categories)).toEqual([]);
    expect(result.value.totalRatioBp).toBe(0);
    // 未アーカイブが 0 件のときは割合合計の警告を出さない（未配分ではなく空状態）。
    expect(result.value.warnings.map((w) => w.code)).toEqual(['CATEGORY_ARCHIVED']);
  });

  it('カテゴリー 0 件になった状態で配分計算すると NO_CATEGORIES を返す', () => {
    const base = [category({ id: 'only', name: '生活費', ratioBp: BP_TOTAL, sortOrder: 0 })];
    const deleted = deleteCategory(base, 'only', undefined, testContext());
    expect(deleted.ok).toBe(true);
    if (!deleted.ok) return;

    const allocation = computeAllocation(
      300_000,
      listCategories(deleted.value.categories).map((c) => ({
        categoryId: c.id,
        ratioBp: c.ratioBp,
        sortOrder: c.sortOrder,
      })),
    );
    expect(allocation.ok).toBe(false);
    if (allocation.ok) return;
    expect(allocation.error.code).toBe('NO_CATEGORIES');
  });
});

describe('reorderCategories', () => {
  it('指定順に sortOrder を 0 から振り直す', () => {
    const result = reorderCategories(
      threeCategories(),
      ['investment', 'living', 'saving'],
      testContext(),
    );

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(listCategories(result.value.categories).map((c) => c.id)).toEqual([
      'investment',
      'living',
      'saving',
    ]);
    expect(listCategories(result.value.categories).map((c) => c.sortOrder)).toEqual([0, 1, 2]);
  });

  it('未アーカイブ集合と一致しない指定は INVALID_SORT_ORDER', () => {
    for (const orderedIds of [
      ['living', 'saving'],
      ['living', 'saving', 'investment', 'extra'],
      ['living', 'living', 'saving'],
    ]) {
      const result = reorderCategories(threeCategories(), orderedIds, testContext());
      expect(result.ok).toBe(false);
      if (result.ok) continue;
      expect(result.error.code).toBe('INVALID_SORT_ORDER');
    }
  });

  it('アーカイブ済みは並び替え対象に含めない', () => {
    const base = [
      ...threeCategories(),
      category({ id: 'gone', name: '削除済み', ratioBp: 0, sortOrder: 9, isArchived: true }),
    ];
    const result = reorderCategories(base, ['saving', 'living', 'investment'], testContext());

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(findCategory(result.value.categories, 'gone')?.sortOrder).toBe(9);
  });

  it('並び替えは端数配分のタイブレークに影響する', () => {
    const base = [
      category({ id: 'a', name: 'A', ratioBp: 3333, sortOrder: 0 }),
      category({ id: 'b', name: 'B', ratioBp: 3333, sortOrder: 1 }),
      category({ id: 'c', name: 'C', ratioBp: 3334, sortOrder: 2 }),
    ];
    const toItems = (categories: readonly Category[]) =>
      listCategories(categories).map((c) => ({
        categoryId: c.id,
        ratioBp: c.ratioBp,
        sortOrder: c.sortOrder,
      }));

    const before = computeAllocation(11, toItems(base));
    const reordered = reorderCategories(base, ['b', 'a', 'c'], testContext());
    expect(reordered.ok).toBe(true);
    if (!reordered.ok || !before.ok) return;
    const after = computeAllocation(11, toItems(reordered.value.categories));
    expect(after.ok).toBe(true);
    if (!after.ok) return;

    // 剰余同値の a・b のうち sortOrder の小さい側に 1 円が回る。
    const amountOf = (result: typeof before, id: string) =>
      result.ok ? result.value.lines.find((line) => line.categoryId === id)?.calculatedAmountYen : undefined;
    expect(amountOf(before, 'a')).toBe(4);
    expect(amountOf(before, 'b')).toBe(3);
    expect(amountOf(after, 'a')).toBe(3);
    expect(amountOf(after, 'b')).toBe(4);
  });
});
