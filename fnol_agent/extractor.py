"""Field extraction: regex patterns over normalised document text."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class _PatternSpec:
    path: tuple[str, str]
    patterns: tuple[str, ...]


_PATTERNS = (
    _PatternSpec(
        ("policyInformation", "policyNumber"),
        (
            r"\bpolicy\s*(?:number|no\.?|#)\s*[:\-]\s*([A-Z0-9\-\/]+)",
            r"\bpol(?:icy)?\s*#\s*[:\-]\s*([A-Z0-9\-\/]+)",
        ),
    ),
    _PatternSpec(
        ("policyInformation", "policyholderName"),
        (
            r"\b(?:policyholder|insured|name of insured)\s*(?:name)?\s*[:\-]\s*([A-Z][A-Za-z .,'\-]{2,80})",
            r"\bname of insured\s*\(?first,?\s*middle,?\s*last\)?\s*[:\-]\s*([A-Z][A-Za-z .,'\-]{2,80})",
        ),
    ),
    _PatternSpec(
        ("policyInformation", "effectiveDates"),
        (
            r"\beffective\s*(?:dates?|period)\s*[:\-]\s*([^\n\r]+)",
            r"\bpolicy\s*period\s*[:\-]\s*([^\n\r]+)",
        ),
    ),
    _PatternSpec(
        ("incidentInformation", "date"),
        (
            r"\b(?:date of loss|loss date|incident date|date)\s*(?:\(mm/dd/yyyy\))?\s*[:\-]\s*([0-9]{1,2}[/-][0-9]{1,2}[/-][0-9]{2,4})",
            r"\b(?:date of loss|loss date|incident date)\s*(?:and time)?\s*[:\-]\s*([A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})",
        ),
    ),
    _PatternSpec(
        ("incidentInformation", "time"),
        (
            r"\b(?:time of loss|loss time|incident time|date of loss and time)\s*[:\-]\s*([0-9]{1,2}:[0-9]{2}\s*(?:AM|PM|am|pm)?)",
            r"\btime\s*[:\-]\s*([0-9]{1,2}:[0-9]{2}\s*(?:AM|PM|am|pm)?)",
        ),
    ),
    _PatternSpec(
        ("incidentInformation", "location"),
        (
            r"\b(?:location of loss|incident location|street location of loss|street)\s*[:\-]\s*([^\n\r]{3,160})",
            r"\bcity,?\s*state,?\s*zip\s*[:\-]\s*([^\n\r]{3,120})",
        ),
    ),
    _PatternSpec(
        ("incidentInformation", "description"),
        (
            r"\b(?:description of accident|loss description|incident description|description)\s*[:\-]\s*([^\n\r]{10,500})",
            r"\bdescribe damage\s*[:\-]\s*([^\n\r]{10,300})",
        ),
    ),
    _PatternSpec(
        ("involvedParties", "claimant"),
        (
            r"\bclaimant\s*(?:name)?\s*[:\-]\s*([A-Z][A-Za-z .,'\-]{2,80})",
            r"\breported by\s*[:\-]\s*([A-Z][A-Za-z .,'\-]{2,80})",
        ),
    ),
    _PatternSpec(
        ("involvedParties", "thirdParties"),
        (
            r"\b(?:third part(?:y|ies)|other vehicle/property damaged|other party)\s*[:\-]\s*([^\n\r]{2,200})",
        ),
    ),
    _PatternSpec(
        ("involvedParties", "contactDetails"),
        (
            r"\b(?:contact details|phone|email|e-mail)\s*[:\-]\s*([^\n\r]{5,160})",
            r"\b([A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,})\b",
            r"\b(\(?\d{3}\)?[\s.\-]?\d{3}[\s.\-]?\d{4})\b",
        ),
    ),
    _PatternSpec(
        ("assetDetails", "assetType"),
        (
            r"\b(?:asset type|vehicle type|type)\s*[:\-]\s*([^\n\r]{2,80})",
            r"\b(?:line of business)\s*[:\-]\s*([^\n\r]{2,80})",
        ),
    ),
    _PatternSpec(
        ("assetDetails", "assetId"),
        (
            r"\b(?:asset id|vin|v\.i\.n\.|plate number|vehicle id)\s*[:\-]\s*([A-Z0-9\-]{5,40})",
        ),
    ),
    _PatternSpec(
        ("assetDetails", "estimatedDamage"),
        (
            r"\b(?:estimated damage|estimate amount|damage estimate|repair estimate)\s*[:\-]?\s*\$?\s*([0-9][0-9,]*(?:\.\d{2})?)",
        ),
    ),
    _PatternSpec(
        ("otherMandatoryFields", "claimType"),
        (
            r"\bclaim type\s*[:\-]\s*([A-Za-z ]{3,80})",
            r"\btype of claim\s*[:\-]\s*([A-Za-z ]{3,80})",
        ),
    ),
    _PatternSpec(
        ("otherMandatoryFields", "attachments"),
        (
            r"\battachments?\s*[:\-]\s*([^\n\r]{2,200})",
            r"\battached\s*[:\-]\s*([^\n\r]{2,200})",
        ),
    ),
    _PatternSpec(
        ("otherMandatoryFields", "initialEstimate"),
        (
            r"\b(?:initial estimate|estimate amount|estimated damage|damage estimate)\s*[:\-]?\s*\$?\s*([0-9][0-9,]*(?:\.\d{2})?)",
        ),
    ),
)


def empty_fields() -> dict[str, dict[str, Any]]:
    return {
        "policyInformation": {
            "policyNumber": None,
            "policyholderName": None,
            "effectiveDates": None,
        },
        "incidentInformation": {
            "date": None,
            "time": None,
            "location": None,
            "description": None,
        },
        "involvedParties": {
            "claimant": None,
            "thirdParties": None,
            "contactDetails": None,
        },
        "assetDetails": {
            "assetType": None,
            "assetId": None,
            "estimatedDamage": None,
        },
        "otherMandatoryFields": {
            "claimType": None,
            "attachments": None,
            "initialEstimate": None,
        },
    }


def _set_if_empty(fields: dict[str, dict[str, Any]], path: tuple[str, str], value: Any) -> None:
    if value not in (None, "") and not fields[path[0]][path[1]]:
        fields[path[0]][path[1]] = value


def _normalize(value: str) -> str:
    value = value.replace("\x00", " ")
    value = re.sub(r"[ \t]+", " ", value)
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def _clean_match(value: str) -> str:
    value = _normalize(value)
    value = re.split(r"\s{2,}|(?:\s+[A-Z][A-Z /#().'-]{4,}:)", value)[0]
    return value.strip(" .;,-")


def money_to_number(value: str | None) -> float | None:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9.]", "", str(value))
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _infer_claim_type(text: str) -> str | None:
    lowered = text.lower()
    if re.search(r"\binjur(?:y|ed|ies)\b|bodily injury|medical", lowered):
        return "injury"
    if re.search(r"\bauto(?:mobile)?|vehicle|vin|plate\b", lowered):
        return "auto"
    if re.search(r"\bproperty|building|contents\b", lowered):
        return "property"
    return None


def _infer_asset_type(text: str) -> str | None:
    lowered = text.lower()
    if re.search(r"\bauto(?:mobile)?|vehicle|vin|plate\b", lowered):
        return "vehicle"
    if "property" in lowered:
        return "property"
    return None


def extract_fields(text: str) -> dict[str, dict[str, Any]]:
    """Extract all FNOL fields from normalised document text."""
    fields = empty_fields()
    searchable = _normalize(text)

    for spec in _PATTERNS:
        for pattern in spec.patterns:
            m = re.search(pattern, searchable, flags=re.I | re.M)
            if m:
                _set_if_empty(fields, spec.path, _clean_match(m.group(1)))
                break

    description = fields["incidentInformation"]["description"]
    claim_type_ctx = str(description or searchable)
    _set_if_empty(fields, ("otherMandatoryFields", "claimType"), _infer_claim_type(claim_type_ctx))
    _set_if_empty(fields, ("assetDetails", "assetType"), _infer_asset_type(searchable))

    for path in (
        ("assetDetails", "estimatedDamage"),
        ("otherMandatoryFields", "initialEstimate"),
    ):
        amount = money_to_number(str(fields[path[0]][path[1]] or ""))
        if amount is not None:
            fields[path[0]][path[1]] = amount

    return fields
