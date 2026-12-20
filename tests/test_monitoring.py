from pathlib import Path

import pytest

from agenthub.repositories.monitoring import MonitoringRepository


@pytest.mark.asyncio
async def test_monitoring_records_tool_lifecycle(tmp_path: Path) -> None:
    repository = MonitoringRepository(tmp_path / "events.db")
    await repository.initialize()
    await repository.start_run("run-1", "conversation-1")
    await repository.start_tool(
        run_id="run-1",
        conversation_id="conversation-1",
        tool_name="search_company_documents",
        tool_call_id="call-1",
        input_json='{"query":"leave"}',
    )
    await repository.finish_tool(
        run_id="run-1",
        tool_call_id="call-1",
        tool_name="search_company_documents",
        output_preview="result",
    )
    await repository.finish_run("run-1")

    events = await repository.list_tool_events("run-1")

    assert len(events) == 1
    assert events[0].status == "completed"
    assert events[0].output_preview == "result"
    assert events[0].completed_at is not None


@pytest.mark.asyncio
async def test_failed_run_closes_running_tools(tmp_path: Path) -> None:
    repository = MonitoringRepository(tmp_path / "events.db")
    await repository.initialize()
    await repository.start_run("run-2", "conversation-2")
    await repository.start_tool(
        run_id="run-2",
        conversation_id="conversation-2",
        tool_name="retrieve_company_tasks",
        tool_call_id=None,
        input_json=None,
    )

    await repository.finish_run("run-2", error="TimeoutError")
    events = await repository.list_tool_events("run-2")

    assert events[0].status == "failed"
    assert events[0].error == "TimeoutError"
