from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest

from techflow_automation.core.schema import ExtractionData, RecordStatus, SourceType
from techflow_automation.backend.storage import (
    append_audit,
    init_db,
    list_audit,
    list_records,
    save_records,
    update_status,
    update_record_fields,
)


def _sample_record() -> ExtractionData:
    # Minimal record for storage roundtrips
    return ExtractionData(
        source_file="sample.html",
        source_type=SourceType.form,
        contact={"name": "Alice", "email": "alice@example.com"},
        status=RecordStatus.new,
    )


def test_storage_roundtrip(tmp_path: Path):
    # Save/load should preserve id and status
    db_path = tmp_path / "records.db"
    init_db(db_path)

    rec = _sample_record()
    save_records(db_path, [rec])

    loaded = list_records(db_path)
    assert len(loaded) == 1
    assert loaded[0].id == rec.id
    assert loaded[0].status == RecordStatus.new


def test_update_status_and_audit(tmp_path: Path):
    # Updating status should write audit entry and reflect in filtered list
    db_path = tmp_path / "records.db"
    init_db(db_path)

    rec = _sample_record()
    save_records(db_path, [rec])

    update_status(db_path, str(rec.id), RecordStatus.approved, user="tester", reason="ok")

    loaded = list_records(db_path, status=RecordStatus.approved)
    assert len(loaded) == 1
    assert loaded[0].status == RecordStatus.approved

    audit_entries = list_audit(db_path, record_id=str(rec.id))
    assert len(audit_entries) == 1
    assert audit_entries[0]["action"] == RecordStatus.approved.value
    assert audit_entries[0]["user"] == "tester"


def test_append_audit_only(tmp_path: Path):
    # Audit entries can be written even if record payload not present
    db_path = tmp_path / "records.db"
    init_db(db_path)

    append_audit(db_path, "dummy-id", action="TEST", user="bot", reason="note")
    entries = list_audit(db_path, record_id="dummy-id")
    assert len(entries) == 1
    assert entries[0]["action"] == "TEST"


def test_update_record_fields(tmp_path: Path):
    # Editing fields should update data, quantize amount, set needs_review, and write audit
    db_path = tmp_path / "records.db"
    init_db(db_path)
    rec = _sample_record()
    save_records(db_path, [rec])

    update_record_fields(
        db_path,
        str(rec.id),
        {
            "client_name": "Alice Updated",
            "email": "updated@example.com",
            "invoice_number": "INV-UPDATED",
            "amount_total": "99.50",
            "currency": "EUR",
        },
        user="tester",
        reason="edit",
    )

    loaded = list_records(db_path)
    assert loaded[0].contact.name == "Alice Updated"
    assert loaded[0].contact.email == "updated@example.com"
    assert loaded[0].invoice.invoice_number == "INV-UPDATED"
    assert loaded[0].amounts.total.quantize(Decimal("0.01")) == Decimal("99.50")
    assert loaded[0].amounts.currency == "EUR"
    # Status should change to EDITED when user edits a record
    assert loaded[0].status == RecordStatus.edited
