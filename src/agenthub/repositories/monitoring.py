"""SQLite persistence for agent run and tool execution monitoring."""

from datetime import UTC, datetime
from pathlib import Path

import aiosqlite

from agenthub.domain.models import ToolEvent


class MonitoringRepository:
    """Persist auditable run and tool lifecycle events."""

    def __init__(self, database_path: Path) -> None:
        self._database_path = database_path

    async def initialize(self) -> None:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self._database_path) as db:
            await db.executescript(
                """
                CREATE TABLE IF NOT EXISTS agenthub_runs (
                    run_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    error TEXT
                );
                CREATE TABLE IF NOT EXISTS agenthub_tool_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL,
                    conversation_id TEXT NOT NULL,
                    tool_call_id TEXT,
                    tool_name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    input_json TEXT,
                    output_preview TEXT,
                    error TEXT,
                    started_at TEXT NOT NULL,
                    completed_at TEXT,
                    FOREIGN KEY (run_id) REFERENCES agenthub_runs(run_id)
                );
                CREATE INDEX IF NOT EXISTS idx_tool_events_run
                    ON agenthub_tool_events(run_id, id);
                """
            )
            await db.commit()

    async def start_run(self, run_id: str, conversation_id: str) -> None:
        async with aiosqlite.connect(self._database_path) as db:
            await db.execute(
                """
                INSERT INTO agenthub_runs
                    (run_id, conversation_id, status, started_at)
                VALUES (?, ?, 'running', ?)
                """,
                (run_id, conversation_id, _now()),
            )
            await db.commit()

    async def finish_run(self, run_id: str, *, error: str | None = None) -> None:
        status = "failed" if error else "completed"
        async with aiosqlite.connect(self._database_path) as db:
            await db.execute(
                """
                UPDATE agenthub_runs
                SET status = ?, completed_at = ?, error = ?
                WHERE run_id = ?
                """,
                (status, _now(), error, run_id),
            )
            if error:
                await db.execute(
                    """
                    UPDATE agenthub_tool_events
                    SET status = 'failed', completed_at = ?, error = ?
                    WHERE run_id = ? AND status = 'running'
                    """,
                    (_now(), error, run_id),
                )
            await db.commit()

    async def start_tool(
        self,
        *,
        run_id: str,
        conversation_id: str,
        tool_name: str,
        tool_call_id: str | None,
        input_json: str | None,
    ) -> int:
        async with aiosqlite.connect(self._database_path) as db:
            cursor = await db.execute(
                """
                INSERT INTO agenthub_tool_events (
                    run_id, conversation_id, tool_call_id, tool_name, status,
                    input_json, started_at
                ) VALUES (?, ?, ?, ?, 'running', ?, ?)
                """,
                (run_id, conversation_id, tool_call_id, tool_name, input_json, _now()),
            )
            await db.commit()
            return int(cursor.lastrowid)

    async def finish_tool(
        self,
        *,
        run_id: str,
        tool_call_id: str | None,
        tool_name: str,
        output_preview: str,
    ) -> None:
        query = """
            UPDATE agenthub_tool_events
            SET status = 'completed', output_preview = ?, completed_at = ?
            WHERE id = (
                SELECT id FROM agenthub_tool_events
                WHERE run_id = ? AND tool_name = ?
                    AND ((tool_call_id = ?) OR (tool_call_id IS NULL AND ? IS NULL))
                    AND status = 'running'
                ORDER BY id DESC LIMIT 1
            )
        """
        async with aiosqlite.connect(self._database_path) as db:
            await db.execute(
                query,
                (output_preview[:1_000], _now(), run_id, tool_name, tool_call_id, tool_call_id),
            )
            await db.commit()

    async def list_tool_events(self, run_id: str) -> list[ToolEvent]:
        async with aiosqlite.connect(self._database_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM agenthub_tool_events WHERE run_id = ? ORDER BY id",
                (run_id,),
            )
            rows = await cursor.fetchall()
        return [ToolEvent.model_validate(dict(row)) for row in rows]


def _now() -> str:
    return datetime.now(UTC).isoformat()
