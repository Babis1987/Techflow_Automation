"""Tests for Google Sheets exporter module."""

import json
import pytest
from unittest.mock import MagicMock, patch
from pathlib import Path

from techflow_automation.backend.exporters.google_sheets import (
    export_records_to_sheets,
    _load_credentials_from_file,
    _load_credentials_from_env,
    _validate_credentials,
)
from techflow_automation.core.schema import (
    ExtractionData,
    ContactInfo,
    InvoiceInfo,
    RecordStatus,
    SourceType,
    ExtractionStrategy,
)


def create_test_record(**kwargs) -> ExtractionData:
    """Create a test ExtractionData record with default values."""
    defaults = {
        "source_type": SourceType.email,
        "source_file": "test_email.eml",  # Must be string, not Path
        "status": RecordStatus.approved,
        "contact": ContactInfo(
            name="Test User",
            email="test@example.com",
            phone="+1234567890",
            company="Test Corp",
        ),
        "invoice": InvoiceInfo(
            invoice_number="INV-001",
        ),
        "extraction_strategy": ExtractionStrategy.base_parser,
        "raw_fields": {"test": "data"},
    }
    defaults.update(kwargs)
    return ExtractionData(**defaults)


class TestValidateCredentials:
    """Tests for _validate_credentials function."""

    def test_valid_credentials(self):
        """Valid credentials should return True."""
        creds = {
            "client_email": "test@project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
            "private_key": "-----BEGIN RSA PRIVATE KEY-----\ntest\n-----END RSA PRIVATE KEY-----",
        }
        assert _validate_credentials(creds) is True

    def test_missing_client_email(self):
        """Missing client_email should return False."""
        creds = {
            "token_uri": "https://oauth2.googleapis.com/token",
            "private_key": "test-key",
        }
        assert _validate_credentials(creds) is False

    def test_missing_token_uri(self):
        """Missing token_uri should return False."""
        creds = {
            "client_email": "test@project.iam.gserviceaccount.com",
            "private_key": "test-key",
        }
        assert _validate_credentials(creds) is False

    def test_missing_private_key(self):
        """Missing private_key should return False."""
        creds = {
            "client_email": "test@project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        assert _validate_credentials(creds) is False

    def test_empty_credentials(self):
        """Empty dict should return False."""
        assert _validate_credentials({}) is False


class TestLoadCredentialsFromFile:
    """Tests for _load_credentials_from_file function."""

    def test_valid_file(self, tmp_path):
        """Should load valid credentials from file."""
        creds = {
            "client_email": "test@project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
            "private_key": "test-key",
        }
        creds_file = tmp_path / "creds.json"
        creds_file.write_text(json.dumps(creds))
        
        result = _load_credentials_from_file(str(creds_file))
        assert result == creds

    def test_nonexistent_file(self):
        """Should return None for nonexistent file."""
        result = _load_credentials_from_file("/nonexistent/path.json")
        assert result is None

    def test_invalid_json(self, tmp_path):
        """Should return None for invalid JSON."""
        creds_file = tmp_path / "invalid.json"
        creds_file.write_text("not valid json")
        
        result = _load_credentials_from_file(str(creds_file))
        assert result is None

    def test_invalid_credentials_in_file(self, tmp_path):
        """Should return None if credentials are missing required fields."""
        creds_file = tmp_path / "incomplete.json"
        creds_file.write_text('{"client_email": "test@test.com"}')
        
        result = _load_credentials_from_file(str(creds_file))
        assert result is None


class TestLoadCredentialsFromEnv:
    """Tests for _load_credentials_from_env function."""

    def test_json_content_env_var(self, monkeypatch):
        """Should load credentials from JSON content env var."""
        creds = {
            "client_email": "test@project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
            "private_key": "test-key",
        }
        monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_JSON", json.dumps(creds))
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_FILE", raising=False)
        
        result = _load_credentials_from_env()
        assert result == creds

    def test_file_path_env_var(self, tmp_path, monkeypatch):
        """Should load credentials from file path env var."""
        creds = {
            "client_email": "test@project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
            "private_key": "test-key",
        }
        creds_file = tmp_path / "creds.json"
        creds_file.write_text(json.dumps(creds))
        
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_JSON", raising=False)
        monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_FILE", str(creds_file))
        
        result = _load_credentials_from_env()
        assert result == creds

    def test_no_env_vars(self, monkeypatch):
        """Should return None when no env vars set."""
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_JSON", raising=False)
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_FILE", raising=False)
        
        result = _load_credentials_from_env()
        assert result is None

    def test_invalid_json_in_env_var(self, monkeypatch):
        """Should return None for invalid JSON in env var."""
        monkeypatch.setenv("GOOGLE_SHEETS_CREDENTIALS_JSON", "not valid json")
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_FILE", raising=False)
        
        result = _load_credentials_from_env()
        assert result is None


class TestExportRecordsToSheets:
    """Tests for export_records_to_sheets function."""

    def test_export_empty_records(self):
        """Exporting empty list should return empty string."""
        result = export_records_to_sheets(
            records=[],
            credentials_file=None,
            spreadsheet_id="test-id",
        )
        assert result == ""

    def test_missing_credentials_raises_error(self, monkeypatch):
        """Should raise ValueError when no credentials available."""
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_FILE", raising=False)
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_JSON", raising=False)
        
        record = create_test_record()
        
        with pytest.raises(ValueError, match="No Google credentials found"):
            export_records_to_sheets(
                records=[record],
                credentials_file="/nonexistent/path.json",
                spreadsheet_id="test-id",
            )

    def test_invalid_credentials_file_raises_error(self, tmp_path, monkeypatch):
        """Should raise ValueError for invalid credentials file."""
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_FILE", raising=False)
        monkeypatch.delenv("GOOGLE_SHEETS_CREDENTIALS_JSON", raising=False)
        
        # Create invalid credentials file (missing required fields)
        creds_file = tmp_path / "invalid_creds.json"
        creds_file.write_text('{"incomplete": "data"}')
        
        record = create_test_record()
        
        with pytest.raises(ValueError, match="No Google credentials found"):
            export_records_to_sheets(
                records=[record],
                credentials_file=str(creds_file),
                spreadsheet_id="test-id",
            )

    @pytest.mark.integration
    def test_export_with_mock_gspread(self, tmp_path, monkeypatch):
        """Test export with mocked gspread client."""
        # Create valid mock credentials
        mock_creds = {
            "type": "service_account",
            "project_id": "test-project",
            "private_key_id": "key-id",
            "private_key": "-----BEGIN RSA PRIVATE KEY-----\ntest\n-----END RSA PRIVATE KEY-----",
            "client_email": "test@test-project.iam.gserviceaccount.com",
            "client_id": "123456789",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        creds_file = tmp_path / "creds.json"
        creds_file.write_text(json.dumps(mock_creds))
        
        # Mock the gspread module
        mock_worksheet = MagicMock()
        mock_worksheet.url = "https://docs.google.com/spreadsheets/d/test-id"
        
        mock_spreadsheet = MagicMock()
        mock_spreadsheet.worksheet.return_value = mock_worksheet
        mock_spreadsheet.add_worksheet.return_value = mock_worksheet
        
        mock_gc = MagicMock()
        mock_gc.open_by_key.return_value = mock_spreadsheet
        mock_gc.create.return_value = mock_spreadsheet
        
        # Patch gspread.service_account_from_dict
        with patch("gspread.service_account_from_dict", return_value=mock_gc):
            record = create_test_record()
            result = export_records_to_sheets(
                records=[record],
                credentials_file=str(creds_file),
                spreadsheet_id="test-id",
            )
            
            assert "docs.google.com" in result
            mock_worksheet.clear.assert_called_once()
            mock_worksheet.update.assert_called_once()

    @pytest.mark.integration
    def test_export_creates_new_spreadsheet_when_not_found(self, tmp_path, monkeypatch):
        """Test that new spreadsheet is created when ID not found."""
        from gspread.exceptions import SpreadsheetNotFound
        
        mock_creds = {
            "type": "service_account",
            "project_id": "test-project",
            "private_key": "-----BEGIN RSA PRIVATE KEY-----\ntest\n-----END RSA PRIVATE KEY-----",
            "client_email": "test@test-project.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        creds_file = tmp_path / "creds.json"
        creds_file.write_text(json.dumps(mock_creds))
        
        mock_worksheet = MagicMock()
        mock_worksheet.url = "https://docs.google.com/spreadsheets/d/new-id"
        
        mock_spreadsheet = MagicMock()
        mock_spreadsheet.worksheet.return_value = mock_worksheet
        
        mock_gc = MagicMock()
        mock_gc.open_by_key.side_effect = SpreadsheetNotFound("not found")
        mock_gc.create.return_value = mock_spreadsheet
        
        with patch("gspread.service_account_from_dict", return_value=mock_gc):
            record = create_test_record()
            result = export_records_to_sheets(
                records=[record],
                credentials_file=str(creds_file),
                spreadsheet_id="nonexistent-id",
            )
            
            mock_gc.create.assert_called_once()
            assert "docs.google.com" in result

    def test_export_with_minimal_record(self, tmp_path, monkeypatch):
        """Test export with record having minimal data."""
        mock_creds = {
            "type": "service_account",
            "private_key": "test-key",
            "client_email": "test@test.iam.gserviceaccount.com",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
        creds_file = tmp_path / "creds.json"
        creds_file.write_text(json.dumps(mock_creds))
        
        mock_worksheet = MagicMock()
        mock_worksheet.url = "https://docs.google.com/spreadsheets/d/test"
        
        mock_spreadsheet = MagicMock()
        mock_spreadsheet.worksheet.return_value = mock_worksheet
        
        mock_gc = MagicMock()
        mock_gc.open_by_key.return_value = mock_spreadsheet
        
        with patch("gspread.service_account_from_dict", return_value=mock_gc):
            # Create minimal record without optional fields
            record = ExtractionData(
                source_type=SourceType.email,
                source_file="minimal.eml",
                raw_fields={},
            )
            
            result = export_records_to_sheets(
                records=[record],
                credentials_file=str(creds_file),
                spreadsheet_id="test-id",
            )
            
            assert result != ""
            mock_worksheet.update.assert_called_once()