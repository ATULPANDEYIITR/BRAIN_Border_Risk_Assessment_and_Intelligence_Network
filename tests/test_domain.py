from datetime import timedelta
import unittest

from src.brain.domain import (
    ValidationError,
    normalize_observation,
    risk_assessment,
    timestamp_text,
    utc_now,
)


def valid_payload(**overrides):
    payload = {
        "sector": "North sector",
        "category": "infrastructure",
        "severity": 5,
        "confidence": 1.0,
        "exposure": 5,
        "description": "Service interruption reported in a synthetic scenario.",
    }
    payload.update(overrides)
    return payload


class DomainTests(unittest.TestCase):
    def test_normalizes_valid_observation(self):
        record = normalize_observation(valid_payload())
        self.assertEqual(record["sector"], "North sector")
        self.assertEqual(record["category"], "infrastructure")
        self.assertTrue(record["occurred_at"].endswith("Z"))

    def test_maximum_input_scores_100(self):
        now = utc_now().replace(microsecond=0)
        record = normalize_observation(valid_payload(occurred_at=timestamp_text(now)))
        assessment = risk_assessment(record, now=now)
        self.assertEqual(assessment["score"], 100)
        self.assertEqual(assessment["band"], "critical")
        self.assertEqual(sum(assessment["components"].values()), 100.0)

    def test_old_low_input_scores_low(self):
        now = utc_now()
        record = normalize_observation(
            valid_payload(
                severity=1,
                exposure=1,
                confidence=0,
                occurred_at=timestamp_text(now - timedelta(days=60)),
            )
        )
        assessment = risk_assessment(record, now=now)
        self.assertEqual(assessment["score"], 14)
        self.assertEqual(assessment["band"], "low")

    def test_rejects_unknown_fields(self):
        with self.assertRaisesRegex(ValidationError, "Unsupported field"):
            normalize_observation(valid_payload(unapproved="value"))

    def test_rejects_invalid_category_and_severity(self):
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(category="unknown"))
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(severity=6))

    def test_rejects_boolean_numeric_values(self):
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(severity=True))
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(confidence=True))

    def test_rejects_naive_and_future_timestamps(self):
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(occurred_at="2026-01-01T12:00:00"))
        future = utc_now() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(occurred_at=timestamp_text(future)))

    def test_rejects_precise_coordinates_and_oversized_text(self):
        with self.assertRaisesRegex(ValidationError, "Precise coordinates"):
            normalize_observation(valid_payload(sector="27.123456, 78.123456"))
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(description="x" * 501))

    def test_rejects_empty_sector(self):
        with self.assertRaises(ValidationError):
            normalize_observation(valid_payload(sector="  "))


if __name__ == "__main__":
    unittest.main()
