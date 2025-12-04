from pathlib import Path

from techflow_automation.core.schema import RecordStatus, SourceType
from techflow_automation.backend.ingestion.forms_parser import parse_form_file


def test_parse_form_file(tmp_path: Path):
    # FORM with email AND phone should be NEW
    html = """
    <html><body>
      <form>
        <input type="text" name="name" value="Alice" />
        <input type="email" name="email" value="alice@example.com" />
        <input type="text" name="phone" value="+30 210 1234567" />
        <textarea name="message">Hello</textarea>
      </form>
    </body></html>
    """
    file_path = tmp_path / "form1.html"
    file_path.write_text(html, encoding="utf-8")

    record = parse_form_file(file_path)

    assert record.source_type == SourceType.form
    assert record.contact.name == "Alice"
    assert record.contact.email == "alice@example.com"
    assert record.contact.phone is not None
    # With email AND phone, status should be NEW
    assert record.status == RecordStatus.new


def test_parse_form_file_missing_phone(tmp_path: Path):
    # FORM without phone should be NEEDS_REVIEW
    html = """
    <html><body>
      <form>
        <input type="text" name="name" value="Alice" />
        <input type="email" name="email" value="alice@example.com" />
        <textarea name="message">Hello</textarea>
      </form>
    </body></html>
    """
    file_path = tmp_path / "form_no_phone.html"
    file_path.write_text(html, encoding="utf-8")

    record = parse_form_file(file_path)

    assert record.source_type == SourceType.form
    assert record.contact.name == "Alice"
    assert record.contact.email == "alice@example.com"
    # Without phone, status should be NEEDS_REVIEW
    assert record.status == RecordStatus.needs_review
