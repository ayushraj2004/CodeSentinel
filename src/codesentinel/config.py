"""Central configuration.

Values come from environment variables, falling back to a local ``.env`` file and
then to the defaults below. Use :func:`get_settings` everywhere instead of building
``Settings()`` yourself, so the whole app shares one cached instance.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_VALID_LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}


class Settings(BaseSettings):
    """Application settings. Field ``llm_model`` is read from env var ``LLM_MODEL`` etc."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Models
    llm_model: str = "qwen2.5-coder:3b"
    embed_model: str = "nomic-embed-text"

    # Services
    ollama_base_url: str = "http://localhost:11434"
    qdrant_url: str = "http://localhost:6333"

    # API server
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)

    # Indexing
    qdrant_collection: str = "codesentinel"
    chunk_size: int = Field(default=512, gt=0)
    chunk_overlap: int = Field(default=64, ge=0)

    # Review
    review_context_k: int = Field(default=5, gt=0)

    # GitHub integration
    github_token: str = ""
    github_webhook_secret: str = ""
    approval_required: bool = True

    # Misc
    log_level: str = "INFO"
    data_dir: Path = Path("data")
    health_check_timeout: float = Field(default=3.0, gt=0)

    @field_validator("ollama_base_url", "qdrant_url")
    @classmethod
    def _strip_trailing_slash(cls, value: str) -> str:
        return value.rstrip("/")

    @field_validator("log_level")
    @classmethod
    def _normalise_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        if level not in _VALID_LOG_LEVELS:
            raise ValueError(f"log_level must be one of {sorted(_VALID_LOG_LEVELS)}, got {value!r}")
        return level


@lru_cache
def get_settings() -> Settings:
    """Return the shared, cached settings instance."""
    return Settings()
