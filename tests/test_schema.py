"""Tests for core schema models and enums."""
import pytest
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from techflow_automation.core.schema import (
    # Enums
    SourceType,
    RecordStatus,
    ErrorCode,
    ExtractionStrategy,
    # Models
    ContactInfo,
    InvoiceInfo,
    Amounts,
    ExtractionData,
)


# =============================================================================
# ENUM TESTS
# =============================================================================

class TestSourceType:
    """Tests for SourceType enum."""

    def test_source_type_values(self):
        """All expected source types should exist."""
        assert SourceType.form.value == "FORM"
        assert SourceType.email.value == "EMAIL"
        assert SourceType.invoice.value == "INVOICE"

    def test_source_type_from_string(self):
        """Should create from string value."""
        assert SourceType("FORM") == SourceType.form
        assert SourceType("EMAIL") == SourceType.email


class TestRecordStatus:
    """Tests for RecordStatus enum."""

    def test_record_status_values(self):
        """All expected statuses should exist."""
        assert RecordStatus.new.value == "NEW"
        assert RecordStatus.needs_review.value == "NEEDS_REVIEW"
        assert RecordStatus.approved.value == "APPROVED"
        assert RecordStatus.rejected.value == "REJECTED"
        assert RecordStatus.error.value == "ERROR"

    def test_record_status_string_enum(self):
        """RecordStatus should be a string enum for JSON serialization."""
        assert isinstance(RecordStatus.new, str)
        assert RecordStatus.new == "NEW"


class TestErrorCode:
    """Tests for ErrorCode enum."""

    def test_error_code_values(self):
        """All expected error codes should exist."""
        assert ErrorCode.missing_field.value == "MISSING_FIELD"
        assert ErrorCode.bad_date.value == "BAD_DATE"
        assert ErrorCode.bad_amount.value == "BAD_AMOUNT"
        assert ErrorCode.invalid_email.value == "INVALID_EMAIL"
        assert ErrorCode.invalid_phone.value == "INVALID_PHONE"
        assert ErrorCode.parse_error.value == "PARSE_ERROR"
        assert ErrorCode.duplicate.value == "DUPLICATE"


class TestExtractionStrategy:
    """Tests for ExtractionStrategy enum."""

    def test_extraction_strategy_values(self):
        """All extraction strategies should exist."""
        assert ExtractionStrategy.base_parser.value == "BASE_PARSER"
        assert ExtractionStrategy.bert_fallback.value == "BERT_FALLBACK"
        assert ExtractionStrategy.llm_fallback.value == "LLM_FALLBACK"
        assert ExtractionStrategy.manual.value == "MANUAL"


# =============================================================================
# MODEL TESTS
# =============================================================================

class TestContactInfo:
    """Tests for ContactInfo model."""

    def test_contact_info_defaults(self):
        """ContactInfo should have all fields defaulting to None."""
        contact = ContactInfo()
        assert contact.name is None
        assert contact.email is None
        assert contact.phone is None
        assert contact.company is None

    def test_contact_info_with_values(self):
        """ContactInfo should accept all fields."""
        contact = ContactInfo(
            name="John Doe",
            email="john@example.com",
            phone="+1234567890",
            company="Acme Inc",
        )
        assert contact.name == "John Doe"
        assert contact.email == "john@example.com"
        assert contact.phone == "+1234567890"
        assert contact.company == "Acme Inc"

    def test_contact_info_dict(self):
        """ContactInfo should serialize to dict."""
        contact = ContactInfo(name="Test")
        d = contact.dict()
        assert "name" in d
        assert d["name"] == "Test"


class TestInvoiceInfo:
    """Tests for InvoiceInfo model."""

    def test_invoice_info_defaults(self):
        """InvoiceInfo should have all fields defaulting to None."""
        invoice = InvoiceInfo()
        assert invoice.invoice_number is None
        assert invoice.invoice_date is None
        assert invoice.due_date is None

    def test_invoice_info_with_dates(self):
        """InvoiceInfo should accept date objects."""
        invoice = InvoiceInfo(
            invoice_number="INV-001",
            invoice_date=date(2024, 3, 15),
            due_date=date(2024, 4, 15),
        )
        assert invoice.invoice_number == "INV-001"
        assert invoice.invoice_date == date(2024, 3, 15)
        assert invoice.due_date == date(2024, 4, 15)


