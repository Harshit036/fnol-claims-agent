"""Validation: detect missing mandatory fields and data inconsistencies."""

from __future__ import annotations

from typing import Any

from .extractor import money_to_number


MANDATORY_PATHS: tuple[tuple[str, str], ...] = (
    ("policyInformation", "policyNumber"),
    ("policyInformation", "policyholderName"),
    ("policyInformation", "effectiveDates"),
    ("incidentInformation", "date"),
    ("incidentInformation", "time"),
    ("incidentInformation", "location"),
    ("incidentInformation", "description"),
    ("involvedParties", "claimant"),
    ("involvedParties", "contactDetails"),
    ("assetDetails", "assetType"),
    ("assetDetails", "assetId"),
    ("assetDetails", "estimatedDamage"),
    ("otherMandatoryFields", "claimType"),
    ("otherMandatoryFields", "attachments"),
    ("otherMandatoryFields", "initialEstimate"),
)


def find_missing_fields(fields: dict[str, dict[str, Any]]) -> list[str]:
    """Return dotted paths for every mandatory field that has no value."""
    return [
        f"{section}.{key}"
        for section, key in MANDATORY_PATHS
        if fields[section][key] in (None, "", [], {})
    ]


def find_inconsistencies(fields: dict[str, dict[str, Any]], text: str) -> list[str]:
    """Return plain-English descriptions of detected data inconsistencies."""
    issues: list[str] = []

    estimated = money_to_number(str(fields["assetDetails"]["estimatedDamage"] or ""))
    initial = money_to_number(str(fields["otherMandatoryFields"]["initialEstimate"] or ""))
    if estimated is not None and initial is not None:
        if abs(estimated - initial) > max(1_000, estimated * 0.10):
            issues.append(
                "assetDetails.estimatedDamage differs materially from "
                "otherMandatoryFields.initialEstimate"
            )

    effective = fields["policyInformation"]["effectiveDates"]
    incident_date = fields["incidentInformation"]["date"]
    if effective and incident_date and "expired" in str(effective).lower():
        issues.append(
            "incidentInformation.date may fall outside the policy effective dates"
        )

    if "no injury" in text.lower() and fields["otherMandatoryFields"]["claimType"] == "injury":
        issues.append("claim type is injury, but description says no injury")

    return issues
