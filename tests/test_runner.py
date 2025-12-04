from pathlib import Path

from techflow_automation.core.schema import RecordStatus, SourceType
from techflow_automation.backend.runner import fetch_records, ingest_and_store, set_status
from techflow_automation.backend.storage import init_db, list_records
from techflow_automation.config import reset_settings_cache


def _make_sample_form(tmpdir: Path) -> None:
    # Create a simple form file for ingestion
    forms_dir = tmpdir / "forms"
    forms_dir.mkdir(parents=True, exist_ok=True)
    html = """
    <html><body>
      <form>
        <input type="text" name="name" value="Alice" />
        <input type="email" name="email" value="alice@example.com" />
      </form>
    </body></html>
    """
    (forms_dir / "form1.html").write_text(html, encoding="utf-8")


def test_ingest_and_store(tmp_path: Path, monkeypatch):
    # End-to-end: ingest from tmp data root and persist to DB
    data_root = tmp_path / "data"
    db_path = tmp_path / "records.db"
    _make_sample_form(data_root)

    # Point runner to tmp paths via env override
    monkeypatch.setenv("DATA_ROOT", str(data_root))
    monkeypatch.setenv("DB_PATH", str(db_path))
    reset_settings_cache()

    records = ingest_and_store(data_root=data_root, db_path=db_path)
    assert len(records) == 1
    assert records[0].source_type == SourceType.form

    # Ensure persisted
    loaded = list_records(db_path)
    assert len(loaded) == 1


def test_set_status_updates_db_and_returns(tmp_path: Path, monkeypatch):
    # Update status via runner and ensure storage/audit is updated
    data_root = tmp_path / "data"
    db_path = tmp_path / "records.db"
    _make_sample_form(data_root)
    monkeypatch.setenv("DATA_ROOT", str(data_root))
    monkeypatch.setenv("DB_PATH", str(db_path))
    reset_settings_cache()

    ingest_and_store(data_root=data_root, db_path=db_path)
    rec = fetch_records(db_path=db_path)[0]

    set_status(str(rec.id), RecordStatus.approved, user="tester", reason="ok", db_path=db_path)
    updated = fetch_records(status=RecordStatus.approved, db_path=db_path)
    assert len(updated) == 1
    assert updated[0].status == RecordStatus.approved
