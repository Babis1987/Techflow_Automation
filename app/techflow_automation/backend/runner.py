"""Orchestrator to ingest data, store records, and expose helpers for the UI.

Implements a 3-tier extraction strategy:
1. Base Parser (regex-based) - Fast, handles well-structured data
2. BERT Fallback - NER-based extraction for records with errors
3. LLM API Fallback - For complex cases that BERT cannot handle
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Callable, Dict

from techflow_automation.config import load_settings
from techflow_automation.core.schema import (
    ExtractionData, 
    RecordStatus, 
    ExtractionStrategy,
)
from techflow_automation.backend.ingestion.manager import parse_directories
from techflow_automation.backend.logging_config import configure_logging
from techflow_automation.backend.extractors.base import get_extractor
from techflow_automation.backend.storage import (
    init_db,
    list_records,
    list_audit,
    save_records,
    update_record_fields,
    update_status,
)
from techflow_automation.backend.exporters.excel import export_records_to_excel
from techflow_automation.backend.exporters.google_sheets import export_records_to_sheets
from techflow_automation.core.validation import validate_record
import logging
from enum import Enum


class ExportFormat(str, Enum):
    """Supported export formats."""
    excel = "excel"
    google_sheets = "google_sheets"

logger = logging.getLogger(__name__)

# Type alias for extractor functions
Extractor = Callable[[str], Dict[str, str]]


def _resolve_path(path: Path, base: Path) -> Path:
    """Return absolute path; if relative, resolve against base (project root)."""
    return path if path.is_absolute() else (base / path)


def _apply_fallback_extraction(
    rec: ExtractionData,
    extractor: Extractor,
    strategy: ExtractionStrategy,
    strategy_name: str,
) -> ExtractionData:
    """Apply a fallback extraction strategy to a record with errors.
    
    Args:
        rec: The record to process
        extractor: The extraction function to use
        strategy: The ExtractionStrategy enum value
        strategy_name: Human-readable name for logging
        
    Returns:
        Updated record (may still have errors if extraction failed)
    """
    text = rec.raw_text or " ".join(str(v) for v in rec.raw_fields.values())
    new_raw = dict(rec.raw_fields)
    
    try:
        extracted = extractor(text)
        # Skip if extractor only returned raw_text (no real extraction)
        if len(extracted) <= 1 and "raw_text" in extracted:
            logger.debug("%s returned no useful fields for %s", strategy_name, rec.source_file)
            return rec
            
        new_raw.update(extracted)
        new_rec = validate_record(new_raw, rec.source_type, rec.source_file)
        
        # Preserve original metadata
        new_rec.id = rec.id
        new_rec.created_at = rec.created_at
        new_rec.raw_text = rec.raw_text or text
        new_rec.extraction_strategy = strategy
        new_rec.extraction_attempts = rec.extraction_attempts + 1
        
        if not new_rec.errors:
            # Store original errors that were fixed
            new_rec.original_errors = list(rec.errors)
            errors_str = ", ".join(e.value for e in rec.errors)
            logger.info("%s succeeded for %s (fixed: %s)", strategy_name, rec.source_file, errors_str)
        else:
            logger.debug("%s reduced errors for %s: %d -> %d", 
                        strategy_name, rec.source_file, len(rec.errors), len(new_rec.errors))
        return new_rec
        
    except Exception as exc:
        logger.warning("%s failed for %s: %s", strategy_name, rec.source_file, exc)
        rec.extraction_attempts += 1
        return rec


def ingest_and_store(
    data_root: Optional[Path] = None,
    db_path: Optional[Path] = None,
    use_bert_fallback: bool = True,
    use_llm_fallback: bool = True,
) -> List[ExtractionData]:
    """Parse all files under data_root and upsert into storage.
    
    Implements a configurable extraction strategy:
    1. Base Parser - regex-based parsing (always runs)
    2. BERT Fallback - NER extraction for records with errors (if enabled)
    3. LLM API Fallback - OpenAI API for remaining errors (if enabled)
    
    Args:
        data_root: Directory containing input files
        db_path: Path to SQLite database
        use_bert_fallback: Whether to use BERT NER for records with errors
        use_llm_fallback: Whether to use LLM API for records that BERT can't fix
        
    Returns:
        List of processed ExtractionData records
    """
    settings = load_settings()
    configure_logging(settings.log_level)
    root = _resolve_path(data_root or settings.data_root, settings.project_root)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)

    init_db(db)
    
    # Step 1: Base parsing
    records = parse_directories(root)
    logger.info("Base parsing complete: %d records, %d with errors", 
                len(records), sum(1 for r in records if r.errors))

    # Initialize extractors based on flags
    bert_extractor = None
    if use_bert_fallback:
        bert_extractor = get_extractor("bert", model_name=settings.bert_model_name)
        logger.info("BERT fallback enabled")
    
    llm_extractor = None
    if use_llm_fallback and settings.openai_api_key:
        llm_extractor = get_extractor(
            "llm", 
            api_key=settings.openai_api_key, 
            model_name=settings.openai_model,
            temperature=settings.openai_temperature,
            max_tokens=settings.openai_max_tokens,
            system_prompt=settings.openai_system_prompt,
        )
        logger.info("LLM fallback enabled (model: %s)", settings.openai_model)
    elif use_llm_fallback:
        logger.warning("LLM fallback requested but OPENAI_API_KEY not configured")

    # Process records through fallback chain
    processed: List[ExtractionData] = []
    stats = {"base_ok": 0, "bert_fixed": 0, "llm_fixed": 0, "still_errors": 0}
    
    for rec in records:
        # Mark successful base parsing
        if not rec.errors:
            rec.extraction_strategy = ExtractionStrategy.base_parser
            stats["base_ok"] += 1
            processed.append(rec)
            continue
        
        # Step 2: BERT fallback for records with errors (if enabled)
        if bert_extractor and rec.errors:
            rec = _apply_fallback_extraction(
                rec, bert_extractor, ExtractionStrategy.bert_fallback, "BERT fallback"
            )
            
            if not rec.errors:
                stats["bert_fixed"] += 1
                processed.append(rec)
                continue
            
        # Step 3: LLM API fallback for remaining errors (if enabled)
        if llm_extractor and rec.errors:
            rec = _apply_fallback_extraction(
                rec, llm_extractor, ExtractionStrategy.llm_fallback, "LLM fallback"
            )
            
            if not rec.errors:
                stats["llm_fixed"] += 1
                processed.append(rec)
                continue
        
        # Still has errors after all attempts
        stats["still_errors"] += 1
        processed.append(rec)

    # Log summary
    logger.info(
        "Extraction complete - Base: %d ok, BERT fixed: %d, LLM fixed: %d, Remaining errors: %d",
        stats["base_ok"], stats["bert_fixed"], stats["llm_fixed"], stats["still_errors"]
    )

    save_records(db, processed)
    logger.info("Ingested %d records from %s", len(processed), root)
    return processed


def fetch_records(
    status: Optional[RecordStatus] = None, db_path: Optional[Path] = None
) -> List[ExtractionData]:
    """List records from storage with optional status filter."""
    settings = load_settings()
    configure_logging(settings.log_level)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    return list_records(db, status=status)


def set_status(
    record_id: str,
    new_status: RecordStatus,
    user: str = "ui",
    reason: str = "",
    db_path: Optional[Path] = None,
) -> None:
    """Update status for a record and write audit entry."""
    settings = load_settings()
    configure_logging(settings.log_level)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    update_status(db, record_id, new_status, user=user, reason=reason)
    logger.info("Status updated: %s -> %s (%s)", record_id, new_status.value, user)


def export_approved_to_excel(
    db_path: Optional[Path] = None, output_path: Optional[Path] = None
) -> str:
    """Export approved records to Excel and return the output path.
    
    Deprecated: Use export_approved() with format=ExportFormat.excel instead.
    """
    return export_approved(db_path=db_path, output_path=output_path, format=ExportFormat.excel)


def export_approved(
    db_path: Optional[Path] = None,
    output_path: Optional[Path] = None,
    format: ExportFormat = ExportFormat.excel,
) -> str:
    """Export approved records to the specified format.
    
    Args:
        db_path: Path to SQLite database
        output_path: Output file path (for Excel) or spreadsheet ID (for Google Sheets)
        format: Export format - excel or google_sheets
        
    Returns:
        Path to exported file (Excel) or Google Sheets URL
        
    Raises:
        ValueError: If format is not supported or required config is missing
    """
    settings = load_settings()
    configure_logging(settings.log_level)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    
    approved = list_records(db, status=RecordStatus.approved)
    
    if not approved:
        logger.warning("No approved records to export")
        return ""
    
    if format == ExportFormat.excel:
        out = _resolve_path(output_path or settings.export_path, settings.project_root)
        out.parent.mkdir(parents=True, exist_ok=True)
        logger.info("Exporting %d approved records to Excel: %s", len(approved), out)
        return export_records_to_excel(approved, out)
    
    elif format == ExportFormat.google_sheets:
        # Validate Google Sheets configuration
        if not settings.google_sheets_credentials_file:
            raise ValueError(
                "Google Sheets export requires GOOGLE_SHEETS_CREDENTIALS_FILE. "
                "See .env.example for setup instructions."
            )
        
        credentials_path = _resolve_path(
            Path(settings.google_sheets_credentials_file), 
            settings.project_root
        )
        
        if not credentials_path.exists():
            raise ValueError(f"Google Sheets credentials file not found: {credentials_path}")
        
        spreadsheet_id = settings.google_sheets_spreadsheet_id
        worksheet_name = settings.google_sheets_worksheet_name
        
        logger.info(
            "Exporting %d approved records to Google Sheets (spreadsheet_id=%s, worksheet=%s)",
            len(approved), spreadsheet_id or "new", worksheet_name
        )
        
        return export_records_to_sheets(
            records=approved,
            credentials_file=credentials_path,
            spreadsheet_id=spreadsheet_id,
            worksheet_name=worksheet_name,
        )
    
    else:
        raise ValueError(f"Unsupported export format: {format}")


def edit_record(
    record_id: str,
    fields: dict,
    user: str = "ui",
    reason: str = "edit",
    db_path: Optional[Path] = None,
) -> None:
    """Update fields on a record and mark for review."""
    settings = load_settings()
    configure_logging(settings.log_level)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    update_record_fields(db, record_id, fields, user=user, reason=reason)
    logger.info("Record edited: %s (%s)", record_id, user)


def fetch_audit(record_id: Optional[str] = None, db_path: Optional[Path] = None):
    """Return audit entries (all or for a specific record)."""
    settings = load_settings()
    configure_logging(settings.log_level)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    return list_audit(db, record_id=record_id)


def clear_all_data(clear_audit: bool = True, db_path: Optional[Path] = None) -> tuple[int, int]:
    """Delete all records and optionally audit entries.
    
    Use for demo purposes or to reset the database.
    
    Args:
        clear_audit: If True, also clear audit_log table
        db_path: Optional override for database path
        
    Returns:
        Tuple of (records_deleted, audit_entries_deleted)
    """
    from techflow_automation.backend.storage import clear_database
    
    settings = load_settings()
    configure_logging(settings.log_level)
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    records_deleted, audit_deleted = clear_database(db, clear_audit=clear_audit)
    logger.info("Database cleared: %d records, %d audit entries deleted", records_deleted, audit_deleted)
    return records_deleted, audit_deleted


def get_db_stats(db_path: Optional[Path] = None) -> dict:
    """Get statistics about the database.
    
    Returns:
        Dictionary with record counts, status distribution, etc.
    """
    from techflow_automation.backend.storage import get_database_stats
    
    settings = load_settings()
    db = _resolve_path(db_path or settings.db_path, settings.project_root)
    init_db(db)
    return get_database_stats(db)
