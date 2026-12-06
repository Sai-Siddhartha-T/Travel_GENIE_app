from __future__ import annotations

import json
from pathlib import Path
import sqlite3
from typing import Any
from uuid import uuid4


class EvaluationStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(path) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS case_results (
                    case_key TEXT NOT NULL,
                    framework TEXT NOT NULL,
                    scenario_id TEXT NOT NULL,
                    result_json TEXT NOT NULL,
                    PRIMARY KEY (case_key, framework, scenario_id)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS provider_attempts (
                    attempt_id TEXT PRIMARY KEY,
                    case_key TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    framework TEXT NOT NULL,
                    scenario_id TEXT NOT NULL,
                    model TEXT NOT NULL,
                    attempt_number INTEGER NOT NULL,
                    state TEXT NOT NULL,
                    request_count INTEGER NOT NULL DEFAULT 0,
                    details_json TEXT
                )
            """)

    def get_case(self, case_key: str, framework: str, scenario_id: str) -> dict[str, Any] | None:
        with sqlite3.connect(self.path) as db:
            row = db.execute(
                "SELECT result_json FROM case_results "
                "WHERE case_key = ? AND framework = ? AND scenario_id = ?",
                (case_key, framework, scenario_id),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def save_case(
        self, case_key: str, framework: str, scenario_id: str, result: dict[str, Any]
    ) -> None:
        with sqlite3.connect(self.path) as db:
            db.execute(
                """
                INSERT INTO case_results(case_key, framework, scenario_id, result_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(case_key, framework, scenario_id)
                DO UPDATE SET result_json = excluded.result_json
                """,
                (case_key, framework, scenario_id, json.dumps(result, sort_keys=True)),
            )

    def delete_case(self, case_key: str, framework: str, scenario_id: str) -> None:
        with sqlite3.connect(self.path) as db:
            db.execute(
                "DELETE FROM case_results WHERE case_key = ? AND framework = ? AND scenario_id = ?",
                (case_key, framework, scenario_id),
            )

    def unresolved_attempts(
        self, case_key: str, framework: str, scenario_id: str
    ) -> list[str]:
        with sqlite3.connect(self.path) as db:
            rows = db.execute(
                "SELECT attempt_id FROM provider_attempts "
                "WHERE case_key = ? AND framework = ? AND scenario_id = ? "
                "AND state IN ('started', 'completed', 'unknown')",
                (case_key, framework, scenario_id),
            ).fetchall()
        return [row[0] for row in rows]

    def mark_unknown(self, attempt_ids: list[str]) -> None:
        if not attempt_ids:
            return
        with sqlite3.connect(self.path) as db:
            db.executemany(
                "UPDATE provider_attempts SET state = 'unknown' WHERE attempt_id = ?",
                [(attempt_id,) for attempt_id in attempt_ids],
            )

    def begin_attempt(
        self,
        case_key: str,
        provider: str,
        framework: str,
        scenario_id: str,
        model: str,
        attempt_number: int,
    ) -> str:
        attempt_id = str(uuid4())
        with sqlite3.connect(self.path) as db:
            db.execute(
                """
                INSERT INTO provider_attempts(
                    attempt_id, case_key, provider, framework, scenario_id,
                    model, attempt_number, state
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 'started')
                """,
                (
                    attempt_id, case_key, provider, framework, scenario_id,
                    model, attempt_number,
                ),
            )
        return attempt_id

    def finish_attempt(
        self,
        attempt_id: str,
        *,
        request_count: int,
        details: dict[str, Any],
    ) -> None:
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE provider_attempts SET state = 'completed', "
                "request_count = ?, details_json = ? WHERE attempt_id = ?",
                (request_count, json.dumps(details, sort_keys=True), attempt_id),
            )

    def request_counts(self, case_key: str, provider: str) -> dict[str, int]:
        with sqlite3.connect(self.path) as db:
            rows = db.execute(
                "SELECT model, SUM(request_count) FROM provider_attempts "
                "WHERE case_key = ? AND provider = ? GROUP BY model",
                (case_key, provider),
            ).fetchall()
        return {model: count for model, count in rows}
