"""Task retrieval and filtering service."""

from datetime import date

from agenthub.domain.models import CompanyTask, TaskPriority, TaskStatus
from agenthub.repositories.data import CompanyDataRepository

_PRIORITY_ORDER = {
    TaskPriority.CRITICAL: 0,
    TaskPriority.HIGH: 1,
    TaskPriority.MEDIUM: 2,
    TaskPriority.LOW: 3,
}


class TaskService:
    """Query fictional company tasks with composable typed filters."""

    def __init__(self, repository: CompanyDataRepository) -> None:
        self._repository = repository

    def retrieve(
        self,
        *,
        status: TaskStatus | None = None,
        assignee: str | None = None,
        priority: TaskPriority | None = None,
        due_before: date | None = None,
        project: str | None = None,
        limit: int = 20,
    ) -> list[CompanyTask]:
        if not 1 <= limit <= 50:
            raise ValueError("Limit must be between 1 and 50.")

        tasks = self._repository.tasks()
        if status:
            tasks = [task for task in tasks if task.status == status]
        if assignee:
            tasks = [task for task in tasks if task.assignee.casefold() == assignee.casefold()]
        if priority:
            tasks = [task for task in tasks if task.priority == priority]
        if due_before:
            tasks = [task for task in tasks if task.due_date <= due_before]
        if project:
            project_term = project.casefold()
            tasks = [task for task in tasks if project_term in task.project.casefold()]

        return sorted(
            tasks,
            key=lambda task: (_PRIORITY_ORDER[task.priority], task.due_date, task.id),
        )[:limit]
