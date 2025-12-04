"""Base parser interface."""
from __future__ import annotations

from pathlib import Path
from typing import Protocol

from techflow_automation.core.schema import ExtractionData


class Parser(Protocol):
    """Protocol for source-specific parsers."""

    def parse(self, file_path: Path) -> ExtractionData:
        ...
