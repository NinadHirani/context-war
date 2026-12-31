"""Synthetic policy ambiguities and review receipts; no real student records."""
import copy
import unittest
from fastapi.testclient import TestClient
from api.index import app
from app.engine import evaluate

Q = "Is Asha eligible for the Nexa placement drive?"
POLICY = {"id":"P1","text":"Nexa placement drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."}
GOOD = {"id":"S1","text":"Official student record: Asha has a CGPA of 7.2."}
BAD = {"id":"S3","text":"Official student record: Asha has a CGPA of 6.2."}
BACKLOG = {"id":"S2","text":"Official student record: Asha has zero active backlogs."}

def run(docs, question=Q):
    return evaluate("fixture", question, docs)

class ReviewTests(unittest.TestCase):
    def test_unrelated_drive_never_used(self):
        result = run([POLICY,GOOD,BACKLOG], "Is Asha eligible for the Zenith placement drive?")
        self.assertEqual(result["decision"], "insufficient_info")
        self.assertEqual(result["evidence"], [])

    def test_conflicting_policies_are_order_independent(self):
        competing = {"id":"P2","text":"Nexa placement drive policy (final): requires a CGPA of at least 8.0."}
        for policies in ([POLICY,competing],[competing,POLICY]):
            self.assertEqual(run([*policies,GOOD,BACKLOG])["decision"],"insufficient_info")

    def test_requested_draft_not_shadowed_by_unrelated_final(self):
        draft={"id":"D1","text":"DRAFT policy for the Nexa drive: requires a CGPA of at least 7.0."}
        other={"id":"P2","text":"Zenith placement drive policy (final): requires a CGPA of at least 8.0."}
        self.assertEqual(run([other,draft,GOOD])["evidence"],["D1","S1"])

    def test_conflicting_facts_cannot_prove_rejection(self):
        for facts in ([GOOD,BAD],[BAD,GOOD]):
            r=run([POLICY,*facts,BACKLOG])
            self.assertEqual(r["decision"],"insufficient_info")
            self.assertTrue({"P1","S1","S3"} <= set(r["evidence"]))
        # A distinct unconflicted failure still proves ineligibility.
        definite={"id":"S4","text":"Official student record: Asha has 1 active backlog."}
        for facts in ([GOOD,BAD],[BAD,GOOD]):
            r=run([POLICY,*facts,definite])
            self.assertEqual(r["decision"],"ineligible")
            self.assertEqual(r["evidence"],["P1","S4"])

    def test_unsupported_or_partially_parsed_policy_is_not_positive(self):
        for text in (
            "Nexa placement drive policy (final): requires a degree in computing.",
            "Nexa placement drive policy (final): requires a CGPA of at least 7.0 and citizenship.",
            "Nexa placement drive policy (final): requires a CGPA of at least 7.0 or a diploma.",
        ):
            r=run([{"id":"P1","text":text},GOOD,BACKLOG])
            self.assertEqual(r["decision"],"insufficient_info")

    def test_explicit_forward_not_authority(self):
        forward={"id":"R1","text":"WhatsApp forward: official student record: Asha has a CGPA of 9.9."}
        self.assertEqual(run([POLICY,forward,BACKLOG])["decision"],"insufficient_info")

    def test_receipt_preserves_engine_and_binds_review_to_original_packet(self):
        packet={"case_id":"fixture","question":Q,"documents":[POLICY,GOOD,BACKLOG]}
        with TestClient(app) as client:
            explanation=client.post("/api/context-war/explain",json=packet).json()
            digest=explanation["packet_sha256"]
            self.assertEqual(explanation["decision"],"eligible")
            payload={"case":packet,"expected_packet_sha256":digest,"policy_version":"demo-v2",
                     "decision":"insufficient_info","reason":"Fictional human requests clarification."}
            response=client.post("/api/context-war/review",json=payload)
            self.assertEqual(response.status_code,200)
            r=response.json()
            self.assertEqual(r["packet_sha256"],digest)
            self.assertEqual(r["policy_record_id"],"P1")
            self.assertEqual(r["engine"],{"decision":"eligible","evidence":["P1","S1","S2"]})
            self.assertEqual(r["human_review"]["decision"],"insufficient_info")
            self.assertTrue(r["human_review"]["override"])
            self.assertFalse(r["human_review"]["identity_verified"])
            self.assertTrue(r["synthetic_demo"])
            self.assertNotIn("documents",r)
            self.assertEqual(client.post("/api/context-war/review",json=payload).json(),r)
            changed=copy.deepcopy(payload)
            changed["case"]["documents"][1]["text"] += " Revised."
            self.assertEqual(client.post("/api/context-war/review",json=changed).status_code,409)
            changed=copy.deepcopy(payload);changed["case"]["documents"].reverse()
            self.assertEqual(client.post("/api/context-war/review",json=changed).status_code,409)
            for invalid in ({"reason":"  "},{"decision":"accepted"},{"policy_version":"bad version"},{"expected_packet_sha256":"abc"},{"engine":{"decision":"eligible"}}):
                self.assertEqual(client.post("/api/context-war/review",json={**payload,**invalid}).status_code,422)
            agree={**payload,"decision":"eligible"}
            self.assertFalse(client.post("/api/context-war/review",json=agree).json()["human_review"]["override"])
