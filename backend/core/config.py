"""Application settings loaded from environment variables."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration for SpecSage AI backend and orchestration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "SpecSage AI"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    backend_url: str = "http://127.0.0.1:8000"

    # AI / Ollama settings
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b-instruct"
    ollama_timeout_seconds: float = Field(default=60.0, ge=1.0, le=300.0)
    ai_max_tool_steps: int = Field(default=5, ge=1, le=10)
    allow_fallback_planner: bool = True

    # Hardware inspection & security
    command_timeout_seconds: float = Field(default=5.0, ge=0.5, le=30.0)
    max_command_output_bytes: int = Field(default=524288, ge=4096, le=4194304)
    hardware_cache_ttl_seconds: int = Field(default=30, ge=0, le=3600)

    # Explicit demo mode (strictly off by default; never silently fakes real hardware)
    specsage_demo_mode: bool = False


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
