from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class AuditStore:
    def __init__(self, db_path: str | Path = "guardrail_logs.db") -> None:
        self.db_path = str(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scan_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    client_id TEXT NOT NULL,
                    endpoint TEXT NOT NULL,
                    prompt_sha256 TEXT NOT NULL,
                    prompt_preview TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    risk_score INTEGER NOT NULL,
                    severity TEXT NOT NULL,
                    rule_ids TEXT NOT NULL,
                    latency_ms REAL NOT NULL
                )
                """
            )
            conn.commit()

    def log_event(
        self,
        *,
        client_id: str,
        endpoint: str,
        raw_prompt: str,
        redacted_prompt: str,
        decision: str,
        risk_score: int,
        severity: str,
        rule_ids: List[str],
        latency_ms: float,
    ) -> int:
        prompt_hash = hashlib.sha256(raw_prompt.encode("utf-8")).hexdigest()
        preview = redacted_prompt.replace("\n", " ")[:120]
        created_at = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO scan_logs (
                    created_at, client_id, endpoint, prompt_sha256,
                    prompt_preview, decision, risk_score, severity,
                    rule_ids, latency_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    client_id,
                    endpoint,
                    prompt_hash,
                    preview,
                    decision,
                    risk_score,
                    severity,
                    json.dumps(rule_ids),
                    round(latency_ms, 2),
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def recent_logs(self, limit: int = 25) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scan_logs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["rule_ids"] = json.loads(item["rule_ids"])
                result.append(item)
            return result

    def stats(self) -> Dict[str, Any]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_scans,
                    SUM(CASE WHEN decision = 'BLOCK' THEN 1 ELSE 0 END) AS blocked_count,
                    SUM(CASE WHEN decision = 'FLAG' THEN 1 ELSE 0 END) AS flagged_count,
                    SUM(CASE WHEN decision = 'ALLOW' THEN 1 ELSE 0 END) AS allowed_count,
                    ROUND(AVG(latency_ms), 2) AS avg_latency_ms
                FROM scan_logs
                """
            ).fetchone()
            return {
                "total_scans": row["total_scans"] or 0,
                "blocked_count": row["blocked_count"] or 0,
                "flagged_count": row["flagged_count"] or 0,
                "allowed_count": row["allowed_count"] or 0,
                "avg_latency_ms": row["avg_latency_ms"] or 0.0,
            }