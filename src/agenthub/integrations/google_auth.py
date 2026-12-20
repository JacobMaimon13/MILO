"""Google OAuth helpers for Gmail and Drive read-only access."""

from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from agenthub.integrations.errors import IntegrationNotConfiguredError

GOOGLE_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]


def load_google_credentials(token_path: Path) -> Credentials:
    """Load a stored Google OAuth token or raise a configuration error."""

    if not token_path.exists():
        raise IntegrationNotConfiguredError(
            "Google is not connected. Run scripts/connect_google.ps1 "
            "after placing credentials.json."
        )
    credentials = Credentials.from_authorized_user_file(str(token_path), GOOGLE_SCOPES)
    if credentials.valid:
        return credentials
    if credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(credentials.to_json(), encoding="utf-8")
        return credentials
    raise IntegrationNotConfiguredError(
        "Google token is invalid. Run scripts/connect_google.ps1 again."
    )


def authorize_google(credentials_path: Path, token_path: Path) -> Credentials:
    """Run the local OAuth flow and persist the resulting token."""

    if not credentials_path.exists():
        raise IntegrationNotConfiguredError(
            f"Google client secrets file not found: {credentials_path}"
        )
    credentials = None
    if token_path.exists():
        credentials = Credentials.from_authorized_user_file(str(token_path), GOOGLE_SCOPES)
    if not credentials or not credentials.valid:
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), GOOGLE_SCOPES)
            credentials = flow.run_local_server(port=0)
        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(credentials.to_json(), encoding="utf-8")
    return credentials
