"""Unit tests for the FNOL Claims Processing Agent."""

import unittest
from pathlib import Path

from fnol_agent import analyze_document, analyze_text, extract_fields, route_claim


class TestRouting(unittest.TestCase):
    """Each test covers one routing branch end-to-end via a sample file."""

    def test_fast_track_sample(self):
        result = analyze_document(Path("samples/fast_track_claim.txt"))
        self.assertEqual(result["recommendedRoute"], "Fast-track")
        self.assertEqual(result["missingFields"], [])
        self.assertAlmostEqual(
            result["extractedFields"]["assetDetails"]["estimatedDamage"], 4800.0
        )

    def test_investigation_flag_sample(self):
        result = analyze_document(Path("samples/investigation_claim.txt"))
        self.assertEqual(result["recommendedRoute"], "Investigation Flag")

    def test_manual_review_sample(self):
        result = analyze_document(Path("samples/manual_review_claim.txt"))
        self.assertEqual(result["recommendedRoute"], "Manual Review")
        self.assertIn("incidentInformation.time", result["missingFields"])
        self.assertIn("otherMandatoryFields.attachments", result["missingFields"])

    def test_specialist_queue_sample(self):
        result = analyze_document(Path("samples/specialist_queue_claim.txt"))
        self.assertEqual(result["recommendedRoute"], "Specialist Queue")
        self.assertEqual(result["missingFields"], [])

    def test_standard_review_sample(self):
        result = analyze_document(Path("samples/standard_review_claim.txt"))
        self.assertEqual(result["recommendedRoute"], "Standard Review")
        self.assertEqual(result["missingFields"], [])
        self.assertGreaterEqual(
            result["extractedFields"]["assetDetails"]["estimatedDamage"], 25_000
        )


class TestRoutingLogicUnit(unittest.TestCase):
    """Unit tests for route_claim without sample files."""

    def _fields_with(self, **overrides):
        """Return a minimal field dict with optional overrides."""
        fields = {
            "policyInformation": {"policyNumber": "X1", "policyholderName": "A B", "effectiveDates": "2026"},
            "incidentInformation": {"date": "01/01/2026", "time": "09:00", "location": "Somewhere", "description": "Minor fender bender."},
            "involvedParties": {"claimant": "A B", "thirdParties": None, "contactDetails": "555-0000"},
            "assetDetails": {"assetType": "vehicle", "assetId": "VIN123", "estimatedDamage": 5000.0},
            "otherMandatoryFields": {"claimType": "auto", "attachments": "photo.jpg", "initialEstimate": 5000.0},
        }
        for key, value in overrides.items():
            section, field = key.split(".")
            fields[section][field] = value
        return fields

    def test_fraud_keyword_wins_over_injury(self):
        fields = self._fields_with(**{
            "incidentInformation.description": "Damage appears staged and fraudulent.",
            "otherMandatoryFields.claimType": "injury",
        })
        route, _ = route_claim(fields, [], [], "staged")
        self.assertEqual(route, "Investigation Flag")

    def test_injury_wins_over_manual_review(self):
        fields = self._fields_with(**{"otherMandatoryFields.claimType": "injury"})
        route, _ = route_claim(fields, ["someField.missing"], [], "neck injury")
        self.assertEqual(route, "Specialist Queue")

    def test_high_damage_routes_standard(self):
        fields = self._fields_with(**{"assetDetails.estimatedDamage": 50_000.0})
        route, reasoning = route_claim(fields, [], [], "")
        self.assertEqual(route, "Standard Review")
        self.assertIn("50,000", reasoning)

    def test_text_input_round_trip(self):
        result = analyze_text(
            "Policy Number: TXT-001\n"
            "Policyholder Name: Demo User\n"
            "Effective Dates: 2026-01-01 to 2026-12-31\n"
            "Date of Loss: 03/01/2026\n"
            "Time of Loss: 10:00 AM\n"
            "Location of Loss: 100 Main St, Anytown\n"
            "Description of Accident: Rear-end collision at low speed.\n"
            "Claimant: Demo User\n"
            "Contact Details: demo@example.com\n"
            "Asset Type: Vehicle\n"
            "VIN: DEMO12345678\n"
            "Estimated Damage: $3,000\n"
            "Claim Type: auto\n"
            "Attachments: photos.zip\n"
            "Initial Estimate: $3,000\n",
            source_document="unit_test",
        )
        self.assertIn("recommendedRoute", result)
        self.assertIn("extractedFields", result)
        self.assertIn("missingFields", result)
        self.assertIn("inconsistentFields", result)
        self.assertIn("reasoning", result)
        self.assertEqual(result["recommendedRoute"], "Fast-track")


if __name__ == "__main__":
    unittest.main()
