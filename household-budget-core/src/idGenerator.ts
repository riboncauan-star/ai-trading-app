/**
 * ユニークID生成ユーティリティ。
 * ブラウザ・Node.js のいずれでも動作するよう、`crypto.randomUUID` が
 * 利用可能な場合はそれを使用し、利用不可の環境ではフォールバック実装を用いる。
 * 特定のUIフレームワークやライブラリには依存しない。
 */
export function generateId(): string {
  const cryptoObj = (globalThis as { crypto?: Crypto }).crypto;
  if (cryptoObj && typeof cryptoObj.randomUUID === "function") {
    return cryptoObj.randomUUID();
  }
  // フォールバック: crypto.randomUUID が使えない環境向けの簡易ID生成。
  const randomPart = Math.random().toString(36).slice(2, 10);
  const timePart = Date.now().toString(36);
  return `id-${timePart}-${randomPart}`;
}
