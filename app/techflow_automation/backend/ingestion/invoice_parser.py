"""Parser for invoice HTML/PDF-like files."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict

from bs4 import BeautifulSoup

from techflow_automation.core.schema import SourceType
from techflow_automation.core.validation import validate_record


def extract_fields_from_invoice_html(soup: BeautifulSoup, text: str) -> Dict[str, str]:
    """Extract fields from invoice HTML using both structure and text heuristics."""
    fields: Dict[str, str] = {}

    # Invoice number patterns (TF-2024-001, INV-123, etc.)
    inv_patterns = [
        r"\b(TF[-_]?\d{4}[-_]\d+)\b",  # TF-2024-001 format
        r"\b(INV[-_]?[0-9][0-9A-Za-z-]*)\b",  # INV-123 format
        r"Αριθμός[:\s]*([A-Z0-9-]+)",  # Greek "Αριθμός: XXX"
        r"Invoice\s*(?:No|Number|#)?[:\s]*([A-Z0-9-]+)",  # English
    ]
    for pattern in inv_patterns:
        inv_match = re.search(pattern, text, flags=re.IGNORECASE)
        if inv_match:
            fields["invoice_number"] = inv_match.group(1)
            break

    # Date patterns
    date_patterns = [
        r"Ημερομηνία[:\s]*(\d{2}/\d{2}/\d{4})",  # Greek format
        r"Date[:\s]*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
        r"(\d{4}-\d{2}-\d{2})",  # ISO format
        r"(\d{2}/\d{2}/\d{4})",  # DD/MM/YYYY
    ]
    for pattern in date_patterns:
        date_match = re.search(pattern, text, flags=re.IGNORECASE)
        if date_match:
            fields["invoice_date"] = date_match.group(1)
            break

    # Total amount - look for ΣΥΝΟΛΟ or Total with currency
    total_patterns = [
        r"ΣΥΝΟΛΟ[:\s]*[€$]?\s*([\d,\.]+)",  # Greek ΣΥΝΟΛΟ
        r"Total[:\s]*[€$]?\s*([\d,\.]+)",  # English Total
        r"[€$]\s*([\d,]+\.\d{2})",  # Currency with decimal (€1,054.00)
    ]
    for pattern in total_patterns:
        amount_match = re.search(pattern, text, flags=re.IGNORECASE)
        if amount_match:
            amount_str = amount_match.group(1).replace(",", "")
            fields["amount_total"] = f"€{amount_str}"
            break

    # Extract client/company name - look for "Πελάτης:" section
    client_patterns = [
        r"Πελάτης[:\s]*\n?\s*([A-Za-z\u0370-\u03FF\s]+(?:Ltd|ΑΕ|ΕΠΕ|ΙΚΕ)?)",  # Greek + company suffix
        r"Customer[:\s]*\n?\s*([A-Za-z\s]+(?:Ltd|Inc|LLC)?)",  # English
        r"Bill\s*To[:\s]*\n?\s*([A-Za-z\s]+)",
    ]
    for pattern in client_patterns:
        client_match = re.search(pattern, text, flags=re.IGNORECASE)
        if client_match:
            company = client_match.group(1).strip()
            # Clean up - remove trailing whitespace and limit length
            company = " ".join(company.split())[:100]
            if len(company) > 3:  # Sanity check
                fields["company"] = company
                fields["client_name"] = company  # Use company as client name
            break

    # Extract email if present (usually seller's email)
    email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", text)
    if email_match:
        fields["email"] = email_match.group(0)

    # Extract phone if present
    phone_patterns = [
        r"Τηλ[:\s]*([0-9\-\s]+)",
        r"Tel[:\s]*([0-9\-\s\+]+)",
        r"(\+?30[\s\-]?\d{3}[\s\-]?\d{7})",  # Greek phone
    ]
    for pattern in phone_patterns:
        phone_match = re.search(pattern, text, flags=re.IGNORECASE)
        if phone_match:
            fields["phone"] = phone_match.group(1).strip()
            break

    return fields


def parse_invoice_file(file_path: Path):
    """Parse an invoice HTML file into a validated ExtractionData record."""
    html = file_path.read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(separator=" ", strip=True)
    raw_fields = extract_fields_from_invoice_html(soup, text)
    raw_fields["raw_text"] = text
    return validate_record(raw_fields, SourceType.invoice, str(file_path))
