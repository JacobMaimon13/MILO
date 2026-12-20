"""Official WhatsApp Cloud API adapter and inbound message store."""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite
import httpx

from agenthub.integrations.errors import IntegrationError, IntegrationNotConfiguredError

_PHONE_PATTERN = re.compile(r"^\+?[1-9]\d{7,14}$")


class WhatsAppAdapter:
    """Send WhatsApp text messages and persist inbound webhook events."""

    def __init__(
        self,
        *,
        access_token: str | None,
        phone_number_id: str | None,
        api_version: str,
        database_path: Path,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._access_token = access_token.strip() if access_token else None
        self._phone_number_id = phone_number_id.strip() if phone_number_id else None
        self._api_version = api_version
        self._database_path = database_path
        self._http_client = http_client

    @property
    def is_configured(self) -> bool:
        return bool(self._access_token and self._phone_number_id)

    async def initialize(self) -> None:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self._database_path) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS agenthub_whatsapp_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    wa_message_id TEXT,
                    from_number TEXT NOT NULL,
                    body TEXT NOT NULL,
                    received_at TEXT NOT NULL
                )
                """
            )
            await db.commit()

    async def send_text(self, to: str, body: str) -> dict[str, str]:
        if not self.is_configured:
            raise IntegrationNotConfiguredError(
                "WhatsApp is not configured. Add WHATSAPP_ACCESS_TOKEN "
                "and WHATSAPP_PHONE_NUMBER_ID."
            )
        recipient = _normalize_phone(to)
        text = body.strip()
        if not text:
            raise ValueError("WhatsApp message body must not be empty.")
        if len(text) > 4_096:
            raise ValueError("WhatsApp message body must be 4096 characters or fewer.")

        url = (
            f"https://graph.facebook.com/{self._api_version}/"
            f"{self._phone_number_id}/messages"
        )
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": recipient,
            "type": "text",
            "text": {"preview_url": False, "body": text},
        }
        headers = {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/json",
        }
        client = self._http_client or httpx.AsyncClient(timeout=15)
        try:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
        except Exception as exc:
            raise IntegrationError("WhatsApp message could not be sent.") from exc
        finally:
            if self._http_client is None:
                await client.aclose()

        message_id = ""
        messages = data.get("messages") or []
        if messages:
            message_id = str(messages[0].get("id", ""))
        return {"status": "sent", "to": recipient, "message_id": message_id}

    async def store_inbound(self, payload: dict[str, Any]) -> int:
        stored = 0
        for entry in payload.get("entry", []) or []:
            for change in entry.get("changes", []) or []:
                value = change.get("value", {})
                for message in value.get("messages", []) or []:
                    body = _message_body(message)
                    if not body:
                        continue
                    await self._insert_message(
                        wa_message_id=str(message.get("id", "")),
                        from_number=str(message.get("from", "")),
                        body=body,
                    )
                    stored += 1
        return stored

    async def list_recent(self, *, limit: int = 10) -> list[dict[str, str]]:
        if not 1 <= limit <= 20:
            raise ValueError("Limit must be between 1 and 20.")
        async with aiosqlite.connect(self._database_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                """
                SELECT wa_message_id, from_number, body, received_at
                FROM agenthub_whatsapp_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
        return [
            {
                "message_id": str(row["wa_message_id"] or ""),
                "from": str(row["from_number"]),
                "body": str(row["body"]),
                "received_at": str(row["received_at"]),
            }
            for row in rows
        ]

    async def _insert_message(self, *, wa_message_id: str, from_number: str, body: str) -> None:
        async with aiosqlite.connect(self._database_path) as db:
            await db.execute(
                """
                INSERT INTO agenthub_whatsapp_messages
                    (wa_message_id, from_number, body, received_at)
                VALUES (?, ?, ?, ?)
                """,
                (wa_message_id, from_number, body[:4_096], datetime.now(UTC).isoformat()),
            )
            await db.commit()


def verify_webhook_signature(app_secret: str, body: bytes, header: str | None) -> bool:
    """Validate Meta's X-Hub-Signature-256 header."""

    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(header.removeprefix("sha256="), expected)


def _normalize_phone(value: str) -> str:
    cleaned = value.strip().replace(" ", "").replace("-", "")
    if not _PHONE_PATTERN.fullmatch(cleaned):
        raise ValueError("WhatsApp recipient must be an international phone number.")
    return cleaned.lstrip("+")


def _message_body(message: dict[str, Any]) -> str:
    if message.get("type") == "text":
        return str(message.get("text", {}).get("body", "")).strip()
    return ""
