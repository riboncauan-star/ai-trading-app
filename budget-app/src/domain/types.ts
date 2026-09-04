/**
 * 共通型定義（設計書 §2.1「共通の型・表記規約」に対応）
 *
 * 金額は円の整数、割合は bp（basis point / 万分率）の整数で表現し、
 * 浮動小数を一切保持しない（NFR-03）。これにより float 誤差が原理的に発生しない。
 */

/** 金額（円）。常に整数。差額のみ負値を取り得る。 */
export type Yen = number;

/** 割合（bp / 万分率）。`10000 = 100.00%`、`1 = 0.01%`。 */
export type Bp = number;

/** 割合の合計値。`Σ ratioBp` はこの値に一致しなければ配分計算を実行しない。 */
export const BP_TOTAL = 10_000 as const;

/** 手取り金額の上限（設計書 FR-01 / EC-08）。 */
export const MAX_NET_INCOME_YEN = 999_999_999 as const;

/** カテゴリー名の文字数上限（設計書 §2.4）。 */
export const CATEGORY_NAME_MAX_LENGTH = 20 as const;

/** ルールセット名の文字数上限（設計書 §2.5）。 */
export const RULE_SET_NAME_MAX_LENGTH = 30 as const;

/** 永続化スキーマの現行バージョン（設計書 NFR-07 / `AppSettings.schema_version`）。 */
export const SCHEMA_VERSION = 1 as const;

/**
 * 端数処理方式（設計書 §2.3 `AppSettings.rounding_policy`）。
 *
 * - `LARGEST_REMAINDER`: 最大剰余法。v1 で実装する唯一の方式（EC-03）。
 * - `FLOOR_TO_FIRST`: 予約値。v1 では未実装で、指定すると
 *   `UNSUPPORTED_ROUNDING_POLICY` エラーを返す。
 */
export type RoundingPolicy = 'LARGEST_REMAINDER' | 'FLOOR_TO_FIRST';

/** 既定の端数処理方式（設計書 EC-03）。 */
export const DEFAULT_ROUNDING_POLICY: RoundingPolicy = 'LARGEST_REMAINDER';

/** 手動調整時の残額の扱い（設計書 FR-04）。次フェーズの `rebalance()` で使用する。 */
export type AdjustmentMode = 'AUTO_BALANCE' | 'WARN_DIFF';

/** カテゴリー種別（設計書 §2.4 `kind`）。集計と既定色の決定に使う。 */
export type CategoryKind =
  | 'LIVING'
  | 'SAVING'
  | 'INVESTMENT'
  | 'LEISURE'
  | 'RESERVE'
  | 'CUSTOM';

/**
 * 処理結果を表す判別可能ユニオン。
 *
 * 例外ではなく戻り値でエラーを表現する。UI 層は `if (!result.ok)` で
 * 分岐するだけで全異常系を扱える（try/catch 不要）。
 */
export type Result<T, E = DomainError> =
  | { readonly ok: true; readonly value: T }
  | { readonly ok: false; readonly error: E };

/** 成功の `Result` を生成する。 */
export function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

/** 失敗の `Result` を生成する。 */
export function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}

/**
 * エラーコード。UI 層はコードで分岐し、`message` はそのまま表示できる。
 * 末尾のコメントは対応する設計書のエッジケース ID。
 */
