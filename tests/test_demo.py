from app.engine import evaluate

DOCS = [
    {"id": "D1", "text": "Nexa placement drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."},
    {"id": "D2", "text": "DRAFT policy for the Nexa drive: requires a CGPA of at least 7.5."},
    {"id": "D3", "text": "Official student record: Asha has a CGPA of 7.2."},
    {"id": "D4", "text": "Asha's semester 5 marksheet scan."},
    {"id": "D5", "text": "Official student record: Asha has zero active backlogs."},
]

def test_demo_case():
    out = evaluate("case-1", "Is Asha eligible for the Nexa placement drive?", DOCS)
    assert out["decision"] == "eligible"
    assert out["evidence"] == ["D1", "D3", "D5"], out

def test_disqualifier():
    docs = [DOCS[0], DOCS[1],
            {"id": "D3", "text": "Official student record: Asha has a CGPA of 6.8."},
            {"id": "D5", "text": "Official student record: Asha has zero active backlogs."}]
    out = evaluate("case-2", "Is Asha eligible for the Nexa placement drive?", docs)
    assert out["decision"] == "ineligible"
    assert "D1" in out["evidence"] and "D3" in out["evidence"]

def test_draft_alone_not_a_trap():
    docs = [
        {"id": "D1", "text": "Nexa drive policy: requires a CGPA of at least 7.0 and zero active backlogs."},
        {"id": "D3", "text": "Official student record: Asha has a CGPA of 7.2."},
        {"id": "D5", "text": "Official student record: Asha has zero active backlogs."},
    ]
    out = evaluate("case-3", "Is Asha eligible for the Nexa placement drive?", docs)
    assert out["decision"] == "eligible"

def test_correction_wins():
    docs = [
        {"id": "D1", "text": "Nexa drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."},
        {"id": "D3", "text": "Official student record: Asha has a CGPA of 6.9."},
        {"id": "D7", "text": "Official correction: record D3 is corrected; Asha's CGPA is 7.4."},
        {"id": "D5", "text": "Official student record: Asha has zero active backlogs."},
    ]
    out = evaluate("case-4", "Is Asha eligible for the Nexa placement drive?", docs)
    assert out["decision"] == "eligible"
    assert "D7" in out["evidence"] and "D3" not in out["evidence"]

def test_missing_backlog_fact():
    docs = [
        {"id": "D1", "text": "Nexa drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."},
        {"id": "D3", "text": "Official student record: Asha has a CGPA of 7.2."},
    ]
    out = evaluate("case-5", "Is Asha eligible for the Nexa placement drive?", docs)
    assert out["decision"] == "insufficient_info"
