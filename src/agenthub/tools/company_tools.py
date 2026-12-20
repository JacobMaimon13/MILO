"""OpenAI Agents SDK tools backed by local company services."""

import json
from dataclasses import dataclass
from datetime import date

from agents import RunContextWrapper, function_tool

from agenthub.domain.models import TaskPriority, TaskStatus
from agenthub.integrations.drive import DriveAdapter
from agenthub.integrations.errors import IntegrationError
from agenthub.integrations.gmail import GmailAdapter
from agenthub.integrations.whatsapp import WhatsAppAdapter
from agenthub.services.knowledge import KnowledgeService
from agenthub.services.tasks import TaskService


@dataclass(frozen=True)
class AgentContext:
    """Per-run dependencies and correlation identifiers."""

    conversation_id: str
    run_id: str
    knowledge: KnowledgeService
    tasks: TaskService
    gmail: GmailAdapter | None = None
    drive: DriveAdapter | None = None
    whatsapp: WhatsAppAdapter | None = None


@function_tool(timeout=10.0)
async def search_company_documents(
    context: RunContextWrapper[AgentContext],
    query: str,
    department: str | None = None,
    limit: int = 5,
) -> str:
    """Search internal company policies, procedures, and reference documents.

    Args:
        query: Natural-language keywords describing the information needed.
        department: Optional exact department filter, such as HR or IT.
        limit: Maximum number of ranked documents to return, from 1 to 10.
    """

    matches = context.context.knowledge.search(query, department=department, limit=limit)
    return json.dumps([match.model_dump(mode="json") for match in matches])


@function_tool(timeout=10.0)
async def retrieve_company_tasks(
    context: RunContextWrapper[AgentContext],
    status: TaskStatus | None = None,
    assignee: str | None = None,
    priority: TaskPriority | None = None,
    due_before: date | None = None,
    project: str | None = None,
    limit: int = 20,
) -> str:
    """Retrieve internal work tasks using optional filters.

    Args:
        status: Task state: todo, in_progress, blocked, or done.
        assignee: Exact employee display name.
        priority: Task priority: low, medium, high, or critical.
        due_before: Include tasks due on or before this ISO date.
        project: Case-insensitive project name fragment.
        limit: Maximum number of tasks to return, from 1 to 50.
    """

    tasks = context.context.tasks.retrieve(
        status=status,
        assignee=assignee,
        priority=priority,
        due_before=due_before,
        project=project,
        limit=limit,
    )
    return json.dumps([task.model_dump(mode="json") for task in tasks])


@function_tool(timeout=15.0)
async def search_gmail(
    context: RunContextWrapper[AgentContext],
    query: str,
    limit: int = 5,
) -> str:
    """Search the connected Gmail inbox with a Gmail query.

    Args:
        query: Gmail search query, such as from:alex is:unread.
        limit: Maximum number of messages to return, from 1 to 10.
    """

    if context.context.gmail is None:
        return _not_configured("Gmail")
    try:
        return json.dumps(context.context.gmail.search(query, limit=limit))
    except (IntegrationError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


@function_tool(timeout=15.0)
async def read_gmail_message(
    context: RunContextWrapper[AgentContext],
    message_id: str,
) -> str:
    """Read one Gmail message by ID.

    Args:
        message_id: Gmail message identifier returned by search_gmail.
    """

    if context.context.gmail is None:
        return _not_configured("Gmail")
    try:
        return json.dumps(context.context.gmail.read(message_id))
    except (IntegrationError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


@function_tool(timeout=15.0)
async def search_google_drive(
    context: RunContextWrapper[AgentContext],
    query: str,
    limit: int = 5,
) -> str:
    """Search Google Drive files by name or full text.

    Args:
        query: Keywords to find in Drive file names or contents.
        limit: Maximum number of files to return, from 1 to 10.
    """

    if context.context.drive is None:
        return _not_configured("Google Drive")
    try:
        return json.dumps(context.context.drive.search(query, limit=limit))
    except (IntegrationError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


@function_tool(timeout=15.0)
async def read_google_drive_file(
    context: RunContextWrapper[AgentContext],
    file_id: str,
) -> str:
    """Read metadata and a text preview of one Google Drive file.

    Args:
        file_id: Drive file identifier returned by search_google_drive.
    """

    if context.context.drive is None:
        return _not_configured("Google Drive")
    try:
        return json.dumps(context.context.drive.read(file_id))
    except (IntegrationError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


@function_tool(timeout=10.0)
async def list_whatsapp_messages(
    context: RunContextWrapper[AgentContext],
    limit: int = 10,
) -> str:
    """List recently received WhatsApp Cloud API messages.

    Args:
        limit: Maximum number of inbound messages to return, from 1 to 20.
    """

    if context.context.whatsapp is None:
        return _not_configured("WhatsApp")
    try:
        return json.dumps(await context.context.whatsapp.list_recent(limit=limit))
    except (IntegrationError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


@function_tool(timeout=15.0)
async def send_whatsapp_message(
    context: RunContextWrapper[AgentContext],
    to: str,
    body: str,
    confirm: bool = False,
) -> str:
    """Send a WhatsApp text message after the user explicitly requests it.

    Args:
        to: Recipient phone number in international format.
        body: Text message to send.
        confirm: Must be true only when the user explicitly asked to send.
    """

    if context.context.whatsapp is None:
        return _not_configured("WhatsApp")
    if not confirm:
        return json.dumps(
            {
                "error": "WhatsApp send was not confirmed. Ask the user to confirm before sending."
            }
        )
    try:
        return json.dumps(await context.context.whatsapp.send_text(to, body))
    except (IntegrationError, ValueError) as exc:
        return json.dumps({"error": str(exc)})


def _not_configured(name: str) -> str:
    return json.dumps({"error": f"{name} is not connected yet."})


COMPANY_TOOLS = [
    search_company_documents,
    retrieve_company_tasks,
    search_gmail,
    read_gmail_message,
    search_google_drive,
    read_google_drive_file,
    list_whatsapp_messages,
    send_whatsapp_message,
]
