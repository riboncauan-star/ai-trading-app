/**
 * モジュール(3) ルール永続化モジュールの単体テスト
 *
 * 網羅する観点:
 * - 正常系（保存・読み出し・削除・存在確認・version の増分）
 * - 割合合計 100% 制約違反（保存は成功し isValid = false になること）
 * - 端数処理を経た割合（正規化済みの値がそのまま往復すること）
 * - カテゴリー 0 件（空明細の保存と読み出し）
 * - 書き込み・読み出し失敗（EC-18）と壊れたデータの検出
 * - 実際の IndexedDB 実装（fake-indexeddb）での往復
 */

import { beforeEach, describe, expect, it } from 'vitest';
import { IDBFactory } from 'fake-indexeddb';
import {
  DEFAULT_RULE_KEY,
  DefaultRuleRepository,
  toDefaultRuleItems,
  toRuleItemInputs,
  type DefaultRuleItem,
  type RepositoryContext,
} from './default-rule-repository.js';
import {
  IndexedDbStorageDriver,
  MemoryStorageDriver,
  type StorageDriver,
} from './storage-driver.js';
import { BP_TOTAL, SCHEMA_VERSION } from '../domain/types.js';
import { addCategory, deleteCategory, listCategories, type Category } from '../domain/categories.js';
import { computeAllocation } from '../domain/allocation.js';

/** 固定時刻・連番 ID を返す決定的なコンテキスト。 */
function testContext(prefix = 'rule'): RepositoryContext {
  let counter = 0;
  return {
    now: () => '2026-09-04T00:00:00.000Z',
    generateId: () => `${prefix}-${(counter += 1)}`,
  };
}

/** ルール明細を組み立てる。 */
function item(
  categoryId: string,
  categoryName: string,
  ratioBp: number,
  sortOrder: number,
): DefaultRuleItem {
  return {
    categoryId,
    categoryName,
    colorHex: '#123456',
    ratioBp,
    sortOrder,
    minAmountYen: null,
    maxAmountYen: null,
  };
}

/** 合計 100% の 3 件構成。 */
const VALID_ITEMS: DefaultRuleItem[] = [
  item('living', '生活費', 5000, 0),
  item('saving', '貯金', 3000, 1),
  item('investment', '投資', 2000, 2),
];

/** 常に例外を投げるドライバ（EC-18 の再現用）。 */
class FailingStorageDriver implements StorageDriver {
  constructor(private readonly failOn: 'get' | 'put' | 'delete' | 'has') {}

  async get<T>(_key: string): Promise<T | null> {
    if (this.failOn === 'get') throw new DOMException('read error', 'UnknownError');
    return null;
  }

  async put<T>(_key: string, _value: T): Promise<void> {
    if (this.failOn === 'put') throw new DOMException('quota exceeded', 'QuotaExceededError');
  }

  async delete(_key: string): Promise<boolean> {
    if (this.failOn === 'delete') throw new DOMException('delete error', 'UnknownError');
    return true;
  }

  async has(_key: string): Promise<boolean> {
    if (this.failOn === 'has') throw new DOMException('count error', 'UnknownError');
    return false;
  }
}

