import {
  DEFAULT_RULE_STORAGE_KEY,
  deleteDefaultRule,
  hasDefaultRule,
  loadDefaultRule,
  saveDefaultRule,
} from '../src/ruleStorage';
import { createInMemoryStorageAdapter, StorageAdapter } from '../src/storageAdapter';
import { Category } from '../src/types';

const FIXED_NOW = () => '2024-01-01T00:00:00.000Z';

function makeCategory(id: string, name: string, percentage: number): Category {
  return { id, name, percentage, createdAt: FIXED_NOW(), updatedAt: FIXED_NOW() };
}

let storage: StorageAdapter;

beforeEach(() => {
  // 各テストで独立したメモリストレージを注入し、テスト間の状態漏れを防ぐ。
  storage = createInMemoryStorageAdapter();
});

describe('saveDefaultRule / loadDefaultRule - 正常系', () => {
  it('保存したルールをそのまま読み込める(往復できる)', () => {
    const categories = [makeCategory('c1', '貯蓄', 40), makeCategory('c2', '生活費', 60)];

    const saveResult = saveDefaultRule(categories, { storage, now: FIXED_NOW });
    expect(saveResult.success).toBe(true);

    const loadResult = loadDefaultRule({ storage });
    expect(loadResult.success).toBe(true);
    if (!loadResult.success) return;

    expect(loadResult.data).toEqual({
      version: 1,
      categories,
      updatedAt: FIXED_NOW(),
    });
  });

  it('未保存の状態で読み込むと成功扱いで data: null を返す', () => {
    const result = loadDefaultRule({ storage });
    expect(result).toEqual({ success: true, data: null });
  });

  it('保存すると内部的にはJSON文字列としてキーに書き込まれる', () => {
    const categories = [makeCategory('c1', 'A', 100)];
    saveDefaultRule(categories, { storage, now: FIXED_NOW });
    const raw = storage.getItem(DEFAULT_RULE_STORAGE_KEY);
    expect(raw).not.toBeNull();
    expect(JSON.parse(raw!)).toMatchObject({ version: 1 });
  });
});

describe('saveDefaultRule - 割合合計100%制約違反', () => {
  it('割合合計が100%でない場合は保存されずエラーを返す', () => {
    const categories = [makeCategory('c1', 'A', 50), makeCategory('c2', 'B', 40)];
    const result = saveDefaultRule(categories, { storage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('PERCENTAGE_SUM_MISMATCH');

    // ストレージには何も書き込まれていないこと
    expect(storage.getItem(DEFAULT_RULE_STORAGE_KEY)).toBeNull();
  });

  it('カテゴリー0件の場合は保存されずエラーを返す', () => {
    const result = saveDefaultRule([], { storage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('EMPTY_CATEGORIES');
    expect(storage.getItem(DEFAULT_RULE_STORAGE_KEY)).toBeNull();
  });
});

describe('deleteDefaultRule', () => {
  it('保存済みのルールを削除すると、以後の読み込みはnullになる', () => {
    saveDefaultRule([makeCategory('c1', 'A', 100)], { storage });
    expect(hasDefaultRule({ storage })).toEqual({ success: true, data: true });

    const deleteResult = deleteDefaultRule({ storage });
    expect(deleteResult.success).toBe(true);

    const loadResult = loadDefaultRule({ storage });
    expect(loadResult).toEqual({ success: true, data: null });
    expect(hasDefaultRule({ storage })).toEqual({ success: true, data: false });
  });

  it('未保存の状態で削除してもエラーにならない', () => {
    const result = deleteDefaultRule({ storage });
    expect(result.success).toBe(true);
  });
});

describe('loadDefaultRule - 破損データのケース', () => {
  it('JSONとして解析できないデータはINVALID_STORED_DATAエラーになる', () => {
    storage.setItem(DEFAULT_RULE_STORAGE_KEY, '{ invalid json');
    const result = loadDefaultRule({ storage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_STORED_DATA');
  });

  it('必須フィールドが欠けたデータはINVALID_STORED_DATAエラーになる', () => {
    storage.setItem(DEFAULT_RULE_STORAGE_KEY, JSON.stringify({ foo: 'bar' }));
    const result = loadDefaultRule({ storage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('INVALID_STORED_DATA');
  });
});

describe('ストレージ利用不可のケース', () => {
  it('setItemが例外を投げる場合はSTORAGE_UNAVAILABLEエラーを返す', () => {
    const brokenStorage: StorageAdapter = {
      getItem: () => null,
      setItem: () => {
        throw new Error('quota exceeded');
      },
      removeItem: () => {},
    };
    const result = saveDefaultRule([makeCategory('c1', 'A', 100)], { storage: brokenStorage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('STORAGE_UNAVAILABLE');
  });

  it('getItemが例外を投げる場合、loadDefaultRuleはSTORAGE_UNAVAILABLEエラーを返す', () => {
    const brokenStorage: StorageAdapter = {
      getItem: () => {
        throw new Error('access denied');
      },
      setItem: () => {},
      removeItem: () => {},
    };
    const result = loadDefaultRule({ storage: brokenStorage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('STORAGE_UNAVAILABLE');
  });

  it('removeItemが例外を投げる場合、deleteDefaultRuleはSTORAGE_UNAVAILABLEエラーを返す', () => {
    const brokenStorage: StorageAdapter = {
      getItem: () => null,
      setItem: () => {},
      removeItem: () => {
        throw new Error('access denied');
      },
    };
    const result = deleteDefaultRule({ storage: brokenStorage });
    expect(result.success).toBe(false);
    if (!result.success) expect(result.error.code).toBe('STORAGE_UNAVAILABLE');
  });
});
