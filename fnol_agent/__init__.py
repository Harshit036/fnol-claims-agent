"""FNOL Claims Processing Agent — public API."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .extractor import extract_fields, money_to_number
from .reader import read_document
from .router import route_claim
from .validator import find_inconsistencies, find_missing_fields

__all__ = [
    "analyze_document",
    "analyze_text",
    "extract_fields",
    "route_claim",
    "find_missing_fields",
    "find_inconsistencies",
    "money_to_number",
    "read_document",
]


def analyze_text(text: str, source_document: str = "text_input") -> dict[str, Any]:
    """Process raw text and return the full analysis payload."""
    fields = extract_fields(text)
    missing = find_missing_fields(fields)
    inconsistencies = find_inconsistencies(fields, text)
    route, reasoning = route_claim(fields, missing, inconsistencies, text)
    return {
        "sourceDocument": source_document,
        "extractedFields": fields,
        "missingFields": missing,
        "inconsistentFields": inconsistencies,
        "recommendedRoute": route,
        "reasoning": reasoning,
    }


def analyze_document(path: Path) -> dict[str, Any]:
    """Read a PDF or TXT file, run the full analysis, and return the payload."""
    text = read_document(path)
    return analyze_text(text, str(path))
