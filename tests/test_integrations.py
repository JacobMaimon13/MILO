import hashlib
import hmac
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from agenthub.api.app import create_app
from agenthub.config import Settings
from agenthub.integrations.drive import DriveAdapter
from agenthub.integrations.gmail import GmailAdapter
from agenthub.integrations.whatsapp import WhatsAppAdapter, verify_webhook_signature
from agenthub.tools.company_tools import search_gmail, send_whatsapp_message

ROOT = Path(__file__).parents[1]


class FakeGmailClient:
    def list_messages(self, query: str, limit: int) -> list[dict[str, str]]:
        assert "invoice" in query
        return [{"id": "msg-1"}][:limit]

    def get_message(self, message_id: str) -> dict:
        return {
            "id": message_id,
            "threadId": "thread-1",
            "snippet": "Invoice attached",
            "payload": {
                "headers": [
                    {"name": "From", "value": "finance@example.com"},
                    {"name": "Subject", "value": "Invoice"},
                    {"name": "Date", "value": "Wed, 16 Dec 2026 10:00:00 +0000"},
                ],
                "mimeType": "text/plain",
                "body": {"data": "SW52b2ljZSBib2R5"},
            },
        }


class FakeDriveClient:
    def list_files(self, query: str, limit: int) -> list[dict[str, str]]:
        assert "onboarding" in query
        return [
            {
                "id": "file-1",
                "name": "Onboarding Guide",
                "mimeType": "application/vnd.google-apps.document",
                "modifiedTime": "2026-12-01T00:00:00.000Z",
                "webViewLink": "https://drive.google.com/file-1",
            }
        ][:limit]

    def get_file(self, file_id: str) -> dict[str, str]:
        return {
            "id": file_id,
            "name": "Onboarding Guide",
            "mimeType": "application/vnd.google-apps.document",
            "modifiedTime": "2026-12-01T00:00:00.000Z",
            "webViewLink": "https://drive.google.com/file-1",
        }

    def export_text(self, file_id: str, mime_type: str) -> str:
        del file_id, mime_type
        return "Welcome to the company."

    def download_text(self, file_id: str) -> str:
        del file_id
        return ""


def test_gmail_adapter_searches_and_reads() -> None:
    adapter = GmailAdapter(FakeGmailClient())

    results = adapter.search("invoice", limit=5)
    message = adapter.read("msg-1")

    assert results[0]["subject"] == "Invoice"
    assert message["body"] == "Invoice body"


def test_drive_adapter_searches_and_reads() -> None:
    adapter = DriveAdapter(FakeDriveClient())

    results = adapter.search("onboarding")
    preview = adapter.read("file-1")

    assert results[0]["name"] == "Onboarding Guide"
    assert "Welcome" in preview["preview"]


@pytest.mark.asyncio
async def test_whatsapp_store_and_list(tmp_path: Path) -> None:
    adapter = WhatsAppAdapter(
        access_token=None,
        phone_number_id=None,
        api_version="v21.0",
        database_path=tmp_path / "wa.db",
    )
    await adapter.initialize()
    stored = await adapter.store_inbound(
        {
            "entry": [
                {
                    "changes": [
                        {
                            "value": {
                                "messages": [
                                    {
                                        "id": "wamid.1",
                                        "from": "15551234567",
                                        "type": "text",
                                        "text": {"body": "Need the leave policy"},
                                    }
                                ]
                            }
                        }
                    ]
                }
            ]
        }
    )

    messages = await adapter.list_recent()

    assert stored == 1
    assert messages[0]["body"] == "Need the leave policy"


@pytest.mark.asyncio
async def test_whatsapp_send_uses_cloud_api(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/123/messages")
        payload = json.loads(request.content)
        assert payload["to"] == "15557654321"
        return httpx.Response(200, json={"messages": [{"id": "wamid.out"}]})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    adapter = WhatsAppAdapter(
        access_token="token",
        phone_number_id="123",
        api_version="v21.0",
        database_path=tmp_path / "wa.db",
        http_client=client,
    )

    result = await adapter.send_text("+15557654321", "Hello")
    await client.aclose()

    assert result["message_id"] == "wamid.out"


def test_whatsapp_signature_validation() -> None:
    body = b'{"ok":true}'
    secret = "app-secret"
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    assert verify_webhook_signature(secret, body, f"sha256={digest}")
    assert not verify_webhook_signature(secret, body, "sha256=deadbeef")


@pytest.mark.asyncio
async def test_gmail_tool_reports_disconnected_state() -> None:
    context = SimpleNamespace(context=SimpleNamespace(gmail=None))
    result = await search_gmail.__wrapped__(context, "invoice")

    assert "not connected" in json.loads(result)["error"]


@pytest.mark.asyncio
async def test_whatsapp_send_requires_confirmation() -> None:
    context = SimpleNamespace(context=SimpleNamespace(whatsapp=object()))
    result = await send_whatsapp_message.__wrapped__(
        context,
        "+15557654321",
        "Hello",
        False,
    )

    assert "not confirmed" in json.loads(result)["error"]


def test_whatsapp_webhook_verification(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        database_path=tmp_path / "agenthub.db",
        documents_path=ROOT / "data/company_documents.json",
        tasks_path=ROOT / "data/tasks.json",
        whatsapp_verify_token="verify-me",
    )
    app = create_app(settings)

    with TestClient(app) as client:
        rejected = client.get("/webhooks/whatsapp")
        accepted = client.get(
            "/webhooks/whatsapp",
            params={
                "hub.mode": "subscribe",
                "hub.verify_token": "verify-me",
                "hub.challenge": "12345",
            },
        )

    assert rejected.status_code == 403
    assert accepted.status_code == 200
    assert accepted.text == "12345"
