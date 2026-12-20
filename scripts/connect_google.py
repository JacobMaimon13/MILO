"""Authorize AgentHub to read Gmail and Google Drive."""

from agenthub.config import get_settings
from agenthub.integrations.google_auth import authorize_google


def main() -> None:
    settings = get_settings()
    authorize_google(settings.google_credentials_path, settings.google_token_path)
    print("Google Gmail and Drive are connected.")


if __name__ == "__main__":
    main()
