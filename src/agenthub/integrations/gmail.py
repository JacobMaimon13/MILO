"""Read-only Gmail adapter using the official Gmail API."""

from __future__ import annotations

import base64
from email.utils import parsedate_to_datetime
from typing import Any, Protocol

from agenthub.integrations.errors import IntegrationError


class GmailClient(Protocol):
    """Minimal Gmail API surface used by the adapter."""

    def list_messages(self, query: str, limit: int) -> list[dict[str, Any]]:
        """Return message metadata for a Gmail search query."""

    def get_message(self, message_id: str) -> dict[str, Any]:
        """Return one message payload."""


class GoogleGmailClient:
    """Official Gmail API client wrapper."""

    def __init__(self, service: Any) -> None:
        self._service = service

    def list_messages(self, query: str, limit: int) -> list[dict[str, Any]]:
        response = (
            self._service.users()
            .messages()
            .list(userId="me", q=query, maxResults=limit)
            .execute()
        )
        return list(response.get("messages", []))

    def get_message(self, message_id: str) -> dict[str, Any]:
        return (
            self._service.users()
            .messages()
            .get(userId="me", id=message_id, format="full")
            .execute()
        )


class GmailAdapter:
    """Search and read Gmail messages with bounded results."""

    def __init__(self, client: GmailClient) -> None:
        self._client = client

    def search(self, query: str, *, limit: int = 5) -> list[dict[str, str]]:
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Gmail query must not be empty.")
        if not 1 <= limit <= 10:
            raise ValueError("Limit must be between 1 and 10.")
        try:
            messages = self._client.list_messages(cleaned, limit)
            return [self._summarize(self._client.get_message(item["id"])) for item in messages]
        except Exception as exc:
            raise IntegrationError("Gmail search failed.") from exc

    def read(self, message_id: str) -> dict[str, str]:
        cleaned = message_id.strip()
        if not cleaned:
            raise ValueError("Message ID must not be empty.")
        try:
            return self._summarize(self._client.get_message(cleaned), include_body=True)
        except Exception as exc:
            raise IntegrationError("Gmail message could not be read.") from exc

    def _summarize(self, payload: dict[str, Any], *, include_body: bool = False) -> dict[str, str]:
        headers = {
            item.get("name", "").lower(): item.get("value", "")
            for item in payload.get("payload", {}).get("headers", [])
        }
        summary = {
            "id": str(payload.get("id", "")),
            "thread_id": str(payload.get("threadId", "")),
            "from": headers.get("from", ""),
            "to": headers.get("to", ""),
            "subject": headers.get("subject", "(no subject)"),
            "date": _normalize_date(headers.get("date", "")),
            "snippet": str(payload.get("snippet", ""))[:400],
        }
        if include_body:
            summary["body"] = _extract_text(payload.get("payload", {}))[:2_000]
        return summary


def _normalize_date(value: str) -> str:
    if not value:
        return ""
    try:
        return parsedate_to_datetime(value).isoformat()
    except (TypeError, ValueError, IndexError):
        return value


def _extract_text(payload: dict[str, Any]) -> str:
    mime_type = payload.get("mimeType", "")
    data = payload.get("body", {}).get("data")
    if mime_type == "text/plain" and data:
        return _decode(data)
    for part in payload.get("parts", []) or []:
        text = _extract_text(part)
        if text:
            return text
    if data:
        return _decode(data)
    return ""


def _decode(data: str) -> str:
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")
