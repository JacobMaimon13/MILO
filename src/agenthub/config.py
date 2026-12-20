"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Validated AgentHub settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="AGENTHUB_",
        extra="ignore",
        populate_by_name=True,
    )

    openai_api_key: str | None = Field(default=None, validation_alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4.1-mini", validation_alias="OPENAI_MODEL")
    database_path: Path = Path("data/agenthub.db")
    documents_path: Path = Path("data/company_documents.json")
    tasks_path: Path = Path("data/tasks.json")
    api_url: str = "http://localhost:8000"
    log_level: str = "INFO"
    max_agent_turns: int = Field(default=8, ge=1, le=20)
    tool_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    google_credentials_path: Path = Field(
        default=Path("credentials.json"),
        validation_alias="GOOGLE_CREDENTIALS_PATH",
    )
    google_token_path: Path = Field(
        default=Path("data/google_token.json"),
        validation_alias="GOOGLE_TOKEN_PATH",
    )
    whatsapp_access_token: str | None = Field(
        default=None,
        validation_alias="WHATSAPP_ACCESS_TOKEN",
    )
    whatsapp_phone_number_id: str | None = Field(
        default=None,
        validation_alias="WHATSAPP_PHONE_NUMBER_ID",
    )
    whatsapp_verify_token: str | None = Field(
        default=None,
        validation_alias="WHATSAPP_VERIFY_TOKEN",
    )
    whatsapp_app_secret: str | None = Field(
        default=None,
        validation_alias="WHATSAPP_APP_SECRET",
    )
    whatsapp_api_version: str = Field(default="v21.0", validation_alias="WHATSAPP_API_VERSION")

    @property
    def is_openai_configured(self) -> bool:
        """Return whether a non-empty OpenAI API key is configured."""

        return bool(self.openai_api_key and self.openai_api_key.strip())

    @property
    def is_google_configured(self) -> bool:
        """Return whether a Google OAuth token file is present."""

        return self.google_token_path.exists()

    @property
    def is_whatsapp_configured(self) -> bool:
        """Return whether WhatsApp Cloud API credentials are present."""

        return bool(
            self.whatsapp_access_token
            and self.whatsapp_access_token.strip()
            and self.whatsapp_phone_number_id
            and self.whatsapp_phone_number_id.strip()
        )


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide settings instance."""

    return Settings()
