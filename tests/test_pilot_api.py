import unittest
from fastapi.testclient import TestClient
from api.index import app
from app.pilot_guard import MAX_PACKET_BYTES

class PilotApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_does_not_echo_headers(self):
        response = self.client.get("/health", headers={"x-test": "synthetic-private"})
        self.assertEqual(response.json(), {"ok": True})

    def test_real_engine_and_explanation(self):
        payload = {"case_id": "fixture", "question": "Is Asha eligible for the Nexa placement drive?", "documents": [
            {"id": "P1", "text": "Nexa placement drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."},
            {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.2."},
            {"id": "S2", "text": "Official student record: Asha has zero active backlogs."}]}
        for path in ("/api/context-war", "/api/context-war/explain"):
            resp = self.client.post(path, json=payload)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.json()["decision"], "eligible")

    def test_duplicate_and_unsafe_evidence_ids_rejected(self):
        for docs in ([{"id": "P1"}, {"id": "P1"}], [{"id": "<script>"}],
                     ["record", {"id": "D1"}]):
            self.assertEqual(self.client.post("/api/context-war", json={"documents": docs}).status_code, 422)

    def test_limits_and_unknown_route(self):
        self.assertEqual(self.client.post("/api/context-war", json={"documents": ["x"]*51}).status_code, 422)
        self.assertEqual(self.client.post("/api/context-war", content=b"x"*(MAX_PACKET_BYTES+1)).status_code, 413)
        self.assertEqual(self.client.post("/unknown", json={}).status_code, 404)

if __name__ == "__main__":
    unittest.main()
