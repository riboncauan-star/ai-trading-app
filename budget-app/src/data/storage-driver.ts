/**
 * 永続化ドライバ（設計書 §4.4「永続化を差し替え可能にする設計上の担保」）
 *
 * 採用した永続化方式は **IndexedDB**（設計書 §4.2）。ただしプラットフォーム未確定
 * （前提 A-01/A-02）を踏まえ、ドメイン層とリポジトリは `StorageDriver` という
 * 最小のキー・バリュー境界にのみ依存させる。これにより IndexedDB / SQLite /
 * HTTP へ差し替えても上位層を書き換える必要がない。
 *
 * Dexie.js 等のラッパーは採用せず、標準 IndexedDB API を直接使う。
 * ランタイム依存をゼロに保ち、フレームワークに依存しない要件を満たすため。
 */

/**
 * キー・バリュー型の永続化境界。
 * 実装は非同期に統一する（IndexedDB が非同期 API であるため）。
 */
export interface StorageDriver {
  /** 値を取得する。キーが存在しなければ `null`。 */
  get<T>(key: string): Promise<T | null>;
  /** 値を保存する（既存キーは上書き）。 */
  put<T>(key: string, value: T): Promise<void>;
  /** 値を削除する。削除対象が存在した場合のみ `true`。 */
  delete(key: string): Promise<boolean>;
  /** キーの存在を確認する。 */
  has(key: string): Promise<boolean>;
}

/** IndexedDB データベース名。 */
export const DB_NAME = 'budget-allocator';
/** IndexedDB スキーマバージョン。ストア構成を変える場合に上げる。 */
export const DB_VERSION = 1;
/** 単一のオブジェクトストア名。キーはアプリ側で明示指定する（out-of-line key）。 */
export const STORE_NAME = 'app-state';

/**
 * インメモリ実装。単体テストと、IndexedDB が使えない環境
 * （プライベートブラウジング・SSR）のフォールバックに使う。
 * プロセス終了で内容は失われる。
 */
export class MemoryStorageDriver implements StorageDriver {
  private readonly store = new Map<string, string>();

  async get<T>(key: string): Promise<T | null> {
    const raw = this.store.get(key);
    if (raw === undefined) return null;
    return JSON.parse(raw) as T;
  }

  async put<T>(key: string, value: T): Promise<void> {
    // 構造化クローンではなく JSON を経由させ、保存後に呼び出し側が
    // オブジェクトを変更しても永続内容が変わらないことを保証する。
    this.store.set(key, JSON.stringify(value));
  }

  async delete(key: string): Promise<boolean> {
    return this.store.delete(key);
  }

  async has(key: string): Promise<boolean> {
    return this.store.has(key);
  }

  /** テスト用。全件破棄する。 */
  clear(): void {
    this.store.clear();
  }
}

/**
 * IndexedDB 実装（本番既定）。
 *
 * 単一ストアのキー・バリューとして使う。設計書が求める
 * 「明細更新とログ追記のアトミック性」は、より上位で 1 キーの
 * オブジェクトとしてまとめて書き込むことで担保する（1 回の put が
 * IndexedDB のトランザクション境界と一致する）。
 */
export class IndexedDbStorageDriver implements StorageDriver {
  private dbPromise: Promise<IDBDatabase> | null = null;

  constructor(
    private readonly dbName: string = DB_NAME,
    private readonly storeName: string = STORE_NAME,
    private readonly version: number = DB_VERSION,
    /** テストや非ブラウザ環境で `indexedDB` 実装を注入する。 */
    private readonly indexedDbFactory: IDBFactory | undefined = globalThis.indexedDB,
  ) {}

  /** この環境で IndexedDB が利用可能かを返す。 */
  isAvailable(): boolean {
    return this.indexedDbFactory !== undefined;
  }

  async get<T>(key: string): Promise<T | null> {
    const db = await this.open();
    return new Promise<T | null>((resolve, reject) => {
      const transaction = db.transaction(this.storeName, 'readonly');
      const request = transaction.objectStore(this.storeName).get(key);
      request.onsuccess = () => {
        resolve((request.result as T | undefined) ?? null);
      };
      request.onerror = () => reject(request.error ?? new Error('IndexedDB get failed'));
    });
  }

  async put<T>(key: string, value: T): Promise<void> {
    const db = await this.open();
    return new Promise<void>((resolve, reject) => {
      const transaction = db.transaction(this.storeName, 'readwrite');
      transaction.objectStore(this.storeName).put(value, key);
      transaction.oncomplete = () => resolve();
      transaction.onabort = () =>
        reject(transaction.error ?? new Error('IndexedDB transaction aborted'));
      transaction.onerror = () => reject(transaction.error ?? new Error('IndexedDB put failed'));
    });
  }

  async delete(key: string): Promise<boolean> {
    const existed = await this.has(key);
    if (!existed) return false;
    const db = await this.open();
    return new Promise<boolean>((resolve, reject) => {
      const transaction = db.transaction(this.storeName, 'readwrite');
      transaction.objectStore(this.storeName).delete(key);
      transaction.oncomplete = () => resolve(true);
      transaction.onabort = () =>
        reject(transaction.error ?? new Error('IndexedDB transaction aborted'));
      transaction.onerror = () => reject(transaction.error ?? new Error('IndexedDB delete failed'));
    });
  }

  async has(key: string): Promise<boolean> {
    const db = await this.open();
    return new Promise<boolean>((resolve, reject) => {
      const transaction = db.transaction(this.storeName, 'readonly');
      const request = transaction.objectStore(this.storeName).count(key);
      request.onsuccess = () => resolve(request.result > 0);
      request.onerror = () => reject(request.error ?? new Error('IndexedDB count failed'));
    });
  }

  /** 保持している接続を閉じる。テストの後片付けや明示的な解放に使う。 */
  async close(): Promise<void> {
    if (this.dbPromise === null) return;
    const db = await this.dbPromise;
    db.close();
    this.dbPromise = null;
  }

  /** データベース接続を開く（初回のみ。以降は同じ Promise を再利用）。 */
  private open(): Promise<IDBDatabase> {
    if (this.dbPromise !== null) return this.dbPromise;
    const factory = this.indexedDbFactory;
    if (factory === undefined) {
      return Promise.reject(new Error('IndexedDB is not available in this environment'));
    }

    this.dbPromise = new Promise<IDBDatabase>((resolve, reject) => {
      const request = factory.open(this.dbName, this.version);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains(this.storeName)) {
          db.createObjectStore(this.storeName);
        }
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error ?? new Error('IndexedDB open failed'));
      request.onblocked = () => reject(new Error('IndexedDB open blocked by another connection'));
    }).catch((error: unknown) => {
      // 失敗した接続を保持し続けると以降ずっと失敗するためリセットする。
      this.dbPromise = null;
      throw error;
    });

    return this.dbPromise;
  }
}

/**
 * 実行環境に応じて既定のドライバを選ぶ。
 * IndexedDB が使えなければインメモリへフォールバックする（この場合データは永続しない）。
 */
export function createDefaultStorageDriver(): StorageDriver {
  const driver = new IndexedDbStorageDriver();
  return driver.isAvailable() ? driver : new MemoryStorageDriver();
}
