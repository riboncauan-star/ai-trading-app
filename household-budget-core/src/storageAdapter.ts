/**
 * ルール永続化モジュールが利用するストレージの抽象化。
 *
 * --- 採用した永続化方式 (設計判断) ---
 * 前フェーズの「技術スタック選定書」が未提供だったため、本セッションでは
 * 永続化方式として `localStorage` を採用した (README.md も参照)。
 * 理由:
 *   - 保存対象(デフォルトルール = カテゴリー名と割合の小さなJSON)は
 *     数KB程度に収まり、IndexedDBのような非同期・スキーマ管理コストは不要。
 *   - 同期APIのため、UI層からの呼び出しインターフェースを単純化できる。
 *   - ブラウザ実行環境であればフレームワークを問わず利用可能。
 *
 * ただし `localStorage` に直接依存すると SSR/Node/テスト環境で壊れるため、
 * `StorageAdapter` インターフェースで抽象化し、
 *   - ブラウザ環境では `window.localStorage` を自動的に利用
 *   - 利用不可な環境ではプロセス内メモリのフォールバックストレージを利用
 *   - テストでは任意の `StorageAdapter` 実装を注入可能
 * という構成にしている。将来 IndexedDB 等へ切り替える場合も、この
 * インターフェースを満たす別実装を用意するだけで済む。
 */

/** key-value 形式の同期ストレージに対する最小インターフェース。 */
export interface StorageAdapter {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

/** テスト・SSR/Node環境向けのメモリ内ストレージ実装。 */
export function createInMemoryStorageAdapter(): StorageAdapter {
  const store = new Map<string, string>();
  return {
    getItem(key) {
      return store.has(key) ? store.get(key)! : null;
    },
    setItem(key, value) {
      store.set(key, value);
    },
    removeItem(key) {
      store.delete(key);
    },
  };
}

let fallbackSingleton: StorageAdapter | null = null;

function getFallbackAdapter(): StorageAdapter {
  if (!fallbackSingleton) {
    fallbackSingleton = createInMemoryStorageAdapter();
  }
  return fallbackSingleton;
}

/**
 * 実行環境に応じたデフォルトの `StorageAdapter` を返す。
 * `window.localStorage` (または `globalThis.localStorage`) が利用可能で
 * あればそれを使用し、利用不可であればプロセス内メモリにフォールバックする。
 */
export function getDefaultStorageAdapter(): StorageAdapter {
  try {
    const candidate = (globalThis as unknown as { localStorage?: StorageAdapter })
      .localStorage;
    if (
      candidate &&
      typeof candidate.getItem === 'function' &&
      typeof candidate.setItem === 'function' &&
      typeof candidate.removeItem === 'function'
    ) {
      return candidate;
    }
  } catch {
    // localStorage へのアクセス自体が例外を投げる環境(一部のプライベート
    // ブラウジングモード等)向けに、フォールバックへ処理を継続する。
  }
  return getFallbackAdapter();
}
