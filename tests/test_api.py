from pathlib import Path

from fastapi.testclient import TestClient

from agenthub.agent.service import AgentReply, AgentService
from agenthub.api.app import create_app
from agenthub.config import Settings
from agenthub.repositories.data import CompanyDataRepository
from agenthub.repositories.monitoring import MonitoringRepository

ROOT = Path(__file__).parents[1]


class FakeAgentService:
    def __init__(self) -> None:
        self.initialized = False

    async def initialize(self) -> None:
        self.initialized = True

    async def chat(self, message: str, conversation_id: str | None) -> AgentReply:
        return AgentReply(
            conversation_id=conversation_id or "generated",
            run_id="run-test",
            message=f"Received: {message}",
            tool_events=[],
        )

    async def tool_events(self, run_id: str) -> list:
        del run_id
        return []


def settings(tmp_path: Path, *, api_key: str | None = None) -> Settings:
    return Settings(
        _env_file=None,
        openai_api_key=api_key,
        database_path=tmp_path / "agenthub.db",
        documents_path=ROOT / "data/company_documents.json",
        tasks_path=ROOT / "data/tasks.json",
    )


def test_health_and_chat_with_fake_service(tmp_path: Path) -> None:
    fake = FakeAgentService()
    app = create_app(settings(tmp_path), fake)  # type: ignore[arg-type]

    with TestClient(app) as client:
        health = client.get("/health")
        response = client.post(
            "/api/chat",
            json={"message": "Hello", "conversation_id": "conversation-test"},
        )

    assert fake.initialized
    assert health.status_code == 200
    assert health.json()["openai_configured"] is False
    assert response.status_code == 200
    assert response.json()["run_id"] == "run-test"
    assert response.json()["message"] == "Received: Hello"


def test_chat_validation_rejects_empty_message(tmp_path: Path) -> None:
    app = create_app(settings(tmp_path), FakeAgentService())  # type: ignore[arg-type]

    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": ""})

    assert response.status_code == 422


def test_missing_key_returns_safe_configuration_error(tmp_path: Path) -> None:
    app_settings = settings(tmp_path)
    service = AgentService(
        app_settings,
        CompanyDataRepository(app_settings.documents_path, app_settings.tasks_path),
        MonitoringRepository(app_settings.database_path),
    )
    app = create_app(app_settings, service)

    with TestClient(app) as client:
        response = client.post("/api/chat", json={"message": "Find my tasks"})

    assert response.status_code == 503
    assert response.json()["code"] == "openai_not_configured"
    assert "API_KEY" in response.json()["message"]