class TestAmounts:
    """Tests for Amounts model."""

    def test_amounts_defaults(self):
        """Amounts should have all fields defaulting to None."""
        amounts = Amounts()
        assert amounts.net is None
        assert amounts.vat is None
        assert amounts.total is None
        assert amounts.currency is None

    def test_amounts_with_decimals(self):
        """Amounts should accept Decimal values."""
        amounts = Amounts(
            net=Decimal("100.00"),
            vat=Decimal("24.00"),
            total=Decimal("124.00"),
            currency="EUR",
        )
        assert amounts.net == Decimal("100.00")
        assert amounts.vat == Decimal("24.00")
        assert amounts.total == Decimal("124.00")
        assert amounts.currency == "EUR"


class TestExtractionData:
    """Tests for main ExtractionData model."""

    def test_extraction_data_required_fields(self):
        """ExtractionData requires source_file and source_type."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        assert data.source_file == "test.html"
        assert data.source_type == SourceType.form

    def test_extraction_data_auto_generates_id(self):
        """ExtractionData should auto-generate UUID."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        assert isinstance(data.id, UUID)

    def test_extraction_data_auto_generates_timestamps(self):
        """ExtractionData should auto-generate timestamps."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        assert isinstance(data.extraction_date, datetime)
        assert isinstance(data.created_at, datetime)
        assert isinstance(data.updated_at, datetime)

    def test_extraction_data_default_status(self):
        """ExtractionData should default to NEEDS_REVIEW status."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        assert data.status == RecordStatus.needs_review

    def test_extraction_data_default_strategy(self):
        """ExtractionData should default to base_parser strategy."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        assert data.extraction_strategy == ExtractionStrategy.base_parser

    def test_extraction_data_nested_models(self):
        """ExtractionData should contain nested models."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.invoice,
            contact=ContactInfo(name="Test User"),
            invoice=InvoiceInfo(invoice_number="INV-001"),
            amounts=Amounts(total=Decimal("100.00")),
        )
        assert data.contact.name == "Test User"
        assert data.invoice.invoice_number == "INV-001"
        assert data.amounts.total == Decimal("100.00")

    def test_extraction_data_errors_list(self):
        """ExtractionData should accept error codes list."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
            errors=[ErrorCode.missing_field, ErrorCode.bad_date],
        )
        assert ErrorCode.missing_field in data.errors
        assert ErrorCode.bad_date in data.errors

    def test_extraction_data_original_errors_list(self):
        """ExtractionData should track original errors for audit."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
            original_errors=[ErrorCode.missing_field],
        )
        assert ErrorCode.missing_field in data.original_errors

    def test_extraction_data_raw_fields(self):
        """ExtractionData should store raw fields dict."""
        raw = {"field1": "value1", "field2": "value2"}
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
            raw_fields=raw,
        )
        assert data.raw_fields == raw

    def test_extraction_data_priority_default(self):
        """ExtractionData should default to Medium priority."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        assert data.priority == "Medium"

    def test_extraction_data_extraction_attempts(self):
        """ExtractionData should track extraction attempts."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
            extraction_attempts=3,
        )
        assert data.extraction_attempts == 3

    def test_extraction_data_json_serialization(self):
        """ExtractionData should serialize to JSON."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
            contact=ContactInfo(name="Test"),
        )
        json_str = data.json()
        assert "test.html" in json_str
        assert "FORM" in json_str
        assert "Test" in json_str

    def test_extraction_data_dict_serialization(self):
        """ExtractionData should serialize to dict."""
        data = ExtractionData(
            source_file="test.html",
            source_type=SourceType.form,
        )
        d = data.dict()
        assert d["source_file"] == "test.html"
        assert d["source_type"] == SourceType.form
        assert "contact" in d
        assert "invoice" in d
        assert "amounts" in d
