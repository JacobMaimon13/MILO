from pathlib import Path

import pytest

from agenthub.config import Settings
from agenthub.repositories.data import CompanyDataRepository, DataRepositoryError


def test_settings_are_safe_without_api_key(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_path=tmp_path / "agenthub.db",
    )

    assert settings.is_openai_configured is False
    assert settings.openai_model == "gpt-4.1-mini"


def test_settings_recognize_non_empty_api_key() -> None:
    settings = Settings(_env_file=None, openai_api_key="test-key")

    assert settings.is_openai_configured is True


def test_repository_reports_missing_data(tmp_path: Path) -> None:
    repository = CompanyDataRepository(
        tmp_path / "missing-documents.json",
        tmp_path / "missing-tasks.json",
    )

    with pytest.raises(DataRepositoryError, match="not found"):
        repository.documents()
