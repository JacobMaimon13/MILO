"""Typed domain and API models."""

from datetime import date, datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class TaskStatus(StrEnum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"


class TaskPriority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CompanyDocument(BaseModel):
    id: str
    title: str
    department: str
    content: str
    updated_at: date
    source: str


class DocumentMatch(BaseModel):
    document_id: str
    title: str
    department: str
    snippet: str
    source: str
    score: float


class CompanyTask(BaseModel):
    id: str
    title: str
    description: str
    assignee: str
    status: TaskStatus
    priority: TaskPriority
    due_date: date
    project: str


class ToolEvent(BaseModel):
    id: int
    run_id: str
    conversation_id: str
    tool_call_id: str | None = None
    tool_name: str
    status: str
    input_json: str | None = None
    output_preview: str | None = None
    error: str | None = None
    started_at: datetime
    completed_at: datetime | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8_000)
    conversation_id: str | None = Field(default=None, min_length=1, max_length=128)


class ChatResponse(BaseModel):
    conversation_id: str
    run_id: str
    message: str
    tool_events: list[ToolEvent] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    version: str
    openai_configured: bool
    gmail_configured: bool = False
    drive_configured: bool = False
    whatsapp_configured: bool = False


class IntegrationStatus(BaseModel):
    gmail_configured: bool
    drive_configured: bool
    whatsapp_configured: bool
    google_credentials_present: bool
    google_token_present: bool


class ErrorResponse(BaseModel):
    code: str
    message: str
