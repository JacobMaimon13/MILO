"""HTTP routes for AgentHub."""

import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse

from agenthub.agent.service import AgentService
from agenthub.config import Settings
from agenthub.domain.models import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    IntegrationStatus,
    ToolEvent,
)
from agenthub.integrations.whatsapp import WhatsAppAdapter, verify_webhook_signature

router = APIRouter()


def get_agent_service(request: Request) -> AgentService:
    return request.app.state.agent_service


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_whatsapp(request: Request) -> WhatsAppAdapter:
    return request.app.state.whatsapp


AgentServiceDependency = Annotated[AgentService, Depends(get_agent_service)]
SettingsDependency = Annotated[Settings, Depends(get_app_settings)]
WhatsAppDependency = Annotated[WhatsAppAdapter, Depends(get_whatsapp)]


@router.get("/health", response_model=HealthResponse, tags=["system"])
async def health(settings: SettingsDependency) -> HealthResponse:
    google_ready = settings.is_google_configured
    return HealthResponse(
        status="ok",
        version="0.1.0",
        openai_configured=settings.is_openai_configured,
        gmail_configured=google_ready,
        drive_configured=google_ready,
        whatsapp_configured=settings.is_whatsapp_configured,
    )


@router.get("/api/integrations", response_model=IntegrationStatus, tags=["system"])
async def integrations(settings: SettingsDependency) -> IntegrationStatus:
    google_ready = settings.is_google_configured
    return IntegrationStatus(
        gmail_configured=google_ready,
        drive_configured=google_ready,
        whatsapp_configured=settings.is_whatsapp_configured,
        google_credentials_present=settings.google_credentials_path.exists(),
        google_token_present=settings.google_token_path.exists(),
    )


@router.post("/api/chat", response_model=ChatResponse, tags=["agent"])
async def chat(payload: ChatRequest, service: AgentServiceDependency) -> ChatResponse:
    reply = await service.chat(payload.message, payload.conversation_id)
    return ChatResponse(
        conversation_id=reply.conversation_id,
        run_id=reply.run_id,
        message=reply.message,
        tool_events=reply.tool_events,
    )


@router.get(
    "/api/runs/{run_id}/tools",
    response_model=list[ToolEvent],
    tags=["monitoring"],
)
async def tool_events(run_id: str, service: AgentServiceDependency) -> list[ToolEvent]:
    return await service.tool_events(run_id)


@router.get("/webhooks/whatsapp", tags=["whatsapp"])
async def verify_whatsapp_webhook(
    settings: SettingsDependency,
    hub_mode: str | None = Query(default=None, alias="hub.mode"),
    hub_verify_token: str | None = Query(default=None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(default=None, alias="hub.challenge"),
) -> PlainTextResponse:
    expected = settings.whatsapp_verify_token
    if (
        hub_mode == "subscribe"
        and expected
        and hub_verify_token == expected
        and hub_challenge is not None
    ):
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="WhatsApp webhook verification failed.")


@router.post("/webhooks/whatsapp", tags=["whatsapp"])
async def receive_whatsapp_webhook(
    request: Request,
    settings: SettingsDependency,
    whatsapp: WhatsAppDependency,
) -> dict[str, int | str]:
    body = await request.body()
    if settings.whatsapp_app_secret:
        signature = request.headers.get("X-Hub-Signature-256")
        if not verify_webhook_signature(settings.whatsapp_app_secret, body, signature):
            raise HTTPException(status_code=403, detail="Invalid WhatsApp signature.")
    payload = json.loads(body or b"{}")
    stored = await whatsapp.store_inbound(payload)
    return {"status": "received", "stored": stored}