describe('DefaultRuleRepository - 正常系', () => {
  let driver: MemoryStorageDriver;
  let repository: DefaultRuleRepository;

  beforeEach(() => {
    driver = new MemoryStorageDriver();
    repository = new DefaultRuleRepository(driver, testContext());
  });

  it('未保存の状態では load が null を返す', async () => {
    const result = await repository.load();

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value).toBeNull();
  });

  it('未保存の状態では exists が false を返す（初回起動判定）', async () => {
    const result = await repository.exists();

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value).toBe(false);
  });

  it('保存したルールをそのまま読み出せる', async () => {
    const saved = await repository.save({ items: VALID_ITEMS });
    expect(saved.ok).toBe(true);
    if (!saved.ok) return;

    expect(saved.value).toMatchObject({
      ruleSetId: 'rule-1',
      name: '標準',
      version: 1,
      totalRatioBp: BP_TOTAL,
      isValid: true,
      schemaVersion: SCHEMA_VERSION,
      createdAt: '2026-09-04T00:00:00.000Z',
      updatedAt: '2026-09-04T00:00:00.000Z',
    });

    const loaded = await repository.load();
    expect(loaded.ok).toBe(true);
    if (!loaded.ok) return;
    expect(loaded.value).toEqual(saved.value);
  });

  it('カテゴリー名と割合が明細として往復する', async () => {
    await repository.save({ items: VALID_ITEMS });
    const loaded = await repository.load();

    expect(loaded.ok).toBe(true);
    if (!loaded.ok || loaded.value === null) return;
    expect(loaded.value.items.map((i) => [i.categoryName, i.ratioBp])).toEqual([
      ['生活費', 5000],
      ['貯金', 3000],
      ['投資', 2000],
    ]);
  });

  it('保存のたびに version が +1 され、createdAt は初回値を維持する', async () => {
    const first = await repository.save({ items: VALID_ITEMS });
    const second = await repository.save({ items: VALID_ITEMS });
    const third = await repository.save({ items: VALID_ITEMS });

    expect(first.ok && second.ok && third.ok).toBe(true);
    if (!first.ok || !second.ok || !third.ok) return;
    expect([first.value.version, second.value.version, third.value.version]).toEqual([1, 2, 3]);
    expect(second.value.ruleSetId).toBe(first.value.ruleSetId);
    expect(third.value.createdAt).toBe(first.value.createdAt);
  });

  it('ルール名を指定でき、省略時は既存値を維持する', async () => {
    const named = await repository.save({ items: VALID_ITEMS, name: 'ボーナス月' });
    expect(named.ok).toBe(true);
    if (!named.ok) return;
    expect(named.value.name).toBe('ボーナス月');

    const reSaved = await repository.save({ items: VALID_ITEMS });
    expect(reSaved.ok).toBe(true);
    if (!reSaved.ok) return;
    expect(reSaved.value.name).toBe('ボーナス月');
  });

  it('明細は sortOrder 昇順に整列して保存される', async () => {
    const saved = await repository.save({
      items: [item('c', 'C', 2000, 2), item('a', 'A', 5000, 0), item('b', 'B', 3000, 1)],
    });

    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.items.map((i) => i.categoryId)).toEqual(['a', 'b', 'c']);
  });

  it('保存後に exists が true を返す', async () => {
    await repository.save({ items: VALID_ITEMS });
    const result = await repository.exists();

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value).toBe(true);
  });

  it('delete で削除でき、削除後は load が null を返す', async () => {
    await repository.save({ items: VALID_ITEMS });

    const deleted = await repository.delete();
    expect(deleted.ok).toBe(true);
    if (!deleted.ok) return;
    expect(deleted.value).toBe(true);

    const loaded = await repository.load();
    expect(loaded.ok).toBe(true);
    if (!loaded.ok) return;
    expect(loaded.value).toBeNull();
  });

  it('未保存の状態で delete しても失敗せず false を返す（冪等）', async () => {
    const result = await repository.delete();

    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.value).toBe(false);
  });

  it('削除後に再保存すると version は 1 から振り直される', async () => {
    await repository.save({ items: VALID_ITEMS });
    await repository.delete();
    const reSaved = await repository.save({ items: VALID_ITEMS });

    expect(reSaved.ok).toBe(true);
    if (!reSaved.ok) return;
    expect(reSaved.value.version).toBe(1);
  });

  it('保存後に入力オブジェクトを変更しても永続内容は変わらない', async () => {
    const mutableItems = [item('living', '生活費', BP_TOTAL, 0)];
    await repository.save({ items: mutableItems });
    mutableItems[0] = item('living', '書き換え', 1, 0);

    const loaded = await repository.load();
    expect(loaded.ok).toBe(true);
    if (!loaded.ok || loaded.value === null) return;
    expect(loaded.value.items[0]?.categoryName).toBe('生活費');
  });
});

