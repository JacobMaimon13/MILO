import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from agenthub.repositories.data import CompanyDataRepository
from agenthub.services.knowledge import KnowledgeService
from agenthub.services.tasks import TaskService
from agenthub.tools.company_tools import (
    AgentContext,
    retrieve_company_tasks,
    search_company_documents,
    search_gmail,
)

ROOT = Path(__file__).parents[1]


def context() -> SimpleNamespace:
    repository = CompanyDataRepository(
        ROOT / "data/company_documents.json",
        ROOT / "data/tasks.json",
    )
    agent_context = AgentContext(
        conversation_id="conversation-test",
        run_id="run-test",
        knowledge=KnowledgeService(repository),
        tasks=TaskService(repository),
    )
    return SimpleNamespace(context=agent_context)


def test_document_tool_has_generated_strict_schema() -> None:
    schema = search_company_documents.params_json_schema

    assert schema["type"] == "object"
    assert "query" in schema["properties"]
    assert search_company_documents.name == "search_company_documents"
    assert search_gmail.name == "search_gmail"


@pytest.mark.asyncio
async def test_document_tool_returns_serialized_matches() -> None:
    result = await search_company_documents.__wrapped__(context(), "phishing incident")
    payload = json.loads(result)

    assert payload[0]["document_id"] == "DOC-IT-001"


@pytest.mark.asyncio
async def test_task_tool_returns_filtered_tasks() -> None:
    result = await retrieve_company_tasks.__wrapped__(
        context(),
        assignee="Avery Chen",
        limit=10,
    )
    payload = json.loads(result)

    assert {task["id"] for task in payload} == {"TASK-101", "TASK-104"}
