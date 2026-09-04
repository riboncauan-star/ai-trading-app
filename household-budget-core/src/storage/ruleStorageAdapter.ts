/**
 * ============================================================================
 * ストレージアダプタ抽象化 (Storage Adapter Abstraction)
 * ============================================================================
 * Module3(ルール永続化モジュール)が実際の永続化手段(localStorage等)に
 * 直接依存しないようにするための抽象インターフェース。
 *
 * ASSUMPTION(技術スタック選定書が未提供のため暫定採用):
 * 採用永続化方式は「ブラウザの localStorage」とする。理由:
 *   - 保存するデータ(デフォルトルール = カテゴリー名+割合の配列)は
 *     小規模な構造化データであり、同期APIで十分に扱える。
 *   - IndexedDBのような非同期API・スキーマ管理・トランザクションは
 *     このデータ規模には過剰であり、UI層の実装を不必要に複雑化させる。
 *将来的に IndexedDB 等へ移行する場合は、`RuleStorageAdapter` を実装する
 * 新しいアダプタ(例: createIndexedDbAdapter)を追加し、
 * `rulePersistence.ts` の呼び出し側でアダプタを差し替えるだけで移行できる。
 */

/**
 * 永続化バックエンドが満たすべき最小限のインターフェース。
 * `window.localStorage` のAPIサブセットと互換性を持つ。
 */
export interface RuleStorageAdapter {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

/** ストレージ関連のエラー(利用不可・アクセス失敗など)。 */
export class StorageUnavailableError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "StorageUnavailableError";
  }
}

/**
 * ブラウザの `localStorage` をラップした `RuleStorageAdapter` を生成する。
 * `localStorage` が利用できない実行環境(SSR・Node.js等で明示的な
 * アダプタが渡されない場合)では `StorageUnavailableError` を投げる。
 *
 * @example
 * ```ts
 * const adapter = createLocalStorageAdapter();
 * saveDefaultRules(rules, adapter);
 * ```
 */
export function createLocalStorageAdapter(): RuleStorageAdapter {
  const globalLocalStorage = (
    globalThis as { localStorage?: RuleStorageAdapter }
  ).localStorage;

  if (!globalLocalStorage) {
    throw new StorageUnavailableError(
      "localStorage が利用できない実行環境です。ブラウザ環境で実行するか、" +
        "createMemoryStorageAdapter() 等の代替アダプタを明示的に渡してください。"
    );
  }

  return {
    getItem: (key) => globalLocalStorage.getItem(key),
    setItem: (key, value) => globalLocalStorage.setItem(key, value),
    removeItem: (key) => globalLocalStorage.removeItem(key),
  };
}

/**
 * インメモリの `RuleStorageAdapter` を生成する。
 * 主に単体テストや、localStorage が利用できない環境向けのフォールバックとして使用する。
 * プロセス(ページ)が終了すると内容は失われる(永続化されない)。
 *
 * @example
 * ```ts
 * const adapter = createMemoryStorageAdapter();
 * saveDefaultRules(rules, adapter);
 * const loaded = loadDefaultRules(adapter);
 * ```
 */
export function createMemoryStorageAdapter(): RuleStorageAdapter {
  const store = new Map<string, string>();
  return {
    getItem: (key) => store.get(key) ?? null,
    setItem: (key, value) => {
      store.set(key, value);
    },
    removeItem: (key) => {
      store.delete(key);
    },
  };
}