export type ErrorCode =
  // --- 配分計算モジュール ---
  /** 割合の合計が 10000bp でない。計算は実行されない（EC-01 / EC-02） */
  | 'RATIO_SUM_MISMATCH'
  /** 対象カテゴリーが 0 件（EC-04） */
  | 'NO_CATEGORIES'
  /** 手取り額が整数でない・負数・上限超過（EC-07 / EC-08） */
  | 'INVALID_NET_INCOME'
  /** ratioBp が整数でない、または 0..10000 の範囲外 */
  | 'INVALID_RATIO'
  /** 同一カテゴリー ID が重複している（§2.6 のユニーク制約） */
  | 'DUPLICATE_CATEGORY_ID'
  /** minAmountYen > maxAmountYen などの制約矛盾（EC-12） */
  | 'INVALID_AMOUNT_BOUNDS'
  /** v1 で未実装の端数処理方式が指定された（§2.3） */
  | 'UNSUPPORTED_ROUNDING_POLICY'
  /** 割合の合計が 0 のため 100% へ正規化できない */
  | 'CANNOT_NORMALIZE_ZERO_TOTAL'
  // --- カテゴリー CRUD モジュール ---
  /** カテゴリー名が空・空白のみ・上限文字数超過（§2.4） */
  | 'INVALID_CATEGORY_NAME'
  /** 未アーカイブ内でカテゴリー名が重複（EC-14） */
  | 'DUPLICATE_CATEGORY_NAME'
  /** colorHex が `#RRGGBB` 形式でない（§2.4） */
  | 'INVALID_COLOR_HEX'
  /** 指定 ID のカテゴリーが存在しない */
  | 'CATEGORY_NOT_FOUND'
  /** 既にアーカイブ済みのカテゴリーを再度削除しようとした */
  | 'CATEGORY_ALREADY_ARCHIVED'
  /** 再配分先に指定されたカテゴリーが無効（存在しない／アーカイブ済み／削除対象自身） */
  | 'INVALID_REDISTRIBUTION_TARGET'
  /** 並び替え指定が現在の未アーカイブ集合と一致しない */
  | 'INVALID_SORT_ORDER'
  // --- ルール永続化モジュール ---
  /** ストレージからの読み出しに失敗した */
  | 'STORAGE_READ_FAILED'
  /** ストレージへの書き込みに失敗した。容量超過を含む（EC-18） */
  | 'STORAGE_WRITE_FAILED'
  /** 保存済みデータが壊れている／スキーマが解釈できない */
  | 'STORAGE_CORRUPTED'
  /** 保存済みスキーマバージョンが未対応（NFR-07） */
  | 'UNSUPPORTED_SCHEMA_VERSION';

/**
 * 業務エラー。`message` は日本語のユーザー向け文言なのでそのまま表示できる。
 * `details` には UI の文言組み立てに必要な数値（不足 bp など）を入れる。
 */
export interface DomainError {
  readonly code: ErrorCode;
  readonly message: string;
  readonly details?: Readonly<Record<string, unknown>>;
}

/** `DomainError` を生成する。 */
export function createError(
  code: ErrorCode,
  message: string,
  details?: Readonly<Record<string, unknown>>,
): DomainError {
  return details === undefined ? { code, message } : { code, message, details };
}

/**
 * 警告コード。処理は成功しているが UI で利用者に伝えるべき状態を表す。
 * 「自動調整」＝値を書き換えた／「警告表示」＝値は変えず提示した、の区別に対応する。
 */
export type WarningCode =
  /** 割合の合計が 100% ではない。保存は許可されるが結果画面へは遷移させない（EC-01 / EC-02） */
  | 'RATIO_SUM_NOT_100'
  /** 手取りが 0 円のため全カテゴリーが 0 円になった（EC-06） */
  | 'ZERO_NET_INCOME'
  /** 未アーカイブが 1 件だけになったため割合を 10000bp に強制した（EC-05） */
  | 'SINGLE_CATEGORY_RATIO_FORCED'
  /** カテゴリーを論理削除（アーカイブ）した（EC-13） */
  | 'CATEGORY_ARCHIVED'
  /** 削除された割合を残存カテゴリーへ再配分した */
  | 'RATIO_REDISTRIBUTED'
  /** カテゴリー数が手取り額（円）を超えるため 0 円のカテゴリーが生じた */
  | 'CATEGORIES_EXCEED_NET_INCOME';

/** 業務警告。`categoryId` があれば該当行にバッジを出せる。 */
export interface DomainWarning {
  readonly code: WarningCode;
  readonly message: string;
  readonly categoryId?: string;
  readonly details?: Readonly<Record<string, unknown>>;
}

/** `DomainWarning` を生成する。 */
export function createWarning(
  code: WarningCode,
  message: string,
  options?: { readonly categoryId?: string; readonly details?: Readonly<Record<string, unknown>> },
): DomainWarning {
  const warning: { -readonly [K in keyof DomainWarning]: DomainWarning[K] } = { code, message };
  if (options?.categoryId !== undefined) warning.categoryId = options.categoryId;
  if (options?.details !== undefined) warning.details = options.details;
  return warning;
}
