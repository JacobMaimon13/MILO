"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from agenthub.agent.service import AgentService
from agenthub.api.errors import register_error_handlers
from agenthub.api.routes import router
from agenthub.config import Settings, get_settings
from agenthub.integrations.factory import build_whatsapp_adapter
from agenthub.repositories.data import CompanyDataRepository
from agenthub.repositories.monitoring import MonitoringRepository


def create_app(
    settings: Settings | None = None,
    agent_service: AgentService | None = None,
) -> FastAPI:
    """Create an application with replaceable dependencies for testing."""

    settings = settings or get_settings()
    service = agent_service or AgentService(
        settings,
        CompanyDataRepository(settings.documents_path, settings.tasks_path),
        MonitoringRepository(settings.database_path),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logging.basicConfig(
            level=getattr(logging, settings.log_level.upper(), logging.INFO),
            format="%(asctime)s %(levelname)s %(name)s %(message)s",
        )
        await app.state.agent_service.initialize()
        await app.state.whatsapp.initialize()
        yield

    app = FastAPI(
        title="MILO · My Intelligent Life Organizer API",
        version="0.1.0",
        description="My Intelligent Life Organizer API.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.agent_service = service
    app.state.whatsapp = getattr(service, "whatsapp", None) or build_whatsapp_adapter(
        settings
    )
    app.include_router(router)
    register_error_handlers(app)
    return app


app = create_app()
