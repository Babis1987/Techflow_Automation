"""Parser for .eml email files."""
from __future__ import annotations

import email
import re
from email.policy import default
from pathlib import Path
from typing import Dict

from techflow_automation.core.schema import SourceType
from techflow_automation.core.validation import validate_record


def extract_body(msg: email.message.EmailMessage) -> str:
    """Get plain text body from an email message."""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain":
                charset = part.get_content_charset() or "utf-8"
                return part.get_payload(decode=True).decode(charset, errors="ignore")
    else:
        charset = msg.get_content_charset() or "utf-8"
        return msg.get_payload(decode=True).decode(charset, errors="ignore")
    return ""


def extract_email_from_header(from_header: str) -> str:
    """Extract email address from From header like 'Name <email@example.com>'."""
    # Pattern: find email in angle brackets or just the email
    match = re.search(r'<([^>]+@[^>]+)>', from_header)
    if match:
        return match.group(1)
    # If no angle brackets, try to find email pattern
    match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', from_header)
    if match:
        return match.group(0)
    return from_header


def extract_name_from_email_header(from_header: str) -> str:
    """Extract name from email From header like 'Name <email@example.com>'."""
    # Pattern: "Name <email>" or just "email"
    match = re.match(r'^([^<]+?)\s*<', from_header)
    if match:
        return match.group(1).strip().strip('"')
    return ""


def extract_fields_from_body(body: str) -> Dict[str, str]:
    """Extract structured fields from email body text."""
    fields: Dict[str, str] = {}
    
    # Name patterns
    name_patterns = [
        r"Όνομα[:\s]*([^\n]+)",  # Greek
        r"Name[:\s]*([^\n]+)",  # English
        r"Είμαι ο/η?\s+([A-Za-z\u0370-\u03FF\s]+)",  # "Είμαι ο Σπύρος"
    ]
    for pattern in name_patterns:
        match = re.search(pattern, body, flags=re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if len(name) > 2 and len(name) < 100:
                fields["client_name"] = name
                break
    
    # Company patterns
    company_patterns = [
        r"Εταιρεία[:\s]*([^\n]+)",
        r"Company[:\s]*([^\n]+)",
        r"από την?\s+([A-Za-z\u0370-\u03FF\s]+(?:AE|ΑΕ|Ltd|ΕΠΕ|ΙΚΕ)?)",
    ]
    for pattern in company_patterns:
        match = re.search(pattern, body, flags=re.IGNORECASE)
        if match:
            company = match.group(1).strip()
            if len(company) > 2 and len(company) < 100:
                fields["company"] = company
                break
    
    # Phone patterns
    phone_patterns = [
        r"Τηλέφωνο[:\s]*([0-9\-\s]+)",
        r"Phone[:\s]*([0-9\-\s\+]+)",
        r"Tel[:\s]*([0-9\-\s\+]+)",
    ]
    for pattern in phone_patterns:
        match = re.search(pattern, body, flags=re.IGNORECASE)
        if match:
            fields["phone"] = match.group(1).strip()
            break
    
    # Amount patterns (with currency)
    amount_patterns = [
        r"[€$]\s*([\d,\.]+)",  # €1,500 or $1500
        r"([\d,\.]+)\s*[€$]",  # 1500€
        r"budget[:\s]*[€$]?\s*([\d,\.]+)",
        r"προϋπολογισμός[:\s]*[€$]?\s*([\d,\.]+)",
    ]
    for pattern in amount_patterns:
        match = re.search(pattern, body, flags=re.IGNORECASE)
        if match:
            fields["amount_total"] = f"€{match.group(1)}"
            break
    
    # Invoice number
    invoice_match = re.search(r"(INV[-_]?[0-9][0-9A-Za-z-]*)", body, flags=re.IGNORECASE)
    if invoice_match:
        fields["invoice_number"] = invoice_match.group(1)
    
    return fields


def parse_email_file(file_path: Path):
    """Parse an .eml file into a validated ExtractionData record."""
    with file_path.open("rb") as f:
        msg = email.message_from_binary_file(f, policy=default)

    raw_fields: Dict[str, str] = {}
    
    # Get email from From header - extract just the email address
    from_header = msg.get("From", "")
    raw_fields["email"] = extract_email_from_header(from_header)
    
    # Try to extract name from From header (e.g., "John Doe <john@example.com>")
    header_name = extract_name_from_email_header(from_header)
    if header_name:
        raw_fields["client_name"] = header_name
    
    raw_fields["subject"] = msg.get("Subject", "")
    raw_fields["service_interest"] = msg.get("Subject", "")  # Use subject as service interest
    raw_fields["message"] = extract_body(msg)

    # Extract additional fields from body
    body_fields = extract_fields_from_body(raw_fields["message"])
    
    # Body fields override header fields (more specific)
    for key, value in body_fields.items():
        if value:  # Only override if we found something
            raw_fields[key] = value

    return validate_record(raw_fields, SourceType.email, str(file_path))
