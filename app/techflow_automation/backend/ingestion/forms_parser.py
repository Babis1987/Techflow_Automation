"""Parser for HTML form submissions."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

from bs4 import BeautifulSoup

from techflow_automation.core.schema import SourceType
from techflow_automation.core.validation import validate_record


def extract_fields_from_html(html_content: str) -> Dict[str, str]:
    """Extract input fields from a basic HTML form."""
    soup = BeautifulSoup(html_content, "html.parser")
    fields: Dict[str, str] = {}

    # Capture input and textarea values
    for tag in soup.find_all(["input", "textarea"]):
        name = tag.get("name") or tag.get("id")
        if not name:
            continue
        value = tag.get("value") or tag.text or ""
        fields[name] = value.strip()

    # Attempt to map common labels to expected keys
    mappings = {
        "name": "client_name",
        "full_name": "client_name",
        "email": "email",
        "phone": "phone",
        "telephone": "phone",
        "company": "company",
        "message": "message",
        "notes": "message",
        "service": "service_interest",
        "service_interest": "service_interest",
        "priority": "priority",
        "amount": "amount_total",
        "total": "amount_total",
        "budget": "amount_total",
        "price": "amount_total",
    }
    normalized: Dict[str, str] = {}
    for key, value in fields.items():
        target = mappings.get(key.lower())
        if target:
            normalized[target] = value
        else:
            normalized[key] = value

    return normalized


def parse_form_file(file_path: Path):
    """Parse a form HTML file into a validated ExtractionData record."""
    html = file_path.read_text(encoding="utf-8", errors="ignore")
    raw_fields = extract_fields_from_html(html)
    return validate_record(raw_fields, SourceType.form, str(file_path))