describe('DefaultRuleRepository - 割合合計 100% 制約違反', () => {
  it('合計 90% でも保存は成功し、isValid が false になる（EC-01）', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({
      items: [item('living', '生活費', 5000, 0), item('saving', '貯金', 4000, 1)],
    });

    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.totalRatioBp).toBe(9000);
    expect(saved.value.isValid).toBe(false);
  });

  it('合計 110% でも保存は成功し、isValid が false になる（EC-02）', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({
      items: [item('living', '生活費', 6000, 0), item('saving', '貯金', 5000, 1)],
    });

    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.totalRatioBp).toBe(11_000);
    expect(saved.value.isValid).toBe(false);
  });

  it('isValid が false のルールを配分計算に渡すと拒否される', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    await repository.save({ items: [item('living', '生活費', 5000, 0)] });
    const loaded = await repository.load();
    expect(loaded.ok).toBe(true);
    if (!loaded.ok || loaded.value === null) return;

    expect(loaded.value.isValid).toBe(false);
    const allocation = computeAllocation(300_000, toRuleItemInputs(loaded.value));
    expect(allocation.ok).toBe(false);
    if (allocation.ok) return;
    expect(allocation.error.code).toBe('RATIO_SUM_MISMATCH');
  });

  it('割合が範囲外の明細は保存を拒否する', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());

    for (const ratioBp of [-1, BP_TOTAL + 1, 33.5]) {
      const saved = await repository.save({ items: [item('living', '生活費', ratioBp, 0)] });
      expect(saved.ok).toBe(false);
      if (saved.ok) continue;
      expect(saved.error.code).toBe('INVALID_RATIO');
    }
  });

  it('カテゴリー ID が重複した明細は保存を拒否する', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({
      items: [item('dup', 'A', 5000, 0), item('dup', 'B', 5000, 1)],
    });

    expect(saved.ok).toBe(false);
    if (saved.ok) return;
    expect(saved.error.code).toBe('DUPLICATE_CATEGORY_ID');
  });

  it('カテゴリー名が空の明細は保存を拒否する', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({ items: [item('living', '   ', BP_TOTAL, 0)] });

    expect(saved.ok).toBe(false);
    if (saved.ok) return;
    expect(saved.error.code).toBe('INVALID_CATEGORY_NAME');
  });

  it('ルール名が長すぎると保存を拒否する', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({ items: VALID_ITEMS, name: 'あ'.repeat(31) });

    expect(saved.ok).toBe(false);
    if (saved.ok) return;
    expect(saved.error.code).toBe('INVALID_CATEGORY_NAME');
  });
});

describe('DefaultRuleRepository - カテゴリー 0 件', () => {
  it('空明細でも保存できるが isValid は false になる（EC-04）', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({ items: [] });

    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.items).toEqual([]);
    expect(saved.value.totalRatioBp).toBe(0);
    expect(saved.value.isValid).toBe(false);
  });

  it('空明細のルールを読み出して配分計算に渡すと NO_CATEGORIES を返す', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    await repository.save({ items: [] });
    const loaded = await repository.load();
    expect(loaded.ok).toBe(true);
    if (!loaded.ok || loaded.value === null) return;

    const allocation = computeAllocation(300_000, toRuleItemInputs(loaded.value));
    expect(allocation.ok).toBe(false);
    if (allocation.ok) return;
    expect(allocation.error.code).toBe('NO_CATEGORIES');
  });

  it('全カテゴリー削除後の状態を保存すると空明細になる', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const base: Category[] = [
      {
        id: 'only',
        name: '生活費',
        kind: 'LIVING',
        colorHex: '#123456',
        iconKey: null,
        ratioBp: BP_TOTAL,
        minAmountYen: null,
        maxAmountYen: null,
        sortOrder: 0,
        isArchived: false,
        archivedAt: null,
        createdAt: '2026-09-01T00:00:00.000Z',
        updatedAt: '2026-09-01T00:00:00.000Z',
      },
    ];
    const deleted = deleteCategory(base, 'only');
    expect(deleted.ok).toBe(true);
    if (!deleted.ok) return;

    const saved = await repository.save({
      items: toDefaultRuleItems(deleted.value.categories),
    });
    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.items).toEqual([]);
    expect(saved.value.isValid).toBe(false);
  });
});

