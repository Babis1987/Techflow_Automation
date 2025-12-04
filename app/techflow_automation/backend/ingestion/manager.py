"""Parser manager: dispatches files to the appropriate parser."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional

from techflow_automation.core.schema import ExtractionData, SourceType
from techflow_automation.backend.ingestion.email_parser import parse_email_file
from techflow_automation.backend.ingestion.forms_parser import parse_form_file
from techflow_automation.backend.ingestion.invoice_parser import parse_invoice_file

# Map each source type to its parser function
PARSERS: Dict[SourceType, Callable[[Path], ExtractionData]] = {
    SourceType.form: parse_form_file,
    SourceType.email: parse_email_file,
    SourceType.invoice: parse_invoice_file,
}


def detect_source_type(file_path: Path) -> Optional[SourceType]:
    """Best-effort detection based on file extension or parent folder name."""
    suffix = file_path.suffix.lower()
    parent = file_path.parent.name.lower()

    if suffix in {".eml", ".msg"} or parent == "emails":
        return SourceType.email
    if suffix in {".html", ".htm"}:
        # Prefer folder hint if available
        if parent == "forms":
            return SourceType.form
        if parent == "invoices":
            return SourceType.invoice
        # Default fallback for html: treat as form
        return SourceType.form
    return None


def parse_file(file_path: Path, source_type: Optional[SourceType] = None) -> ExtractionData:
    """Parse a single file, auto-detecting source type if not provided."""
    stype = source_type or detect_source_type(file_path)
    if stype is None or stype not in PARSERS:
        raise ValueError(f"Unsupported or undetected source type for file: {file_path}")
    parser = PARSERS[stype]
    return parser(file_path)


def parse_directories(data_root: Path) -> List[ExtractionData]:
    """Parse all known folders under data_root using the manager."""
    records: List[ExtractionData] = []
    for subdir in ["forms", "emails", "invoices"]:
        dir_path = data_root / subdir
        if not dir_path.exists():
            continue
        for file_path in dir_path.glob("*"):
            if file_path.is_file():
                try:
                    record = parse_file(file_path)
                    records.append(record)
                except ValueError:
                    # Unsupported file; skip quietly
                    continue
    return records
