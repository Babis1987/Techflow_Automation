"""Loader to iterate over data directories and parse files into records."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from techflow_automation.core.schema import ExtractionData
from techflow_automation.backend.ingestion.manager import parse_directories


def iter_files(root: Path, patterns: Iterable[str]) -> Iterable[Path]:
    """Yield files under root matching given glob patterns."""
    for pattern in patterns:
        yield from root.glob(pattern)


def load_all(data_root: Path) -> List[ExtractionData]:
    """Load and parse all known source types under a data root."""
    return parse_directories(data_root)
