"""Centralized configuration loader.

Settings are pulled from environment variables (.env.local first, then .env) so code
imports config instead of hard-coding paths or secrets.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import BaseSettings, Field


class Settings(BaseSettings):
    # Project root (used to resolve relative paths)
    project_root: Path = Field(default=Path(__file__).resolve().parents[2], env="PROJECT_ROOT")
    # Core paths and integrations
    data_root: Path = Field(default=Path("./data/input"), env="DATA_ROOT")
    db_path: Path = Field(default=Path("./data/DB/records.db"), env="DB_PATH")
    export_path: Path = Field(default=Path("./data/exports/approved_records.xlsx"), env="EXPORT_PATH")
    bert_model_name: str = Field(default="dslim/bert-base-NER", env="BERT_MODEL_NAME")
    
    # OpenAI LLM settings (API key can also be set via OPENAI_API_KEY env var directly)
    openai_api_key: str | None = Field(default=None, env="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", env="OPENAI_MODEL")
    openai_temperature: float = Field(default=0.0, env="OPENAI_TEMPERATURE")
    openai_max_tokens: int = Field(default=500, env="OPENAI_MAX_TOKENS")
    openai_system_prompt: str = Field(
        default="You are a data extraction assistant. Extract structured information from text and return it as valid JSON. Be precise and extract only what is explicitly stated.",
        env="OPENAI_SYSTEM_PROMPT"
    )
    
    # Google Sheets export settings
    google_sheets_credentials_file: Path | None = Field(
        default=None, 
        env="GOOGLE_SHEETS_CREDENTIALS_FILE"
    )
    google_sheets_spreadsheet_id: str | None = Field(
        default=None, 
        env="GOOGLE_SHEETS_SPREADSHEET_ID"
    )
    google_sheets_worksheet_name: str = Field(
        default="Approved Records",
        env="GOOGLE_SHEETS_WORKSHEET_NAME"
    )
    
    # Runtime behavior
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    app_env: str = Field(default="local", env="APP_ENV")

    class Config:
        # Load secrets/overrides from .env.local first; .env can act as shared defaults.
        env_file = str(Path(__file__).resolve().parents[2] / ".env.local")
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings: Optional[Settings] = None


def load_settings() -> Settings:
    """Initialize and cache settings so importers reuse a single instance."""
    global settings
    if settings is None:
        settings = get_settings()
    return settings


def reset_settings_cache() -> None:
    """Clear cached settings (useful for tests when env changes)."""
    global settings
    settings = None
    get_settings.cache_clear()
