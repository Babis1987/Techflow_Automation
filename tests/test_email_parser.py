from email.message import EmailMessage
from pathlib import Path

from techflow_automation.core.schema import ErrorCode, RecordStatus, SourceType
from techflow_automation.backend.ingestion.email_parser import parse_email_file


def test_parse_email_file(tmp_path: Path):
    # Valid .eml parsing with invoice/amount detection
    msg = EmailMessage()
    msg["From"] = "bob@example.com"
    msg["To"] = "ops@example.com"
    msg["Subject"] = "Invoice INV-1001"
    msg.set_content("Please process invoice INV-1001 for $42.50 ASAP.")

    file_path = tmp_path / "email1.eml"
    with file_path.open("wb") as f:
        f.write(msg.as_bytes())

    record = parse_email_file(file_path)

    assert record.source_type == SourceType.email
    assert record.contact.email == "bob@example.com"
    assert record.invoice.invoice_number == "INV-1001"
    assert record.amounts.total is not None
    assert record.status in {RecordStatus.new, RecordStatus.needs_review}


def test_parse_email_invalid_from(tmp_path: Path):
    # Invalid From address should flag INVALID_EMAIL and set needs_review
    msg = EmailMessage()
    msg["From"] = "not-an-email"
    msg["To"] = "ops@example.com"
    msg["Subject"] = "Invoice INV-2002"
    msg.set_content("Amount due €10.00")

    file_path = tmp_path / "email_bad.eml"
    with file_path.open("wb") as f:
        f.write(msg.as_bytes())

    record = parse_email_file(file_path)

    assert ErrorCode.invalid_email in record.errors
    assert record.status == RecordStatus.needs_review
