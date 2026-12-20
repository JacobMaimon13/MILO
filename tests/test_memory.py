from pathlib import Path

import pytest
from agents import SQLiteSession


@pytest.mark.asyncio
async def test_sqlite_session_persists_conversation_items(tmp_path: Path) -> None:
    database = tmp_path / "memory.db"
    first_request = SQLiteSession("conversation-1", database)
    await first_request.add_items([{"role": "user", "content": "Remember Project Atlas."}])

    later_request = SQLiteSession("conversation-1", database)
    items = await later_request.get_items()

    assert items == [{"role": "user", "content": "Remember Project Atlas."}]
