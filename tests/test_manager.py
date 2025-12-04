from pathlib import Path

import pytest

from techflow_automation.core.schema import SourceType
from techflow_automation.backend.ingestion.manager import detect_source_type, parse_file


def test_detect_source_type_by_extension_and_folder(tmp_path: Path):
    form_file = tmp_path / "forms" / "form1.html"
    form_file.parent.mkdir(parents=True, exist_ok=True)
    form_file.write_text("<html></html>", encoding="utf-8")

    email_file = tmp_path / "emails" / "mail.eml"
    email_file.parent.mkdir(parents=True, exist_ok=True)
    email_file.write_text("dummy eml", encoding="utf-8")

    invoice_file = tmp_path / "invoices" / "inv.html"
    invoice_file.parent.mkdir(parents=True, exist_ok=True)
    invoice_file.write_text("<html>INV-1</html>", encoding="utf-8")

    assert detect_source_type(form_file) == SourceType.form
    assert detect_source_type(email_file) == SourceType.email
    assert detect_source_type(invoice_file) == SourceType.invoice


def test_parse_file_dispatches_parser(tmp_path: Path):
    html = "<html><body><input name='name' value='Alice'></body></html>"
    file_path = tmp_path / "form1.html"
    file_path.write_text(html, encoding="utf-8")

    record = parse_file(file_path, SourceType.form)

    assert record.source_type == SourceType.form
    assert record.contact.name == "Alice"


def test_parse_file_unsupported_extension(tmp_path: Path):
    unknown = tmp_path / "unknown.txt"
    unknown.write_text("data", encoding="utf-8")

    with pytest.raises(ValueError):
        parse_file(unknown)
