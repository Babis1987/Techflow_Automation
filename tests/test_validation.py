import pytest

from techflow_automation.core.schema import ErrorCode, RecordStatus, SourceType
from techflow_automation.core.validation import validate_record


def test_validate_record_success():
    # Happy-path: valid email/date/amount → status NEW, no errors
    raw = {
        "client_name": "Alice Example",
        "email": "alice@example.com",
        "phone": "+30 210 1234567",
        "invoice_number": "INV-100",
        "invoice_date": "2024-01-15",
        "amount_total": "€123.45",
    }

    record = validate_record(raw, SourceType.invoice, "dummy_invoice.html")

    assert record.status == RecordStatus.new
    assert record.contact.email == "alice@example.com"
    assert record.invoice.invoice_number == "INV-100"
    assert record.amounts.total is not None
    assert record.errors == []


def test_validate_record_invalid_email_and_date():
    # Invalid email and date should produce corresponding error codes and needs_review status
    raw = {
        "client_name": "Bob",
        "email": "not-an-email",
        "invoice_date": "31-31-2024",  # invalid date
        "amount_total": "$50.00",
    }

    record = validate_record(raw, SourceType.invoice, "bad_invoice.html")

    assert RecordStatus.needs_review == record.status
    assert ErrorCode.invalid_email in record.errors
    assert ErrorCode.bad_date in record.errors



def test_validate_record_form_missing_phone():
    # FORM: needs email AND phone - missing phone triggers NEEDS_REVIEW
    raw = {
        "client_name": "Charlie",
        "email": "charlie@example.com",
    }

    record = validate_record(raw, SourceType.form, "form1.html")

    # Missing phone should set NEEDS_REVIEW for forms
    assert record.status == RecordStatus.needs_review
    assert ErrorCode.missing_field in record.errors


def test_validate_record_form_complete():
    # FORM with email AND phone should be NEW
    raw = {
        "client_name": "Charlie",
        "email": "charlie@example.com",
        "phone": "210-1234567",
    }

    record = validate_record(raw, SourceType.form, "form1.html")

    assert record.status == RecordStatus.new
    assert ErrorCode.missing_field not in record.errors


def test_validate_record_invoice_with_amount():
    # INVOICE: with amount should be NEW (even without contact info)
    raw = {
        "invoice_number": "INV-001",
        "amount_total": "€500.00",
    }

    record = validate_record(raw, SourceType.invoice, "invoice.html")

    assert record.status == RecordStatus.new
    assert ErrorCode.missing_field not in record.errors


def test_validate_record_invoice_with_contact():
    # INVOICE: with name+email+phone should be NEW (even without amount)
    raw = {
        "client_name": "Alice",
        "email": "alice@example.com",
        "phone": "210-9999999",
    }

    record = validate_record(raw, SourceType.invoice, "invoice.html")

    assert record.status == RecordStatus.new
    assert ErrorCode.missing_field not in record.errors


def test_validate_record_invoice_incomplete():
    # INVOICE: without amount AND without full contact -> NEEDS_REVIEW
    raw = {
        "client_name": "Alice",
        "email": "alice@example.com",
        # missing phone and amount
    }

    record = validate_record(raw, SourceType.invoice, "invoice.html")

    assert record.status == RecordStatus.needs_review
    assert ErrorCode.missing_field in record.errors


def test_validate_record_email_valid():
    # EMAIL: with valid email should be NEW
    raw = {
        "email": "sender@example.com",
        "message": "Hello",
    }

    record = validate_record(raw, SourceType.email, "email.eml")

    assert record.status == RecordStatus.new
    assert ErrorCode.missing_field not in record.errors


def test_validate_record_email_missing():
    # EMAIL: without email should be NEEDS_REVIEW
    raw = {
        "client_name": "Someone",
        "message": "Hello",
    }

    record = validate_record(raw, SourceType.email, "email.eml")

    assert record.status == RecordStatus.needs_review
    assert ErrorCode.missing_field in record.errors
