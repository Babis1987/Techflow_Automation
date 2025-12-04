"""Export approved records to Excel."""
from __future__ import annotations

import pandas as pd

from techflow_automation.core.schema import ExtractionData


def _record_to_row(record: ExtractionData) -> dict:
    """Flatten record to a dict suitable for tabular export."""
    return {
        "id": str(record.id),
        "source": record.source_type.value,
        "status": record.status.value,
        "client_name": record.contact.name or "",
        "email": record.contact.email or "",
        "phone": record.contact.phone or "",
        "company": record.contact.company or "",
        "invoice_number": record.invoice.invoice_number or "",
        "invoice_date": record.invoice.invoice_date.isoformat() if record.invoice.invoice_date else "",
        "amount_total": str(record.amounts.total or ""),
        "currency": record.amounts.currency or "",
        "errors": ", ".join(e.value for e in record.errors) if record.errors else "",
        "warnings": ", ".join(record.warnings) if record.warnings else "",
        "source_file": record.source_file,
        "created_at": record.created_at.isoformat(),
        "updated_at": record.updated_at.isoformat(),
    }


def export_records_to_excel(records: list[ExtractionData], output_path) -> str:
    """Write records to an Excel file and return the path."""
    rows = [_record_to_row(r) for r in records]
    df = pd.DataFrame(rows)
    output_path = str(output_path)
    df.to_excel(output_path, index=False)
    return output_path
