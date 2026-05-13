"""Routing logic: map extracted fields to the correct claims workflow."""

from __future__ import annotations

from typing import Any

from .extractor import money_to_number


FRAUD_KEYWORDS: tuple[str, ...] = ("fraud", "fraudulent", "inconsistent", "staged")

_FAST_TRACK_THRESHOLD = 25_000


def route_claim(
    fields: dict[str, dict[str, Any]],
    missing_fields: list[str],
    inconsistencies: list[str],
    text: str,
) -> tuple[str, str]:
    """Return (route_name, human-readable reasoning string).

    Priority order (highest risk wins):
    1. Investigation Flag  — fraud/staged keywords in description
    2. Specialist Queue    — injury claim type
    3. Manual Review       — missing mandatory fields or inconsistencies
    4. Fast-track          — all fields present, damage < 25,000
    5. Standard Review     — all fields present, damage >= 25,000
    """
    description = str(fields["incidentInformation"]["description"] or "")
    lowered = description.lower()
    triggers: list[str] = []
    route = "Standard Review"

    if any(kw in lowered for kw in FRAUD_KEYWORDS):
        route = "Investigation Flag"
        triggers.append("description contains fraud/inconsistency indicators")

    elif "injury" in str(fields["otherMandatoryFields"]["claimType"] or "").lower():
        route = "Specialist Queue"
        triggers.append("claim type is injury")

    elif missing_fields or inconsistencies:
        route = "Manual Review"
        if missing_fields:
            triggers.append(f"{len(missing_fields)} mandatory field(s) missing")
        if inconsistencies:
            triggers.append(f"{len(inconsistencies)} inconsistency/inconsistencies found")

    else:
        estimated = money_to_number(str(fields["assetDetails"]["estimatedDamage"] or ""))
        if estimated is not None and estimated < _FAST_TRACK_THRESHOLD:
            route = "Fast-track"
            triggers.append(f"estimated damage ${estimated:,.0f} is below ${_FAST_TRACK_THRESHOLD:,}")
        elif estimated is not None:
            route = "Standard Review"
            triggers.append(f"estimated damage ${estimated:,.0f} is ${_FAST_TRACK_THRESHOLD:,} or above")
        else:
            triggers.append("no special routing rule matched")

    return route, "; ".join(triggers) + "."
