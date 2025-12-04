from pathlib import Path

import pytest

from techflow_automation.core.schema import ErrorCode, RecordStatus, SourceType
from techflow_automation.backend.ingestion.email_parser import parse_email_file
from techflow_automation.backend.ingestion.forms_parser import parse_form_file
from techflow_automation.backend.ingestion.invoice_parser import parse_invoice_file


def _get_sample_file(dir_path: Path, patterns: list[str]) -> Path:
    for pattern in patterns:
        for candidate in dir_path.glob(pattern):
            return candidate
    return None  # type: ignore[return-value]


@pytest.mark.integration
def test_parse_real_email_sample():
    # Integration: parse a real sample email file
    data_root = Path(__file__).resolve().parents[1] / "data" / "input" / "emails"
    sample = _get_sample_file(data_root, ["*.eml"])
    if not sample:
        pytest.skip("No sample .eml files found in data/emails")

    record = parse_email_file(sample)

    assert record.source_type == SourceType.email
    assert record.status in {RecordStatus.new, RecordStatus.needs_review, RecordStatus.error}
    # At least ensure we collected something (raw fields not empty)
    assert record.raw_fields is not None
    # If missing email, we expect an invalid/missing error
    if not record.contact.email:
        assert any(
            err in record.errors for err in (ErrorCode.invalid_email, ErrorCode.missing_field)
        )


@pytest.mark.integration
def test_parse_real_form_sample():
    # Integration: parse a real sample form file
    data_root = Path(__file__).resolve().parents[1] / "data" / "input" / "forms"
    sample = _get_sample_file(data_root, ["*.html", "*.htm"])
    if not sample:
        pytest.skip("No sample form files found in data/forms")

    record = parse_form_file(sample)

    assert record.source_type == SourceType.form
    assert record.status in {RecordStatus.new, RecordStatus.needs_review, RecordStatus.error}
    assert record.raw_fields is not None


@pytest.mark.integration
def test_parse_real_invoice_sample():
    # Integration: parse a real sample invoice file
    data_root = Path(__file__).resolve().parents[1] / "data" / "input" / "invoices"
    sample = _get_sample_file(data_root, ["*.html", "*.htm"])
    if not sample:
        pytest.skip("No sample invoice files found in data/invoices")

    record = parse_invoice_file(sample)

    assert record.source_type == SourceType.invoice
    assert record.status in {RecordStatus.new, RecordStatus.needs_review, RecordStatus.error}
    assert record.raw_fields is not None
