"""Build integration adapters from application settings."""

from googleapiclient.discovery import build

from agenthub.config import Settings
from agenthub.integrations.drive import DriveAdapter, GoogleDriveClient
from agenthub.integrations.errors import IntegrationNotConfiguredError
from agenthub.integrations.gmail import GmailAdapter, GoogleGmailClient
from agenthub.integrations.google_auth import load_google_credentials
from agenthub.integrations.whatsapp import WhatsAppAdapter


def build_gmail_adapter(settings: Settings) -> GmailAdapter:
    credentials = load_google_credentials(settings.google_token_path)
    service = build("gmail", "v1", credentials=credentials, cache_discovery=False)
    return GmailAdapter(GoogleGmailClient(service))


def build_drive_adapter(settings: Settings) -> DriveAdapter:
    credentials = load_google_credentials(settings.google_token_path)
    service = build("drive", "v3", credentials=credentials, cache_discovery=False)
    return DriveAdapter(GoogleDriveClient(service))


def build_whatsapp_adapter(settings: Settings) -> WhatsAppAdapter:
    return WhatsAppAdapter(
        access_token=settings.whatsapp_access_token,
        phone_number_id=settings.whatsapp_phone_number_id,
        api_version=settings.whatsapp_api_version,
        database_path=settings.database_path,
    )


def require_google(settings: Settings) -> None:
    if not settings.google_token_path.exists():
        raise IntegrationNotConfiguredError(
            "Google is not connected. Run scripts/connect_google.ps1 "
            "after placing credentials.json."
        )
