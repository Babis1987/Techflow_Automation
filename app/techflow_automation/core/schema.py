"""Domain models and enums used across parsing, validation, and UI layers.

Keep this as the single source of truth for field names/statuses/errors so that
parsers, validators, storage, and UI stay consistent.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, EmailStr, Field


class SourceType(str, Enum):
    """Supported input sources."""

    form = "FORM"
    email = "EMAIL"
    invoice = "INVOICE"


class RecordStatus(str, Enum):
    """Lifecycle status for a record (drives UI and exports)."""

    new = "NEW"
    needs_review = "NEEDS_REVIEW"
    edited = "EDITED"
    approved = "APPROVED"
    rejected = "REJECTED"
    error = "ERROR"


class ErrorCode(str, Enum):
    """Structured error/warning codes so UI can render consistent badges."""

    missing_field = "MISSING_FIELD"
    bad_date = "BAD_DATE"
    bad_amount = "BAD_AMOUNT"
    invalid_email = "INVALID_EMAIL"
    invalid_phone = "INVALID_PHONE"
    parse_error = "PARSE_ERROR"
    duplicate = "DUPLICATE"


class ContactInfo(BaseModel):
    """Customer/contact-related fields."""

    name: Optional[str] = None
    # Email is kept as string; validation occurs in normalization to avoid raising here.
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None


class InvoiceInfo(BaseModel):
    """Invoice metadata."""

    invoice_number: Optional[str] = None
    invoice_date: Optional[date] = None
    due_date: Optional[date] = None


class Amounts(BaseModel):
    """Financial amounts. Use Decimal for accuracy."""

    net: Optional[Decimal] = None
    vat: Optional[Decimal] = None
    total: Optional[Decimal] = None
    currency: Optional[str] = None


class ExtractionStrategy(str, Enum):
    """Tracks which extraction method succeeded for a record."""

    base_parser = "BASE_PARSER"
    bert_fallback = "BERT_FALLBACK"
    llm_fallback = "LLM_FALLBACK"
    manual = "MANUAL"


class ExtractionData(BaseModel):
    """Normalized record used by parsers, UI, and exporters."""

    id: UUID = Field(default_factory=uuid4)
    source_file: str
    source_type: SourceType
    extraction_date: datetime = Field(default_factory=datetime.utcnow)

    contact: ContactInfo = Field(default_factory=ContactInfo)
    invoice: InvoiceInfo = Field(default_factory=InvoiceInfo)
    amounts: Amounts = Field(default_factory=Amounts)

    service_interest: Optional[str] = None
    message: Optional[str] = None
    priority: str = "Medium"

    status: RecordStatus = RecordStatus.needs_review
    errors: List[ErrorCode] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)

    raw_fields: Dict[str, str] = Field(default_factory=dict)
    raw_text: Optional[str] = None
    
    # Extraction tracking
    extraction_strategy: Optional[ExtractionStrategy] = ExtractionStrategy.base_parser
    extraction_attempts: int = 1
    # Stores errors that existed BEFORE a successful fallback fix
    original_errors: List[ErrorCode] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        arbitrary_types_allowed = True
