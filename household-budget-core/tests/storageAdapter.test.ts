import {
  createInMemoryStorageAdapter,
  getDefaultStorageAdapter,
} from '../src/storageAdapter';

describe('createInMemoryStorageAdapter', () => {
  it('setItem/getItem/removeItemで値を保持・削除できる', () => {
    const storage = createInMemoryStorageAdapter();
    expect(storage.getItem('key')).toBeNull();

    storage.setItem('key', 'value');
    expect(storage.getItem('key')).toBe('value');

    storage.removeItem('key');
    expect(storage.getItem('key')).toBeNull();
  });

  it('複数インスタンスは状態を共有しない', () => {
    const a = createInMemoryStorageAdapter();
    const b = createInMemoryStorageAdapter();
    a.setItem('key', 'a-value');
    expect(b.getItem('key')).toBeNull();
  });
});

describe('getDefaultStorageAdapter', () => {
  it('localStorageが利用可能な環境ではそれを返す(jsdom環境)', () => {
    const storage = getDefaultStorageAdapter();
    storage.setItem('household-budget-test-key', 'v1');
    expect(window.localStorage.getItem('household-budget-test-key')).toBe('v1');
    storage.removeItem('household-budget-test-key');
  });

  it('localStorageが利用不可な場合はメモリフォールバックを返す', () => {
    const original = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
    delete (globalThis as { localStorage?: unknown }).localStorage;

    try {
      const storage = getDefaultStorageAdapter();
      storage.setItem('fallback-key', 'fallback-value');
      expect(storage.getItem('fallback-key')).toBe('fallback-value');
    } finally {
      if (original) {
        Object.defineProperty(globalThis, 'localStorage', original);
      }
    }
  });
});
