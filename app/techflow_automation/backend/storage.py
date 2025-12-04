"""Lightweight SQLite storage and audit log for ExtractionData records."""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, List, Optional, Set

from techflow_automation.core.schema import ExtractionData, RecordStatus, ErrorCode, ExtractionStrategy

logger = logging.getLogger(__name__)

SCHEMA_RECORDS = """
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    source_file TEXT,
    created_at TEXT,
    updated_at TEXT,
    payload TEXT NOT NULL
);
"""

SCHEMA_AUDIT = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id TEXT NOT NULL,
    action TEXT NOT NULL,
    user TEXT,
    reason TEXT,
    ts TEXT NOT NULL
);
"""


def init_db(db_path: Path) -> None:
    """Initialize the SQLite database with required tables."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(SCHEMA_RECORDS)
        conn.execute(SCHEMA_AUDIT)
        conn.commit()


def _record_to_row(record: ExtractionData) -> tuple:
    """Flatten record to a tuple for SQLite insert/replace."""
    return (
        str(record.id),
        record.status.value,
        record.source_file,
        record.created_at.isoformat(),
        record.updated_at.isoformat(),
        record.json(),
    )


def _get_record_fingerprint(record: ExtractionData) -> Optional[str]:
    """Generate a fingerprint for duplicate detection based on record content.
    
    Strategy:
    - Primary: Use source_file basename (prevents re-importing same file)
    - Each unique file should produce exactly one record
    
    Returns:
        A string fingerprint, or None if no meaningful fingerprint can be generated
    """
    from pathlib import Path
    
    # Primary fingerprint: source file basename (handles re-imports of same file)
    # This is the most reliable way - each file should only be imported once
    if record.source_file:
        file_basename = Path(record.source_file).name
        return f"file:{file_basename}"
    
    # Fallback for records without source_file: content-based fingerprint
    # Use a combination of available unique identifiers
    import hashlib
    
    content_parts = []
    
    # Invoice number is strong identifier
    if record.invoice.invoice_number:
        content_parts.append(f"inv:{record.invoice.invoice_number}")
    
    # Email + name combination
    if record.contact.email:
        content_parts.append(record.contact.email.lower().strip())
    if record.contact.name:
        content_parts.append(record.contact.name.lower().strip())
    
    # Add message hash if available (to differentiate forms from same person)
    if record.message:
        msg_hash = hashlib.md5(record.message.encode()).hexdigest()[:8]
        content_parts.append(f"msg:{msg_hash}")
    
    if content_parts:
        return f"content:{':'.join(content_parts)}"
    
    return None


def _get_existing_fingerprints(conn: sqlite3.Connection) -> Set[str]:
    """Get fingerprints of all existing records for duplicate detection."""
    rows = conn.execute("SELECT payload FROM records").fetchall()
    fingerprints = set()
    for row in rows:
        rec = ExtractionData.parse_raw(row[0])
        fp = _get_record_fingerprint(rec)
        if fp:
            fingerprints.add(fp)
    return fingerprints


