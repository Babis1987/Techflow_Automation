from pathlib import Path

from techflow_automation.core.schema import RecordStatus, SourceType
from techflow_automation.backend.ingestion.invoice_parser import parse_invoice_file


def test_parse_invoice_file(tmp_path: Path):
    # Invoice HTML parsing should extract number/date/amount
    html = """
    <html><body>
      <div>Invoice INV-3003</div>
      <div>Date: 2024-02-01</div>
      <div>Total: €123.00</div>
    </body></html>
    """
    file_path = tmp_path / "invoice.html"
    file_path.write_text(html, encoding="utf-8")

    record = parse_invoice_file(file_path)

    assert record.source_type == SourceType.invoice
    assert record.invoice.invoice_number == "INV-3003"
    assert record.invoice.invoice_date is not None
    assert record.amounts.total is not None
    assert record.status in {RecordStatus.new, RecordStatus.needs_review}
