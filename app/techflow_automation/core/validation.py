"""Validation and normalization utilities for extracted records.

All parsing/cleaning logic should flow through here to keep behavior consistent.
"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Dict, Optional, Tuple

from pydantic import EmailStr, ValidationError

from .schema import (
    Amounts,
    ContactInfo,
    ErrorCode,
    ExtractionData,
    InvoiceInfo,
    RecordStatus,
    SourceType,
)


DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y")
# Note: keep this small and deterministic; avoid fuzzy parsing to retain predictable validation.


def parse_date(value: str) -> Optional[date]:
    """Try multiple date formats and return a date object or None."""
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def parse_amount(value: str) -> Tuple[Optional[Decimal], Optional[str]]:
    """Extract a Decimal amount and optional currency code/symbol."""
    currency_match = re.search(r"([€$]|[A-Z]{3})", value)
    currency = currency_match.group(1) if currency_match else None
    numeric = re.sub(r"[^0-9.,-]", "", value).replace(",", ".")
    try:
        amount = Decimal(numeric)
    except (InvalidOperation, ValueError):
        amount = None
    return amount, currency


def normalize_email(value: str) -> Optional[str]:
    """Validate and normalize email to lowercase; return None if invalid."""
    candidate = value.strip().lower()
    # Fast fail: must contain '@'
    if "@" not in candidate:
        return None
    try:
        validated = EmailStr(candidate)
        return str(validated)
    except ValidationError:
        return None


def normalize_phone(value: str) -> str:
    """Basic phone normalization (keep digits and leading +)."""
    cleaned = re.sub(r"[^\d+]", "", value)
    return cleaned


def validate_record(raw: Dict[str, str], source_type: SourceType, source_file: str) -> ExtractionData:
    """Convert raw extracted fields to a normalized ExtractionData with error codes.
    
    Required fields per source type (NEEDS_REVIEW if missing):
    - INVOICE: (name AND email AND phone) OR amount - need contact info OR amount
    - FORM: email AND phone - need both contact methods
    - EMAIL: email - must have valid email
    """
    errors: list[ErrorCode] = []
    warnings: list[str] = []

    name = raw.get("client_name") or raw.get("name")
    email_raw = raw.get("email")
    phone_raw = raw.get("phone") or raw.get("telephone")
    company = raw.get("company")
    message = raw.get("message") or raw.get("notes")
    service_interest = raw.get("service_interest") or raw.get("subject")
    priority = raw.get("priority", "Medium")

    invoice_number = raw.get("invoice_number")
    invoice_date_raw = raw.get("invoice_date")
    amount_raw = raw.get("amount_total") or raw.get("total_amount") or raw.get("amount")

    # ===========================================
    # EMAIL VALIDATION (common for all types)
    # ===========================================
    email: Optional[str] = None
    email_valid = False
    if email_raw:
        validated_email = normalize_email(email_raw)
        if validated_email is None:
            errors.append(ErrorCode.invalid_email)
        else:
            email = validated_email
            email_valid = True

    # Phone normalization (not strict validation, just cleaning)
    phone = normalize_phone(phone_raw) if phone_raw else None
    phone_valid = bool(phone)

    # Date validation
    invoice_date = None
    if invoice_date_raw:
        invoice_date = parse_date(invoice_date_raw)
        if invoice_date is None:
            errors.append(ErrorCode.bad_date)

    # Amount validation
    amount_total = None
    currency = None
    amount_valid = False
    if amount_raw:
        amount_total, currency = parse_amount(amount_raw)
        if amount_total is None:
            errors.append(ErrorCode.bad_amount)
        else:
            amount_valid = True

    # ===========================================
    # SOURCE-SPECIFIC REQUIRED FIELDS
    # ===========================================
    
    if source_type == SourceType.invoice:
        # INVOICE: needs (name AND email AND phone) OR amount
        has_contact_info = bool(name) and email_valid and phone_valid
        if not has_contact_info and not amount_valid:
            errors.append(ErrorCode.missing_field)
    
    elif source_type == SourceType.form:
        # FORM: needs email AND phone
        if not email_valid:
            errors.append(ErrorCode.missing_field)
        if not phone_valid:
            errors.append(ErrorCode.missing_field)
    
    elif source_type == SourceType.email:
        # EMAIL: needs email
        if not email_valid:
            errors.append(ErrorCode.missing_field)

    contact = ContactInfo(name=name, email=email, phone=phone, company=company)
    invoice = InvoiceInfo(invoice_number=invoice_number, invoice_date=invoice_date)
    amounts = Amounts(total=amount_total, currency=currency)

    status = RecordStatus.needs_review if errors else RecordStatus.new

    record = ExtractionData(
        source_file=source_file,
        source_type=source_type,
        contact=contact,
        invoice=invoice,
        amounts=amounts,
        service_interest=service_interest,
        message=message,
        priority=priority,
        status=status,
        errors=errors,
        warnings=warnings,
        raw_fields=raw,
    )
    return record