def save_records(
    db_path: Path, 
    records: Iterable[ExtractionData], 
    check_duplicates: bool = True,
    audit_extraction: bool = True,
) -> int:
    """Insert or replace a batch of records with optional duplicate detection.
    
    Args:
        db_path: Path to SQLite database
        records: Records to save
        check_duplicates: If True, skip records that already exist (based on fingerprint)
        audit_extraction: If True, create audit entries for BERT/LLM fixes
    
    Returns:
        Number of new records saved (excluding duplicates)
    """
    records_list = list(records)
    now = datetime.utcnow().isoformat()
    
    with sqlite3.connect(db_path) as conn:
        # Get existing fingerprints for duplicate detection
        existing_fps: Set[str] = set()
        if check_duplicates:
            existing_fps = _get_existing_fingerprints(conn)
        
        # Track fingerprints within this batch too (to handle duplicates within same batch)
        batch_fps: Set[str] = set()
        duplicates_skipped = 0
        records_to_save: List[ExtractionData] = []
        audit_entries: List[tuple] = []
        
        for rec in records_list:
            fp = _get_record_fingerprint(rec)
            
            # Check for duplicates - skip if already exists
            if check_duplicates and fp:
                if fp in existing_fps or fp in batch_fps:
                    duplicates_skipped += 1
                    logger.debug("Skipping duplicate record: %s (fingerprint=%s)", 
                                rec.source_file, fp)
                    continue  # Skip this record entirely
                batch_fps.add(fp)
            
            records_to_save.append(rec)
            
            # Create audit entry for extraction strategy if not base_parser
            if audit_extraction and rec.extraction_strategy:
                strategy = rec.extraction_strategy
                # Format the original errors that were fixed
                fixed_errors = ""
                if rec.original_errors:
                    fixed_errors = ", ".join(e.value for e in rec.original_errors)
                
                if strategy == ExtractionStrategy.bert_fallback:
                    reason = f"BERT NER model fixed: [{fixed_errors}]" if fixed_errors else "BERT NER model applied (no errors fixed)"
                    audit_entries.append((
                        str(rec.id),
                        "BERT_EXTRACTION",
                        "system",
                        reason,
                        now,
                    ))
                elif strategy == ExtractionStrategy.llm_fallback:
                    reason = f"LLM API fixed: [{fixed_errors}]" if fixed_errors else "LLM API applied (no errors fixed)"
                    audit_entries.append((
                        str(rec.id),
                        "LLM_EXTRACTION",
                        "system",
                        reason,
                        now,
                    ))
        
        if duplicates_skipped:
            logger.info("Skipped %d duplicate records (already in database)", duplicates_skipped)
        
        if records_to_save:
            conn.executemany(
                """
                INSERT OR REPLACE INTO records (id, status, source_file, created_at, updated_at, payload)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (_record_to_row(r) for r in records_to_save),
            )
            
            # Insert audit entries for extraction strategies
            if audit_entries:
                conn.executemany(
                    """
                    INSERT INTO audit_log (record_id, action, user, reason, ts)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    audit_entries,
                )
                logger.info("Created %d audit entries for extraction strategies", len(audit_entries))
            
            conn.commit()
            logger.info("Saved %d new records to database", len(records_to_save))
        
        return len(records_to_save)


