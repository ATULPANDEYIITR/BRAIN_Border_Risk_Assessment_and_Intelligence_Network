"""Validated domain rules and transparent, non-predictive triage scoring."""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Mapping

UTC = timezone.utc
CATEGORIES = (
    "infrastructure",
    "environment",
    "mobility",
    "logistics",
    "public_safety",
    "other",
)
STATUSES = ("open", "review", "closed")
ALLOWED_FIELDS = {
    "occurred_at",
    "sector",
    "category",
    "severity",
    "confidence",
    "exposure",
    "description",
    "source_label",
}
COORDINATE_PATTERN = re.compile(
    r"(?<!\d)-?\d{1,3}\.\d{4,}\s*[,;/ ]\s*-?\d{1,3}\.\d{4,}(?!\d)"
)


class ValidationError(ValueError):
    """Raised when an observation does not meet the API contract."""


def utc_now() -> datetime:
    return datetime.now(UTC)


def timestamp_text(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValidationError("Timestamps must include a timezone.")
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_timestamp(value: Any, field: str = "occurred_at") -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("{} must be an ISO 8601 timestamp.".format(field))
    raw = value.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValidationError("{} must be a valid ISO 8601 timestamp.".format(field)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValidationError("{} must include a timezone.".format(field))
    return parsed.astimezone(UTC)


def _bounded_text(value: Any, field: str, maximum: int, required: bool) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ValidationError("{} must be text.".format(field))
    cleaned = value.strip()
    if required and not cleaned:
        raise ValidationError("{} is required.".format(field))
    if len(cleaned) > maximum:
        raise ValidationError("{} must be at most {} characters.".format(field, maximum))
    if any(ord(char) < 32 and char not in "\n\t" for char in cleaned):
        raise ValidationError("{} contains unsupported control characters.".format(field))
    if COORDINATE_PATTERN.search(cleaned):
        raise ValidationError("Precise coordinates are not accepted; use a coarse sector label.")
    return cleaned


def normalize_observation(data: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(data, Mapping):
        raise ValidationError("The request body must be a JSON object.")
    unexpected = set(data.keys()) - ALLOWED_FIELDS
    if unexpected:
        raise ValidationError("Unsupported field(s): {}.".format(", ".join(sorted(unexpected))))

    sector = _bounded_text(data.get("sector"), "sector", 48, True)
    category = data.get("category")
    if not isinstance(category, str) or category not in CATEGORIES:
        raise ValidationError("category must be one of: {}.".format(", ".join(CATEGORIES)))

    normalized: dict[str, Any] = {
        "sector": sector,
        "category": category,
        "occurred_at": timestamp_text(utc_now())
        if data.get("occurred_at") is None
        else timestamp_text(parse_timestamp(data.get("occurred_at"))),
    }

    for field in ("severity", "exposure"):
        value = data.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 5:
            raise ValidationError("{} must be an integer from 1 to 5.".format(field))
        normalized[field] = value

    confidence = data.get("confidence")
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise ValidationError("confidence must be a number from 0 to 1.")
    if not 0 <= float(confidence) <= 1:
        raise ValidationError("confidence must be a number from 0 to 1.")
    normalized["confidence"] = round(float(confidence), 4)

    normalized["description"] = _bounded_text(
        data.get("description", ""), "description", 500, False
    )
    normalized["source_label"] = _bounded_text(
        data.get("source_label", ""), "source_label", 80, False
    )

    occurred_at = parse_timestamp(normalized["occurred_at"])
    if occurred_at > utc_now().replace(microsecond=0):
        raise ValidationError("occurred_at cannot be in the future.")
    return normalized


def risk_assessment(
    observation: Mapping[str, Any], now: datetime | None = None
) -> dict[str, Any]:
    """Return an explainable prioritization indicator; this is not a prediction."""
    moment = now or utc_now()
    if moment.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    occurred = parse_timestamp(observation["occurred_at"])
    age_days = max(0.0, (moment.astimezone(UTC) - occurred).total_seconds() / 86400)
    freshness_ratio = max(0.0, 1.0 - age_days / 30.0)

    severity_points = float(observation["severity"]) / 5.0 * 40.0
    exposure_points = float(observation["exposure"]) / 5.0 * 30.0
    confidence_points = float(observation["confidence"]) * 20.0
    freshness_points = freshness_ratio * 10.0
    score = int(round(severity_points + exposure_points + confidence_points + freshness_points))

    if score >= 80:
        band = "critical"
    elif score >= 60:
        band = "high"
    elif score >= 35:
        band = "moderate"
    else:
        band = "low"

    return {
        "score": score,
        "band": band,
        "components": {
            "severity": round(severity_points, 1),
            "exposure": round(exposure_points, 1),
            "confidence": round(confidence_points, 1),
            "freshness": round(freshness_points, 1),
        },
        "model": "transparent-triage-v1",
        "disclaimer": "Heuristic for human review only; not a validated prediction.",
    }


def present_observation(
    record: Mapping[str, Any], now: datetime | None = None
) -> dict[str, Any]:
    result = dict(record)
    result["risk"] = risk_assessment(result, now=now)
    return result