describe('DefaultRuleRepository - ストレージ障害と壊れたデータ', () => {
  it('書き込み失敗は STORAGE_WRITE_FAILED を返す（EC-18・例外を投げない）', async () => {
    const repository = new DefaultRuleRepository(new FailingStorageDriver('put'), testContext());
    const saved = await repository.save({ items: VALID_ITEMS });

    expect(saved.ok).toBe(false);
    if (saved.ok) return;
    expect(saved.error.code).toBe('STORAGE_WRITE_FAILED');
    expect(saved.error.message).toContain('空き容量');
  });

  it('読み出し失敗は STORAGE_READ_FAILED を返す', async () => {
    const repository = new DefaultRuleRepository(new FailingStorageDriver('get'), testContext());
    const loaded = await repository.load();

    expect(loaded.ok).toBe(false);
    if (loaded.ok) return;
    expect(loaded.error.code).toBe('STORAGE_READ_FAILED');
  });

  it('削除失敗は STORAGE_WRITE_FAILED を返す', async () => {
    const repository = new DefaultRuleRepository(new FailingStorageDriver('delete'), testContext());
    const deleted = await repository.delete();

    expect(deleted.ok).toBe(false);
    if (deleted.ok) return;
    expect(deleted.error.code).toBe('STORAGE_WRITE_FAILED');
  });

  it('存在確認の失敗は STORAGE_READ_FAILED を返す', async () => {
    const repository = new DefaultRuleRepository(new FailingStorageDriver('has'), testContext());
    const exists = await repository.exists();

    expect(exists.ok).toBe(false);
    if (exists.ok) return;
    expect(exists.error.code).toBe('STORAGE_READ_FAILED');
  });

  it('保存データが壊れていると STORAGE_CORRUPTED を返す', async () => {
    const driver = new MemoryStorageDriver();
    const repository = new DefaultRuleRepository(driver, testContext());

    for (const broken of [{ nope: true }, [], 'string', 42]) {
      await driver.put(DEFAULT_RULE_KEY, broken);
      const loaded = await repository.load();
      expect(loaded.ok).toBe(false);
      if (loaded.ok) continue;
      expect(loaded.error.code).toBe('STORAGE_CORRUPTED');
    }
  });

  it('明細が不正なデータは STORAGE_CORRUPTED を返す', async () => {
    const driver = new MemoryStorageDriver();
    const repository = new DefaultRuleRepository(driver, testContext());
    await driver.put(DEFAULT_RULE_KEY, {
      ruleSetId: 'r1',
      schemaVersion: SCHEMA_VERSION,
      items: [{ categoryId: 'a', categoryName: 'A', ratioBp: 99_999, sortOrder: 0 }],
    });

    const loaded = await repository.load();
    expect(loaded.ok).toBe(false);
    if (loaded.ok) return;
    expect(loaded.error.code).toBe('STORAGE_CORRUPTED');
    expect(loaded.error.details).toMatchObject({ reason: 'INVALID_RATIO' });
  });

  it('未来のスキーマバージョンは UNSUPPORTED_SCHEMA_VERSION を返す（NFR-07）', async () => {
    const driver = new MemoryStorageDriver();
    const repository = new DefaultRuleRepository(driver, testContext());
    await driver.put(DEFAULT_RULE_KEY, {
      ruleSetId: 'r1',
      schemaVersion: SCHEMA_VERSION + 1,
      items: [],
    });

    const loaded = await repository.load();
    expect(loaded.ok).toBe(false);
    if (loaded.ok) return;
    expect(loaded.error.code).toBe('UNSUPPORTED_SCHEMA_VERSION');
  });

  it('壊れたデータの上書き保存はできる（復旧経路を塞がない）', async () => {
    const driver = new MemoryStorageDriver();
    const repository = new DefaultRuleRepository(driver, testContext());
    await driver.put(DEFAULT_RULE_KEY, { nope: true });

    const saved = await repository.save({ items: VALID_ITEMS });
    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.isValid).toBe(true);
  });
});