def list_records(db_path: Path, status: Optional[RecordStatus] = None) -> List[ExtractionData]:
    """Fetch records, optionally filtered by status."""
    with sqlite3.connect(db_path) as conn:
        if status:
            rows = conn.execute(
                "SELECT payload FROM records WHERE status = ?", (status.value,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT payload FROM records").fetchall()
    return [ExtractionData.parse_raw(row[0]) for row in rows]


def update_status(
    db_path: Path,
    record_id: str,
    new_status: RecordStatus,
    user: str = "system",
    reason: str = "",
) -> None:
    """Update record status and append an audit entry."""
    now = datetime.utcnow().isoformat()
    with sqlite3.connect(db_path) as conn:
        payload_row = conn.execute(
            "SELECT payload FROM records WHERE id = ?", (record_id,)
        ).fetchone()
        if not payload_row:
            raise ValueError(f"Record {record_id} not found")
        record = ExtractionData.parse_raw(payload_row[0])
        record.status = new_status
        record.updated_at = datetime.fromisoformat(now)
        # Save updated record
        conn.execute(
            """
            UPDATE records SET status = ?, updated_at = ?, payload = ?
            WHERE id = ?
            """,
            (new_status.value, now, record.json(), record_id),
        )
        # Append audit entry
        conn.execute(
            """
            INSERT INTO audit_log (record_id, action, user, reason, ts)
            VALUES (?, ?, ?, ?, ?)
            """,
            (record_id, new_status.value, user, reason, now),
        )
        conn.commit()


def update_record_fields(
    db_path: Path,
    record_id: str,
    fields: dict,
    user: str = "system",
    reason: str = "edit",
) -> None:
    """Update selected fields on a record and clear errors/warnings.
    
    The record's status is preserved (not changed to NEEDS_REVIEW).
    Only records with extraction errors should have NEEDS_REVIEW status.
    """
    now = datetime.utcnow().isoformat()
    with sqlite3.connect(db_path) as conn:
        payload_row = conn.execute(
            "SELECT payload FROM records WHERE id = ?", (record_id,)
        ).fetchone()
        if not payload_row:
            raise ValueError(f"Record {record_id} not found")
        record = ExtractionData.parse_raw(payload_row[0])

        # Apply updates
        if "client_name" in fields:
            record.contact.name = fields["client_name"]
        if "email" in fields:
            record.contact.email = fields["email"]
        if "phone" in fields:
            record.contact.phone = fields["phone"]
        if "company" in fields:
            record.contact.company = fields["company"]
        if "invoice_number" in fields:
            record.invoice.invoice_number = fields["invoice_number"]
        if "invoice_date" in fields:
            date_str = fields["invoice_date"]
            try:
                record.invoice.invoice_date = (
                    datetime.fromisoformat(date_str).date() if date_str else None
                )
            except ValueError:
                record.invoice.invoice_date = None
        if "amount_total" in fields:
            amt = fields["amount_total"]
            try:
                dec = Decimal(amt) if amt not in (None, "") else None
                # Quantize to 2 decimal places for currency consistency
                record.amounts.total = dec.quantize(Decimal("0.01")) if dec is not None else None
            except (InvalidOperation, ValueError):
                record.amounts.total = None
        if "currency" in fields:
            record.amounts.currency = fields["currency"]
        if "service_interest" in fields:
            record.service_interest = fields["service_interest"]
        if "message" in fields:
            record.message = fields["message"]
        if "priority" in fields:
            record.priority = fields["priority"]

        # Set status to EDITED when user modifies the record
        record.status = RecordStatus.edited
        # Clear errors/warnings since the user is correcting the data
        record.errors = []
        record.warnings = []
        record.updated_at = datetime.fromisoformat(now)

        conn.execute(
            """
            UPDATE records SET status = ?, updated_at = ?, payload = ?
            WHERE id = ?
            """,
            (record.status.value, now, record.json(), record_id),
        )
        conn.execute(
            """
            INSERT INTO audit_log (record_id, action, user, reason, ts)
            VALUES (?, ?, ?, ?, ?)
            """,
            (record_id, "EDIT", user, reason, now),
        )
        conn.commit()


def append_audit(
    db_path: Path,
    record_id: str,
    action: str,
    user: str = "system",
    reason: str = "",
) -> None:
    """Add an audit trail entry."""
    now = datetime.utcnow().isoformat()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_log (record_id, action, user, reason, ts)
            VALUES (?, ?, ?, ?, ?)
            """,
            (record_id, action, user, reason, now),
        )
        conn.commit()


def list_audit(db_path: Path, record_id: Optional[str] = None) -> List[dict]:
    """Return audit entries, optionally filtered by record."""
    with sqlite3.connect(db_path) as conn:
        if record_id:
            rows = conn.execute(
                "SELECT record_id, action, user, reason, ts FROM audit_log WHERE record_id = ? ORDER BY ts",
                (record_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT record_id, action, user, reason, ts FROM audit_log ORDER BY ts"
            ).fetchall()
    return [
        {
            "record_id": r[0],
            "action": r[1],
            "user": r[2],
            "reason": r[3],
            "ts": r[4],
        }
        for r in rows
    ]


def clear_database(db_path: Path, clear_audit: bool = True) -> tuple[int, int]:
    """Delete all records and optionally audit entries.
    
    Args:
        db_path: Path to SQLite database
        clear_audit: If True, also clear audit_log table
        
    Returns:
        Tuple of (records_deleted, audit_entries_deleted)
    """
    with sqlite3.connect(db_path) as conn:
        # Count records before deletion
        records_count = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        audit_count = 0
        
        # Delete records
        conn.execute("DELETE FROM records")
        
        # Optionally delete audit log
        if clear_audit:
            audit_count = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
            conn.execute("DELETE FROM audit_log")
        
        conn.commit()
        logger.info(f"Cleared database: {records_count} records, {audit_count} audit entries")
        
    return records_count, audit_count


def get_database_stats(db_path: Path) -> dict:
    """Get statistics about the database.
    
    Returns:
        Dictionary with record counts, status distribution, etc.
    """
    with sqlite3.connect(db_path) as conn:
        total_records = conn.execute("SELECT COUNT(*) FROM records").fetchone()[0]
        audit_entries = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        
        # Status distribution
        status_rows = conn.execute(
            "SELECT status, COUNT(*) FROM records GROUP BY status"
        ).fetchall()
        status_counts = {row[0]: row[1] for row in status_rows}
        
    return {
        "total_records": total_records,
        "audit_entries": audit_entries,
        "status_counts": status_counts,
    }
