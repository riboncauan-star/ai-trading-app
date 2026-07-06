import { SYMBOLS } from "./constants";
import type { Symbol } from "./types";

export function clamp(value: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, value));
}

export function numberOr(value: unknown, fallback: number): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

export function hashString(text: string): string {
  let hash = 2166136261;
  for (let i = 0; i < text.length; i += 1) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return (hash >>> 0).toString(16).padStart(8, "0");
}

export function seededRandom(seedText: string): () => number {
  let state = parseInt(hashString(seedText).slice(0, 8), 16) || 1;
  return function next() {
    state ^= state << 13;
    state ^= state >>> 17;
    state ^= state << 5;
    return (state >>> 0) / 4294967296;
  };
}

export function formatPrice(value: number, symbol: Symbol): string {
  if (!Number.isFinite(value)) return "-";
  return `${symbol.currency}${value.toLocaleString("ja-JP", {
    minimumFractionDigits: symbol.decimals,
    maximumFractionDigits: symbol.decimals,
  })}`;
}

export function formatDateTime(value: unknown): string {
  if (value === null || value === undefined || value === "") return "-";
  const timestamp = Number.isFinite(Number(value)) ? Number(value) : Date.parse(String(value));
  if (!Number.isFinite(timestamp)) return "-";
  return new Date(timestamp).toLocaleString("ja-JP");
}

export function normalizePrice(value: number, symbol: Symbol): string {
  return numberOr(value, symbol.base).toFixed(symbol.decimals);
}

export function detectSymbolFromFileName(name: string): string {
  const normalized = String(name || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  if (normalized.includes("XAUEUR")) return "XAUEUR";
  const match = SYMBOLS.find(
    (symbol) => normalized.includes(symbol.id) || normalized.includes(symbol.name.replace(/[^A-Z0-9]/g, "")),
  );
  return match ? match.id : "XAUEUR";
}