describe('toDefaultRuleItems / toRuleItemInputs', () => {
  it('アーカイブ済みカテゴリーを明細から除外する（EC-19）', () => {
    const context = { now: () => '2026-09-04T00:00:00.000Z', generateId: () => 'x' };
    const added = addCategory([], { name: '生活費', ratioBp: BP_TOTAL }, context);
    expect(added.ok).toBe(true);
    if (!added.ok) return;
    const deleted = deleteCategory(added.value.categories, 'x', undefined, context);
    expect(deleted.ok).toBe(true);
    if (!deleted.ok) return;

    expect(listCategories(deleted.value.categories, { includeArchived: true })).toHaveLength(1);
    expect(toDefaultRuleItems(deleted.value.categories)).toEqual([]);
  });

  it('カテゴリーの上下限が明細と配分入力に引き継がれる', async () => {
    const repository = new DefaultRuleRepository(new MemoryStorageDriver(), testContext());
    const saved = await repository.save({
      items: [
        {
          categoryId: 'living',
          categoryName: '生活費',
          colorHex: '#123456',
          ratioBp: BP_TOTAL,
          sortOrder: 0,
          minAmountYen: 50_000,
          maxAmountYen: 200_000,
        },
      ],
    });
    expect(saved.ok).toBe(true);
    if (!saved.ok) return;

    expect(toRuleItemInputs(saved.value)[0]).toEqual({
      categoryId: 'living',
      ratioBp: BP_TOTAL,
      sortOrder: 0,
      minAmountYen: 50_000,
      maxAmountYen: 200_000,
    });
  });
});

describe('IndexedDbStorageDriver（実 IndexedDB API での往復）', () => {
  let driver: IndexedDbStorageDriver;

  beforeEach(() => {
    // テストごとに独立した IndexedDB インスタンスを使う。
    const factory = new IDBFactory() as unknown as IDBFactory;
    driver = new IndexedDbStorageDriver('test-db', 'app-state', 1, factory);
  });

  it('IndexedDB が利用可能と判定される', () => {
    expect(driver.isAvailable()).toBe(true);
  });

  it('put した値を get で取り出せる', async () => {
    await driver.put('key', { hello: '世界', n: 42 });

    expect(await driver.get('key')).toEqual({ hello: '世界', n: 42 });
  });

  it('存在しないキーは null を返す', async () => {
    expect(await driver.get('missing')).toBeNull();
  });

  it('has で存在を確認でき、delete で削除できる', async () => {
    await driver.put('key', 1);
    expect(await driver.has('key')).toBe(true);

    expect(await driver.delete('key')).toBe(true);
    expect(await driver.has('key')).toBe(false);
    expect(await driver.delete('key')).toBe(false);
  });

  it('リポジトリ経由でルールを保存・読み出し・削除できる', async () => {
    const repository = new DefaultRuleRepository(driver, testContext());

    const saved = await repository.save({ items: VALID_ITEMS });
    expect(saved.ok).toBe(true);
    if (!saved.ok) return;
    expect(saved.value.isValid).toBe(true);

    const loaded = await repository.load();
    expect(loaded.ok).toBe(true);
    if (!loaded.ok) return;
    expect(loaded.value).toEqual(saved.value);

    const deleted = await repository.delete();
    expect(deleted.ok).toBe(true);
    if (!deleted.ok) return;
    expect(deleted.value).toBe(true);

    const afterDelete = await repository.load();
    expect(afterDelete.ok).toBe(true);
    if (!afterDelete.ok) return;
    expect(afterDelete.value).toBeNull();
  });

  it('接続を閉じたあとでも再度アクセスできる', async () => {
    await driver.put('key', 'value');
    await driver.close();

    expect(await driver.get('key')).toBe('value');
  });

  it('IndexedDB が無い環境では isAvailable が false になる', () => {
    const unavailable = new IndexedDbStorageDriver('db', 'store', 1, undefined);

    expect(unavailable.isAvailable()).toBe(false);
  });
});
