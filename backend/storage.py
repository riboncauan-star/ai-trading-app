from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


class MarketDataRepository:
    def __init__(self, database_path: Path):
        self.database_path = database_path
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(
            self.database_path,
            check_same_thread=False,
        )
        self._connection.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        self._configure()
        self._create_tables()

    def _configure(self) -> None:
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL;")
            self._connection.execute("PRAGMA synchronous=NORMAL;")
            self._connection.execute("PRAGMA foreign_keys=ON;")
            self._connection.commit()

    def _create_tables(self) -> None:
        with self._lock:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS candles_1m (
                    start_time INTEGER PRIMARY KEY,
                    close_time INTEGER NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    confirmed INTEGER NOT NULL DEFAULT 1,
                    source TEXT NOT NULL,
                    exchange TEXT NOT NULL,
                    instrument TEXT NOT NULL,
                    last_updated_at TEXT NOT NULL,
                    stored_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS derivatives_metrics_1m (
                    minute_bucket INTEGER PRIMARY KEY,
                    funding_rate REAL,
                    open_interest REAL,
                    next_funding_time INTEGER,
                    source TEXT NOT NULL,
                    observed_at TEXT NOT NULL,
                    stored_at TEXT NOT NULL
                );
                """
            )
            self._connection.commit()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def upsert_confirmed_candle(self, candle: dict[str, Any]) -> None:
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO candles_1m (
                    start_time,
                    close_time,
                    open,
                    high,
                    low,
                    close,
                    volume,
                    confirmed,
                    source,
                    exchange,
                    instrument,
                    last_updated_at,
                    stored_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(start_time) DO UPDATE SET
                    close_time = excluded.close_time,
                    open = excluded.open,
                    high = excluded.high,
                    low = excluded.low,
                    close = excluded.close,
                    volume = excluded.volume,
                    confirmed = excluded.confirmed,
                    source = excluded.source,
                    exchange = excluded.exchange,
                    instrument = excluded.instrument,
                    last_updated_at = excluded.last_updated_at,
                    stored_at = excluded.stored_at
                """,
                (
                    candle["start_time"],
                    candle["close_time"],
                    candle["open"],
                    candle["high"],
                    candle["low"],
                    candle["close"],
                    candle["volume"],
                    1 if candle["confirmed"] else 0,
                    candle["source"],
                    candle["exchange"],
                    candle["instrument"],
                    candle["last_updated_at"],
                    now_iso(),
                ),
            )
            self._connection.commit()

    def upsert_derivatives_metrics(self, snapshot: dict[str, Any]) -> None:
        with self._lock:
            self._connection.execute(
                """
                INSERT INTO derivatives_metrics_1m (
                    minute_bucket,
                    funding_rate,
                    open_interest,
                    next_funding_time,
                    source,
                    observed_at,
                    stored_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(minute_bucket) DO UPDATE SET
                    funding_rate = excluded.funding_rate,
                    open_interest = excluded.open_interest,
                    next_funding_time = excluded.next_funding_time,
                    source = excluded.source,
                    observed_at = excluded.observed_at,
                    stored_at = excluded.stored_at
                """,
                (
                    snapshot["minute_bucket"],
                    snapshot.get("funding_rate"),
                    snapshot.get("open_interest"),
                    snapshot.get("next_funding_time"),
                    snapshot["source"],
                    snapshot["observed_at"],
                    now_iso(),
                ),
            )
            self._connection.commit()

    def fetch_confirmed_candles(self, limit: int | None = None) -> list[dict[str, Any]]:
        query = """
            SELECT
                start_time,
                close_time,
                open,
                high,
                low,
                close,
                volume,
                confirmed,
                source,
                exchange,
                instrument,
                last_updated_at,
                stored_at
            FROM candles_1m
            WHERE confirmed = 1
            ORDER BY start_time ASC
        """
        parameters: tuple[Any, ...] = ()
        if limit is not None:
            query = f"""
                SELECT * FROM (
                    {query}
                )
                ORDER BY start_time DESC
                LIMIT ?
            """
            parameters = (limit,)

        with self._lock:
            rows = self._connection.execute(query, parameters).fetchall()

        normalized_rows = [dict(row) for row in rows]
        if limit is not None:
            normalized_rows.sort(key=lambda row: row["start_time"])
        return normalized_rows

    def fetch_latest_derivatives_snapshot(self) -> dict[str, Any] | None:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT
                    minute_bucket,
                    funding_rate,
                    open_interest,
                    next_funding_time,
                    source,
                    observed_at,
                    stored_at
                FROM derivatives_metrics_1m
                ORDER BY minute_bucket DESC
                LIMIT 1
                """
            ).fetchone()

        return dict(row) if row else None

    def get_storage_status(self) -> dict[str, Any]:
        with self._lock:
            candle_stats = self._connection.execute(
                """
                SELECT
                    COUNT(*) AS total_candles,
                    MIN(start_time) AS earliest_start_time,
                    MAX(start_time) AS latest_start_time
                FROM candles_1m
                WHERE confirmed = 1
                """
            ).fetchone()
            metric_stats = self._connection.execute(
                """
                SELECT
                    COUNT(*) AS total_metric_snapshots,
                    MIN(minute_bucket) AS earliest_metric_minute,
                    MAX(minute_bucket) AS latest_metric_minute
                FROM derivatives_metrics_1m
                """
            ).fetchone()

        latest_metrics = self.fetch_latest_derivatives_snapshot()
        total_candles = int(candle_stats["total_candles"] or 0)
        coverage_days = total_candles / 1440 if total_candles else 0.0

        return {
            "databasePath": str(self.database_path),
            "confirmedCandles": {
                "count": total_candles,
                "earliestStartTime": candle_stats["earliest_start_time"],
                "latestStartTime": candle_stats["latest_start_time"],
                "approxCoverageDays": round(coverage_days, 3),
            },
            "derivativesMetrics": {
                "count": int(metric_stats["total_metric_snapshots"] or 0),
                "earliestMinuteBucket": metric_stats["earliest_metric_minute"],
                "latestMinuteBucket": metric_stats["latest_metric_minute"],
                "latestSnapshot": latest_metrics,
            },
        }
