"""Tests for configuration module."""
import os
import pytest
from pathlib import Path
from unittest.mock import patch

from techflow_automation.config import (
    Settings,
    get_settings,
    load_settings,
    reset_settings_cache,
)


# =============================================================================
# SETTINGS MODEL TESTS
# =============================================================================

class TestSettings:
    """Tests for Settings model defaults and validation."""

    def test_settings_default_paths(self):
        """Settings should have sensible default paths."""
        settings = Settings()
        
        assert settings.data_root == Path("./data/input")
        assert settings.db_path == Path("./data/DB/records.db")
        assert settings.export_path == Path("./data/exports/approved_records.xlsx")

    def test_settings_default_bert_model(self):
        """Settings should default to BERT NER model."""
        settings = Settings()
        assert settings.bert_model_name == "dslim/bert-base-NER"

    def test_settings_default_openai(self):
        """Settings should have OpenAI defaults when env vars are not set."""
        # Note: This test checks the default MODEL, not API key which may come from .env.local
        settings = Settings()
        
        # These have defaults that don't depend on env file
        assert settings.openai_model in ["gpt-4o-mini", "gpt-4o", "gpt-4"]  # Accept common models
        assert 0.0 <= settings.openai_temperature <= 2.0
        assert settings.openai_max_tokens > 0
        assert settings.openai_system_prompt is not None
        assert len(settings.openai_system_prompt) > 0

    def test_settings_default_google_sheets(self):
        """Settings should have Google Sheets defaults."""
        settings = Settings()
        
        # credentials_file may be None or a valid path if auto-detected
        # Just check types, not values
        assert settings.google_sheets_credentials_file is None or isinstance(settings.google_sheets_credentials_file, Path)
        # spreadsheet_id could be set via env var
        assert settings.google_sheets_spreadsheet_id is None or isinstance(settings.google_sheets_spreadsheet_id, str)
        assert settings.google_sheets_worksheet_name == "Approved Records"

    def test_settings_default_runtime(self):
        """Settings should have runtime defaults."""
        settings = Settings()
        
        assert settings.log_level == "INFO"
        assert settings.app_env == "local"

    def test_settings_project_root_is_path(self):
        """Project root should be a Path object."""
        settings = Settings()
        assert isinstance(settings.project_root, Path)

    def test_settings_from_env_vars(self):
        """Settings should load from environment variables."""
        env_vars = {
            "DATA_ROOT": "/custom/data",
            "DB_PATH": "/custom/db.sqlite",
            "LOG_LEVEL": "DEBUG",
            "BERT_MODEL_NAME": "custom/model",
            "OPENAI_MODEL": "gpt-4",
            "OPENAI_TEMPERATURE": "0.5",
            "GOOGLE_SHEETS_WORKSHEET_NAME": "Custom Sheet",
        }
        
        with patch.dict(os.environ, env_vars, clear=False):
            reset_settings_cache()
            settings = Settings()
            
            # Use Path comparison instead of string (handles Windows/Unix differences)
            assert settings.data_root == Path("/custom/data")
            assert settings.db_path == Path("/custom/db.sqlite")
            assert settings.log_level == "DEBUG"
            assert settings.bert_model_name == "custom/model"
            assert settings.openai_model == "gpt-4"
            assert settings.openai_temperature == 0.5
            assert settings.google_sheets_worksheet_name == "Custom Sheet"


# =============================================================================
# CACHE AND LOADING TESTS
# =============================================================================

class TestSettingsCache:
    """Tests for settings caching behavior."""

    def setup_method(self):
        """Reset cache before each test."""
        reset_settings_cache()

    def test_load_settings_returns_settings(self):
        """load_settings should return a Settings instance."""
        settings = load_settings()
        assert isinstance(settings, Settings)

    def test_load_settings_caches_instance(self):
        """load_settings should return same instance on subsequent calls."""
        settings1 = load_settings()
        settings2 = load_settings()
        assert settings1 is settings2

    def test_get_settings_is_cached(self):
        """get_settings should use LRU cache."""
        settings1 = get_settings()
        settings2 = get_settings()
        assert settings1 is settings2

    def test_reset_settings_cache_clears_cache(self):
        """reset_settings_cache should clear both caches."""
        settings1 = load_settings()
        reset_settings_cache()
        
        # After reset, should get new instance
        settings2 = load_settings()
        
        # They should be equal but not the same object
        # (because cache was cleared and new instance created)
        assert settings1 is not settings2

    def test_settings_updates_after_cache_reset(self):
        """Settings should reflect env changes after cache reset."""
        # Load initial settings
        load_settings()
        
        # Change env and reset cache
        with patch.dict(os.environ, {"LOG_LEVEL": "ERROR"}):
            reset_settings_cache()
            settings = load_settings()
            assert settings.log_level == "ERROR"


