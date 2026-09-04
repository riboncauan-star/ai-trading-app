/**
 * 主キー生成（設計書 §2.1「主キー = TEXT（ULID 26 文字）」）
 *
 * ULID を採用する理由は設計書の通り、オフラインで生成でき、
 * 文字列としてそのまま時系列ソートできるため。外部依存を持たないよう
 * 最小実装を内包する（Crockford Base32、48bit 時刻 + 80bit 乱数）。
 */

const CROCKFORD_BASE32 = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
const TIME_LENGTH = 10;
const RANDOM_LENGTH = 16;

/** 暗号乱数が使えればそれを、無ければ `Math.random` を使って乱数バイト列を得る。 */
function randomBytes(length: number): Uint8Array {
  const bytes = new Uint8Array(length);
  const cryptoObj = globalThis.crypto;
  if (cryptoObj !== undefined && typeof cryptoObj.getRandomValues === 'function') {
    cryptoObj.getRandomValues(bytes);
    return bytes;
  }
  for (let i = 0; i < length; i += 1) {
    bytes[i] = Math.floor(Math.random() * 256);
  }
  return bytes;
}

/** ミリ秒時刻を Crockford Base32 の 10 文字へエンコードする。 */
function encodeTime(timestampMs: number): string {
  let remaining = Math.floor(timestampMs);
  let out = '';
  for (let i = 0; i < TIME_LENGTH; i += 1) {
    out = CROCKFORD_BASE32[remaining % 32]! + out;
    remaining = Math.floor(remaining / 32);
  }
  return out;
}

/**
 * ULID を生成する（26 文字の大文字英数字）。
 *
 * 純粋関数ではないため、テストや再現性が必要な場面では
 * `MutationContext.generateId` を差し替えて決定的な ID を注入する。
 *
 * @param timestampMs 生成時刻。既定は現在時刻。
 */
export function createId(timestampMs: number = Date.now()): string {
  const bytes = randomBytes(RANDOM_LENGTH);
  let random = '';
  for (let i = 0; i < RANDOM_LENGTH; i += 1) {
    random += CROCKFORD_BASE32[bytes[i]! % 32]!;
  }
  return encodeTime(timestampMs) + random;
}
