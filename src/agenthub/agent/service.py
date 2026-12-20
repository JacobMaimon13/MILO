"""Application service that executes the central agent."""

import logging
from dataclasses import dataclass
from uuid import uuid4

from agents import Runner, SQLiteSession

from agenthub.agent.core import build_agent
from agenthub.agent.hooks import MonitoringHooks
from agenthub.config import Settings
from agenthub.domain.models import ToolEvent
from agenthub.integrations.drive import DriveAdapter
from agenthub.integrations.errors import IntegrationNotConfiguredError
from agenthub.integrations.factory import build_drive_adapter, build_gmail_adapter
from agenthub.integrations.gmail import GmailAdapter
from agenthub.integrations.whatsapp import WhatsAppAdapter
from agenthub.repositories.data import CompanyDataRepository
from agenthub.repositories.monitoring import MonitoringRepository
from agenthub.services.knowledge import KnowledgeService
from agenthub.services.tasks import TaskService
from agenthub.tools.company_tools import AgentContext

logger = logging.getLogger(__name__)


class AgentConfigurationError(RuntimeError):
    """Raised when a live agent request cannot be configured."""


class AgentExecutionError(RuntimeError):
    """Raised when the model or agent runtime fails."""


@dataclass(frozen=True)
class AgentReply:
    conversation_id: str
    run_id: str
    message: str
    tool_events: list[ToolEvent]


class AgentService:
    """Coordinate model execution, tools, memory, and monitoring."""

    def __init__(
        self,
        settings: Settings,
        data_repository: CompanyDataRepository,
        monitoring_repository: MonitoringRepository,
    ) -> None:
        self._settings = settings
        self._monitoring = monitoring_repository
        self._knowledge = KnowledgeService(data_repository)
        self._tasks = TaskService(data_repository)
        self._whatsapp = WhatsAppAdapter(
            access_token=settings.whatsapp_access_token,
            phone_number_id=settings.whatsapp_phone_number_id,
            api_version=settings.whatsapp_api_version,
            database_path=settings.database_path,
        )

    async def initialize(self) -> None:
        """Create application-owned database tables."""

        await self._monitoring.initialize()
        await self._whatsapp.initialize()

    @property
    def whatsapp(self) -> WhatsAppAdapter:
        """Return the WhatsApp adapter used by webhook routes."""

        return self._whatsapp

    async def chat(self, message: str, conversation_id: str | None = None) -> AgentReply:
        """Run one conversational turn and return correlated tool activity."""

        if not self._settings.is_openai_configured:
            raise AgentConfigurationError(
                "OPENAI_API_KEY is not configured. Copy .env.example to .env and add your key."
            )

        conversation_id = conversation_id or str(uuid4())
        run_id = str(uuid4())
        await self._monitoring.start_run(run_id, conversation_id)

        context = AgentContext(
            conversation_id=conversation_id,
            run_id=run_id,
            knowledge=self._knowledge,
            tasks=self._tasks,
            gmail=self._optional_gmail(),
            drive=self._optional_drive(),
            whatsapp=self._whatsapp,
        )
        session = SQLiteSession(conversation_id, str(self._settings.database_path))

        try:
            result = await Runner.run(
                build_agent(self._settings),
                message,
                context=context,
                session=session,
                hooks=MonitoringHooks(self._monitoring),
                max_turns=self._settings.max_agent_turns,
            )
        except Exception as exc:
            logger.exception("Agent run %s failed", run_id)
            await self._monitoring.finish_run(run_id, error=type(exc).__name__)
            raise AgentExecutionError("The agent could not complete this request.") from exc

        await self._monitoring.finish_run(run_id)
        events = await self._monitoring.list_tool_events(run_id)
        return AgentReply(
            conversation_id=conversation_id,
            run_id=run_id,
            message=str(result.final_output),
            tool_events=events,
        )

    async def tool_events(self, run_id: str) -> list[ToolEvent]:
        """Return persisted events for a run."""

        return await self._monitoring.list_tool_events(run_id)

    def _optional_gmail(self) -> GmailAdapter | None:
        if not self._settings.is_google_configured:
            return None
        try:
            return build_gmail_adapter(self._settings)
        except IntegrationNotConfiguredError:
            return None

    def _optional_drive(self) -> DriveAdapter | None:
        if not self._settings.is_google_configured:
            return None
        try:
            return build_drive_adapter(self._settings)
        except IntegrationNotConfiguredError:
            return None
