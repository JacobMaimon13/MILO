from datetime import date
from pathlib import Path

import pytest

from agenthub.domain.models import TaskPriority, TaskStatus
from agenthub.repositories.data import CompanyDataRepository
from agenthub.services.knowledge import KnowledgeService
from agenthub.services.tasks import TaskService

ROOT = Path(__file__).parents[1]


@pytest.fixture
def repository() -> CompanyDataRepository:
    return CompanyDataRepository(
        ROOT / "data/company_documents.json",
        ROOT / "data/tasks.json",
    )


def test_document_search_ranks_relevant_policy(repository: CompanyDataRepository) -> None:
    matches = KnowledgeService(repository).search("remote work manager approval")

    assert matches
    assert matches[0].document_id == "DOC-HR-001"
    assert "Remote Work" in matches[0].title


def test_document_search_applies_department(repository: CompanyDataRepository) -> None:
    matches = KnowledgeService(repository).search("approval", department="Finance")

    assert [match.document_id for match in matches] == ["DOC-FIN-001"]


def test_document_search_rejects_empty_terms(repository: CompanyDataRepository) -> None:
    with pytest.raises(ValueError, match="meaningful"):
        KnowledgeService(repository).search("the and of")


def test_task_filters_compose_and_sort(repository: CompanyDataRepository) -> None:
    tasks = TaskService(repository).retrieve(
        assignee="Avery Chen",
        status=TaskStatus.TODO,
        priority=TaskPriority.HIGH,
        due_before=date(2026, 12, 31),
    )

    assert [task.id for task in tasks] == ["TASK-104"]


def test_tasks_are_sorted_by_priority_then_due_date(
    repository: CompanyDataRepository,
) -> None:
    tasks = TaskService(repository).retrieve(limit=4)

    assert tasks[0].priority == TaskPriority.CRITICAL
    assert tasks[1].priority == TaskPriority.HIGH
    assert tasks[1].due_date <= tasks[2].due_date
