"""Google Sheets exporter for approved records."""

import json
import logging
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


def _load_credentials_from_file(file_path: str) -> Optional[Dict[str, Any]]:
    """Load and validate credentials from a JSON file."""
    path = Path(file_path)
    if not path.exists():
        logger.warning("Credentials file not found: %s", path)
        return None
    
    try:
        creds = json.loads(path.read_text(encoding="utf-8"))
        # Validate required fields
        if _validate_credentials(creds):
            return creds
        return None
    except json.JSONDecodeError as e:
        logger.warning("Failed to parse credentials file %s: %s", path, e)
        return None


def _load_credentials_from_env() -> Optional[Dict[str, Any]]:
    """Load credentials from environment variables."""
    # Option 1: JSON content directly in environment variable
    json_content = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_JSON")
    if json_content:
        try:
            creds = json.loads(json_content)
            if _validate_credentials(creds):
                return creds
        except json.JSONDecodeError as e:
            logger.warning("Failed to parse GOOGLE_SHEETS_CREDENTIALS_JSON: %s", e)
    
    # Option 2: File path in environment variable
    creds_path = os.environ.get("GOOGLE_SHEETS_CREDENTIALS_FILE")
    if creds_path:
        return _load_credentials_from_file(creds_path)
    
    return None


def _validate_credentials(creds: Dict[str, Any]) -> bool:
    """Validate that credentials have required fields."""
    required_fields = ["client_email", "token_uri", "private_key"]
    missing = [f for f in required_fields if f not in creds]
    if missing:
        logger.warning("Credentials missing required fields: %s", missing)
        return False
    return True


def export_records_to_sheets(
    records: List[Any],
    spreadsheet_id: Optional[str] = None,
    worksheet_name: str = "Approved Records",
    credentials_file: Optional[str] = None,
) -> str:
    """
    Export records to Google Sheets.
    
    Args:
        records: List of ExtractionData records to export
        spreadsheet_id: Existing spreadsheet ID (creates new if None)
        worksheet_name: Name of the worksheet/tab
        credentials_file: Path to service account JSON (optional if env var set)
    
    Returns:
        URL of the spreadsheet, or empty string if no records
    
    Raises:
        ImportError: If gspread is not installed
        ValueError: If no valid credentials are available
        Exception: If Google API call fails
    """
    # Early return for empty records
    if not records:
        logger.info("No records to export")
        return ""
    
    try:
        import gspread
        from gspread.exceptions import SpreadsheetNotFound, WorksheetNotFound
    except ImportError:
        raise ImportError(
            "gspread is required for Google Sheets export. "
            "Install with: pip install gspread"
        )
    
    # Get credentials - priority: parameter > env
    creds_dict = None
    if credentials_file:
        creds_dict = _load_credentials_from_file(credentials_file)
    
    if not creds_dict:
        creds_dict = _load_credentials_from_env()
    
    if not creds_dict:
        raise ValueError(
            "No Google credentials found. Set either:\n"
            "  - GOOGLE_SHEETS_CREDENTIALS_FILE (path to JSON file)\n"
            "  - GOOGLE_SHEETS_CREDENTIALS_JSON (JSON content as string)\n"
            "Credentials must contain: client_email, token_uri, private_key"
        )
    
    # Authenticate using service account
    gc = gspread.service_account_from_dict(creds_dict)
    
    # Open or create spreadsheet
    if spreadsheet_id:
        try:
            spreadsheet = gc.open_by_key(spreadsheet_id)
        except SpreadsheetNotFound:
            logger.warning("Spreadsheet %s not found, creating new one", spreadsheet_id)
            spreadsheet = gc.create(f"TechFlow Export - {worksheet_name}")
    else:
        spreadsheet = gc.create(f"TechFlow Export - {worksheet_name}")
        logger.info("Created new spreadsheet: %s", spreadsheet.url)
    
    # Get or create worksheet
    try:
        worksheet = spreadsheet.worksheet(worksheet_name)
    except WorksheetNotFound:
        worksheet = spreadsheet.add_worksheet(title=worksheet_name, rows=1000, cols=20)
    
    # Prepare data
    headers = [
        "ID", "Status", "Source Type", "Source File",
        "Name", "Email", "Phone", "Company",
        "Invoice Number", "Invoice Date", "Due Date",
        "Total Amount", "Currency",
        "Extraction Strategy", "Errors", "Created At"
    ]
    
    rows = [headers]
    for rec in records:
        rows.append([
            str(rec.id),
            rec.status.value if rec.status else "",
            rec.source_type.value if rec.source_type else "",
            str(rec.source_file) if rec.source_file else "",
            rec.contact.name or "" if rec.contact else "",
            rec.contact.email or "" if rec.contact else "",
            rec.contact.phone or "" if rec.contact else "",
            rec.contact.company or "" if rec.contact else "",
            rec.invoice.invoice_number or "" if rec.invoice else "",
            str(rec.invoice.invoice_date) if rec.invoice and rec.invoice.invoice_date else "",
            str(rec.invoice.due_date) if rec.invoice and rec.invoice.due_date else "",
            str(rec.amounts.total) if rec.amounts and rec.amounts.total else "",
            rec.amounts.currency or "" if rec.amounts else "",
            rec.extraction_strategy.value if rec.extraction_strategy else "",
            ", ".join(e.value for e in rec.errors) if rec.errors else "",
            str(rec.created_at) if rec.created_at else "",
        ])
    
    # Clear and update worksheet
    worksheet.clear()
    worksheet.update(rows, value_input_option="USER_ENTERED")
    
    logger.info("Exported %d records to Google Sheets: %s", len(records), worksheet.url)
    return worksheet.url