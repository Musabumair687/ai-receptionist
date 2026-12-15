from pathlib import Path
from typing import Literal
from uuid import UUID
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Receptionist"
    app_env: Literal["development", "test", "production"] = "development"
    allowed_origins: list[str] = ["http://localhost:3000"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    database_url: SecretStr | None = None
    auth_signing_key: SecretStr | None = None
    auth_browser_origin: str = "http://localhost:3000"
    gemini_api_key: SecretStr | None = None
    groq_api_key: SecretStr | None = None
    receptionist_provider: Literal["gemini", "groq"] = "gemini"
    receptionist_model: str = Field(default="", pattern=r"^[\w./-]*$")
    receptionist_timeout: float = Field(default=5, gt=0, le=30)
    receptionist_attempts: int = Field(default=2, ge=1, le=3)
    receptionist_local_demo_clinic_id: UUID | None = None
    widget_assistant_name: str = Field(default="Clinic receptionist", min_length=1, max_length=80)
    widget_welcome: str = Field(default="Hi! How can I help you today?", min_length=1, max_length=300)
    widget_color: str = Field(default="#0f766e", pattern=r"^#[0-9A-Fa-f]{6}$")
    widget_position: Literal["left", "right"] = "right"
    widget_logo_path: str = Field(default="", pattern=r"^(?:/[A-Za-z0-9_][A-Za-z0-9_./-]*)?$")

    @model_validator(mode="after")
    def validate_auth_settings(self):
        origin = urlsplit(self.auth_browser_origin)
        loopback = origin.hostname in {"localhost", "127.0.0.1", "::1"}
        if (
            not origin.hostname or origin.username is not None or origin.password is not None
            or origin.path or origin.query or origin.fragment
            or not (
                origin.scheme == "https"
                or (origin.scheme == "http" and loopback and self.app_env != "production")
            )
        ):
            raise ValueError("AUTH_BROWSER_ORIGIN must be an HTTPS origin or a development loopback origin")
        if self.auth_signing_key and len(self.auth_signing_key.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("AUTH_SIGNING_KEY must contain at least 32 bytes")
        return self
