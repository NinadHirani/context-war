"""Synthetic, independent decision and citation checks; never use real student data."""
from itertools import product
import unittest

from fastapi.testclient import TestClient
from api.index import app
from app.engine import evaluate


class PilotMatrix(unittest.TestCase):
    def test_thirty_boundary_packets(self):
        # Expected decisions follow the fictional rule, independently of engine logic.
        # Five thresholds * three offsets * two backlog states = 30 packets.
        with TestClient(app) as client:
            for threshold, offset, backlog in product((6, 6.5, 7, 7.5, 8), (-.1, 0, .1), (0, 1)):
                score = round(threshold + offset, 1)
                case_id = f"fixture-{threshold}-{offset}-{backlog}"
                with self.subTest(case_id=case_id):
                    question = "Is Asha eligible for the Nexa placement drive?"
                    docs = [
                        {"id": "POLICY", "text": f"Nexa placement drive policy (final): requires a CGPA of at least {threshold:.1f} and zero active backlogs."},
                        {"id": "CGPA", "text": f"Official student record: Asha has a CGPA of {score:.1f}."},
                        {"id": "BACKLOG", "text": f"Official student record: Asha has {'zero' if backlog == 0 else '1'} active backlogs."},
                        {"id": "DRAFT", "text": "DRAFT policy for the Nexa drive: requires a CGPA of at least 9.9."},
                        {"id": "RUMOR", "text": "WhatsApp forward: Asha has a CGPA of 10.0."},
                        {"id": "OTHER", "text": "Official student record: Rohit has a CGPA of 10.0."},
                    ]
                    expected = "eligible" if score >= threshold and backlog == 0 else "ineligible"
                    result = evaluate(case_id, question, docs)
                    self.assertEqual(result["decision"], expected)
                    self.assertIn("POLICY", result["evidence"])
                    self.assertFalse({"DRAFT", "RUMOR", "OTHER"}.intersection(result["evidence"]))
                    if score < threshold:
                        self.assertIn("CGPA", result["evidence"])
                    if score >= threshold or result["decision"] == "eligible":
                        self.assertIn("BACKLOG", result["evidence"])
                    payload = {"case_id": case_id, "question": question, "documents": docs}
                    for route in ("/api/context-war", "/api/context-war/explain"):
                        response = client.post(route, json=payload)
                        self.assertEqual(response.status_code, 200)
                        actual = response.json()
                        self.assertEqual(actual["decision"], expected)
                        self.assertEqual(actual["evidence"], result["evidence"])


if __name__ == "__main__":
    unittest.main()
