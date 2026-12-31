"""Fictional, stateless review receipts; no authentication or legal signature."""
from hashlib import sha256
import json

ENGINE_VERSION = "numeric-policy-demo-v2"
REVIEW_SCHEMA = "context-war-review-v1"


def packet_digest(case_id: str, question: str, documents: list) -> str:
    # Preserve document order and exact text so any submitted change invalidates
    # a previously rendered decision. The digest is not a privacy guarantee.
    payload = {"case_id": case_id, "question": question, "documents": documents}
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True,
                         separators=(",", ":")).encode("utf-8")
    return sha256(encoded).hexdigest()


def receipt(result: dict, digest: str, policy_version: str, disposition: str, reason: str) -> dict:
    return {
        "schema": REVIEW_SCHEMA,
        "engine_version": ENGINE_VERSION,
        "synthetic_demo": True,
        "case_id": result["case_id"],
        "packet_sha256": digest,
        "policy_record_id": result["policy"],
        "policy_version_label": policy_version,
        "engine": {"decision": result["decision"], "evidence": result["evidence"]},
        "human_review": {"decision": disposition, "reason": reason,
                         "override": disposition != result["decision"],
                         "identity_verified": False},
    }
