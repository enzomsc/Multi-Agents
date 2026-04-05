from __future__ import annotations

from functools import lru_cache
from typing import Optional

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # LLM
    gemini_api_key: SecretStr = Field(..., description="Gemini API key")
    llm_model: str = Field("gemini-3-flash-preview", description="LLM model name")
    llm_temperature: float = Field(0.0, ge=0.0, le=2.0)
    llm_max_tokens: int = Field(2048, gt=0)

    # Google Calendar
    google_calendar_credentials_file: str = Field(
        "credentials/google_credentials.json",
        description="Path to Google OAuth2 credentials JSON",
    )
    google_token_file: str = Field(
        "credentials/google_token.json",
        description="Path to cached OAuth2 token",
    )
    google_calendar_id: str = Field(
        "primary", description="Target Google Calendar ID"
    )

    # Gmail
    gmail_max_results: int = Field(
        50, gt=0, description="Max emails fetched per sort run"
    )

    # Agent
    agent_max_iterations: int = Field(10, gt=0)
    agent_verbose: bool = Field(True)
    memory_window_size: int = Field(5, gt=0)

    # Logging
    log_level: str = Field("INFO")
    log_file: Optional[str] = Field("logs/app.log")

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if v.upper() not in allowed:
            raise ValueError(f"log_level must be one of {allowed}")
        return v.upper()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()