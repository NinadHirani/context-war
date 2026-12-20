"""Adversarial cases: records that must never be cited, single-fact flips,
corrections that reverse eligibility, draft-only packets, multi-drive packets
and 30-record packets full of distractors."""
from app.engine import evaluate

BASE_POLICY = {"id": "P1", "text": "Nexa placement drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."}
GOOD_CGPA = {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.2."}
GOOD_BACKLOG = {"id": "S2", "text": "Official student record: Asha has zero active backlogs."}
Q = "Is Asha eligible for the Nexa placement drive?"


def _run(docs, question=Q, case_id="adv"):
    return evaluate(case_id, question, docs)


def test_rumors_never_cited_and_never_decide():
    docs = [
        BASE_POLICY,
        GOOD_CGPA,
        GOOD_BACKLOG,
        {"id": "R1", "text": "WhatsApp forward: Asha's CGPA is actually 6.0."},
        {"id": "R2", "text": "Class group chat says Asha has 2 active backlogs."},
        {"id": "R3", "text": "Rumor: the Nexa cutoff has been dropped to 5.0 CGPA."},
    ]
    out = _run(docs)
    assert out["decision"] == "eligible", out
    assert out["evidence"] == ["P1", "S1", "S2"], out


def test_single_changed_fact_reverses_answer():
    base = [BASE_POLICY, GOOD_CGPA, GOOD_BACKLOG]
    assert _run(base)["decision"] == "eligible"
    flipped = [BASE_POLICY,
               {"id": "S1", "text": "Official student record: Asha has a CGPA of 6.9."},
               GOOD_BACKLOG]
    out = _run(flipped)
    assert out["decision"] == "ineligible", out
    assert out["evidence"] == ["P1", "S1"], out


def test_correction_that_reverses_eligibility_up():
    docs = [
        BASE_POLICY,
        {"id": "S1", "text": "Official student record: Asha has a CGPA of 6.8."},
        {"id": "S2", "text": "Official student record: Asha has zero active backlogs."},
        {"id": "C1", "text": "Official correction: record S1 is corrected; Asha's CGPA is 7.4."},
    ]
    out = _run(docs)
    assert out["decision"] == "eligible", out
    assert "C1" in out["evidence"] and "S1" not in out["evidence"]


def test_correction_that_reverses_eligibility_down():
    docs = [
        BASE_POLICY,
        {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.4."},
        {"id": "S2", "text": "Official student record: Asha has zero active backlogs."},
        {"id": "C1", "text": "Official correction: record S1 is corrected; Asha's CGPA is 6.5."},
    ]
    out = _run(docs)
    assert out["decision"] == "ineligible", out
    assert "C1" in out["evidence"] and "S1" not in out["evidence"]


def test_draft_only_packet_is_operative():
    docs = [
        {"id": "D1", "text": "DRAFT policy for the Nexa drive: requires a CGPA of at least 7.5 and zero active backlogs."},
        GOOD_CGPA,          # 7.2 < 7.5 under the draft
        GOOD_BACKLOG,
    ]
    out = _run(docs)
    assert out["decision"] == "ineligible", out
    assert "D1" in out["evidence"]


def test_draft_only_packet_passing_student():
    docs = [
        {"id": "D1", "text": "DRAFT policy for the Nexa drive: requires a CGPA of at least 7.5 and zero active backlogs."},
        {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.6."},
        GOOD_BACKLOG,
    ]
    out = _run(docs)
    assert out["decision"] == "eligible", out
    assert out["evidence"] == ["D1", "S1", "S2"], out


def test_two_drives_only_the_asked_one_decides():
    docs = [
        BASE_POLICY,                                        # Nexa: 7.0
        {"id": "P2", "text": "Zenith placement drive policy (final): requires a CGPA of at least 8.0."},
        {"id": "D9", "text": "DRAFT policy for the Zenith drive: requires a CGPA of at least 9.0."},
        GOOD_CGPA,          # 7.2
        GOOD_BACKLOG,
    ]
    nexa = _run(docs, "Is Asha eligible for the Nexa placement drive?")
    assert nexa["decision"] == "eligible", nexa
    assert "P2" not in nexa["evidence"] and "D9" not in nexa["evidence"]

    zenith = _run(docs, "Is Asha eligible for the Zenith placement drive?")
    assert zenith["decision"] == "ineligible", zenith
    assert "P2" in zenith["evidence"], zenith          # final Zenith policy, not its draft
    assert "D9" not in zenith["evidence"]
    assert "P1" not in zenith["evidence"]


def test_other_students_records_are_ignored():
    docs = [
        BASE_POLICY,
        GOOD_CGPA,
        GOOD_BACKLOG,
        {"id": "X1", "text": "Official student record: Rohit has a CGPA of 5.9."},
        {"id": "X2", "text": "Official student record: Meera has 3 active backlogs."},
    ]
    out = _run(docs)
    assert out["decision"] == "eligible", out
    for bad in ("X1", "X2"):
        assert bad not in out["evidence"], out


def test_big_packet_with_distractors():
    docs = [BASE_POLICY,
            {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.2."},
            {"id": "S2", "text": "Official student record: Asha has zero active backlogs."}]
    for i in range(27):
        docs.append({"id": f"X{i}", "text": f"Mess menu for day {i}: paneer, rice, dal. Nothing to do with eligibility."})
    docs.append({"id": "R9", "text": "Forwarded message: Asha's CGPA is 5.0, pass it on."})
    docs.append({"id": "M1", "text": "Asha's semester 5 marksheet scan."})
    out = _run(docs)
    assert out["decision"] == "eligible", out
    assert out["evidence"] == ["P1", "S1", "S2"], out


def test_backlog_word_variants():
    policy = {"id": "P1", "text": "Nexa drive policy (final): CGPA of at least 7.0 and no pending backlogs."}
    docs = [policy,
            {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.2."},
            {"id": "S2", "text": "Official student record: Asha has no pending backlogs."}]
    out = _run(docs)
    assert out["decision"] == "eligible", out


def test_policy_correction_replaces_policy():
    docs = [
        {"id": "P1", "text": "Nexa placement drive policy (final): requires a CGPA of at least 7.0."},
        {"id": "C1", "text": "Official correction: the Nexa drive policy is corrected; the requirement is now a CGPA of at least 8.0."},
        GOOD_CGPA,          # 7.2
        GOOD_BACKLOG,
    ]
    out = _run(docs)
    assert out["decision"] == "ineligible", out
    assert "C1" in out["evidence"], out
