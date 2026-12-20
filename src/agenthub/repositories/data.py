"""Repositories for loading fictional company data."""

import json
from pathlib import Path

from pydantic import BaseModel, TypeAdapter, ValidationError

from agenthub.domain.models import CompanyDocument, CompanyTask


class DataRepositoryError(RuntimeError):
    """Raised when mock data cannot be loaded or validated."""


def _load_models[ModelT: BaseModel](path: Path, model: type[ModelT]) -> list[ModelT]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return TypeAdapter(list[model]).validate_python(payload)
    except FileNotFoundError as exc:
        raise DataRepositoryError(f"Data file not found: {path}") from exc
    except (OSError, json.JSONDecodeError, ValidationError) as exc:
        raise DataRepositoryError(f"Invalid data file: {path}") from exc


class CompanyDataRepository:
    """Read-only repository over local mock JSON files."""

    def __init__(self, documents_path: Path, tasks_path: Path) -> None:
        self._documents_path = documents_path
        self._tasks_path = tasks_path
        self._documents: list[CompanyDocument] | None = None
        self._tasks: list[CompanyTask] | None = None

    def documents(self) -> list[CompanyDocument]:
        if self._documents is None:
            self._documents = _load_models(self._documents_path, CompanyDocument)
        return list(self._documents)

    def tasks(self) -> list[CompanyTask]:
        if self._tasks is None:
            self._tasks = _load_models(self._tasks_path, CompanyTask)
        return list(self._tasks)
