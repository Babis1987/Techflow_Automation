from pathlib import Path

from techflow_automation.backend.exporters.excel import export_records_to_excel
from techflow_automation.core.schema import ExtractionData, SourceType, RecordStatus


def test_export_records_to_excel(tmp_path: Path):
    rec = ExtractionData(
        source_file="sample.html",
        source_type=SourceType.form,
        contact={"name": "Alice", "email": "alice@example.com"},
        status=RecordStatus.approved,
    )
    out_path = tmp_path / "out.xlsx"
    result = export_records_to_excel([rec], out_path)

    assert Path(result).exists()
    assert out_path.exists()