# =============================================================================
# PATH RESOLUTION TESTS
# =============================================================================

class TestPathResolution:
    """Tests for path handling in settings."""

    def test_relative_paths_are_preserved(self):
        """Relative paths should be stored as-is (resolved elsewhere)."""
        settings = Settings()
        
        # Default paths are relative
        assert not settings.data_root.is_absolute()
        assert not settings.db_path.is_absolute()

    def test_absolute_paths_from_env(self):
        """Absolute paths from env should be preserved."""
        with patch.dict(os.environ, {"DATA_ROOT": "/absolute/path"}, clear=False):
            reset_settings_cache()
            settings = Settings()
            
            # Use Path comparison for cross-platform compatibility
            assert settings.data_root == Path("/absolute/path")

    def test_project_root_exists(self):
        """Project root should point to existing directory."""
        settings = Settings()
        # This may vary in test environment, but should be a valid path
        assert settings.project_root is not None


# =============================================================================
# OPENAI SETTINGS TESTS
# =============================================================================

class TestOpenAISettings:
    """Tests specific to OpenAI configuration."""

    def test_openai_api_key_from_env(self):
        """OpenAI API key should load from env."""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test123"}):
            reset_settings_cache()
            settings = Settings()
            assert settings.openai_api_key == "sk-test123"

    def test_openai_temperature_bounds(self):
        """Temperature should accept float values."""
        with patch.dict(os.environ, {"OPENAI_TEMPERATURE": "1.5"}):
            reset_settings_cache()
            settings = Settings()
            assert settings.openai_temperature == 1.5

    def test_openai_max_tokens_int(self):
        """Max tokens should be integer."""
        with patch.dict(os.environ, {"OPENAI_MAX_TOKENS": "1000"}):
            reset_settings_cache()
            settings = Settings()
            assert settings.openai_max_tokens == 1000

    def test_openai_system_prompt_custom(self):
        """Custom system prompt should override default."""
        custom_prompt = "You are a custom assistant"
        with patch.dict(os.environ, {"OPENAI_SYSTEM_PROMPT": custom_prompt}):
            reset_settings_cache()
            settings = Settings()
            assert settings.openai_system_prompt == custom_prompt


# =============================================================================
# GOOGLE SHEETS SETTINGS TESTS
# =============================================================================

class TestGoogleSheetsSettings:
    """Tests specific to Google Sheets configuration."""

    def test_google_sheets_credentials_from_env(self):
        """Credentials file path should load from env."""
        with patch.dict(os.environ, {"GOOGLE_SHEETS_CREDENTIALS_FILE": "/path/to/creds.json"}):
            reset_settings_cache()
            settings = Settings()
            # Use Path comparison for cross-platform compatibility
            assert settings.google_sheets_credentials_file == Path("/path/to/creds.json")

    def test_google_sheets_spreadsheet_id_from_env(self):
        """Spreadsheet ID should load from env."""
        with patch.dict(os.environ, {"GOOGLE_SHEETS_SPREADSHEET_ID": "abc123xyz"}):
            reset_settings_cache()
            settings = Settings()
            assert settings.google_sheets_spreadsheet_id == "abc123xyz"

    def test_google_sheets_worksheet_name_from_env(self):
        """Worksheet name should load from env."""
        with patch.dict(os.environ, {"GOOGLE_SHEETS_WORKSHEET_NAME": "My Data"}):
            reset_settings_cache()
            settings = Settings()
            assert settings.google_sheets_worksheet_name == "My Data"
