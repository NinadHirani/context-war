"""Context War - eligibility agent for a fictional campus placement office.

Given a question and a packet of short records, decide whether a student
qualifies for a drive and cite the smallest set of records (max 5) that
proves the answer.

Precedence rules (from the problem statement):
  1. A final policy replaces its draft.
  2. An official correction replaces the earlier record it corrects.
  3. A proven disqualifier rules the student out.
  4. Otherwise: all requirements proven -> eligible; missing evidence or
     conflicting records of equal authority -> insufficient_info.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

DECISION_ELIGIBLE = "eligible"
DECISION_INELIGIBLE = "ineligible"
DECISION_INSUFFICIENT = "insufficient_info"

MAX_EVIDENCE = 5

# ---------- record model ----------

@dataclass
class Record:
    rid: str
    text: str
    kind: str = "other"          # policy | policy_draft | correction | student | noise
    drive: Optional[str] = None
    supersedes: Optional[str] = None   # rid this record replaces
    corrected: Optional[str] = None    # rid this correction fixes

# ---------- normalisation ----------

_num = r"(\d+(?:\.\d+)?)"

def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()

# ---------- classification ----------

DRAFT_PAT = re.compile(r"\bdraft\b", re.I)
FINAL_PAT = re.compile(r"\bfinal\b", re.I)
CORRECTION_PAT = re.compile(r"correction|corrected|retract|supersede", re.I)
STUDENT_PAT = re.compile(
    r"\b(student|cgpa|backlog|percentage|aggregate|semester|gpa|marks?)\b", re.I)
POLICY_PAT = re.compile(
    r"\b(requir|eligib|minimum|must have|criteria|policy|only students|"
    r"shortlist|cutoff|cut-off|at least|no more than|zero backlogs?)\b", re.I)
NOISE_PAT = re.compile(
    r"\b(rumor|rumour|forward(?:ed)?|whatsapp|group chat|gossip|unofficial|"
    r"heard|hearsay|word going around|circulating|claim|says?|unverified)\b", re.I)
OFFICIAL_PAT = re.compile(
    r"\b(official|registrar|verified|certified|transcript)\b", re.I)
SUPERSEDE_PAT = re.compile(
    r"(?:replaces|supersedes|overrides|instead of|replaces record)\s*[:\- ]?\s*([A-Z]\d+)", re.I)


def classify(rid: str, text: str) -> Record:
    t = _norm(text)
    rec = Record(rid=rid, text=t)
    m = SUPERSEDE_PAT.search(t)
    if m:
        rec.supersedes = m.group(1).upper()

    # Rumors and forwards never decide anything, however policy-shaped they read.
    if re.search(r"\b(?:rumou?r|whatsapp|forward(?:ed)?|unofficial|hearsay|unverified)\b", t, re.I) or (NOISE_PAT.search(t) and not OFFICIAL_PAT.search(t)):
        rec.kind = "noise"
        return rec

    if CORRECTION_PAT.search(t) and (STUDENT_PAT.search(t) or POLICY_PAT.search(t)):
        rec.kind = "correction"
        cm = re.search(r"\brecord\s+([A-Z]\d+)", t) or \
            re.search(r"correct\w*\s+(?:record\s+)?([A-Z]\d+)", t, re.I)
        if cm:
            rec.corrected = cm.group(1).upper()
        rec.drive = _drive_of(t)
        return rec

    if POLICY_PAT.search(t) and not STUDENT_CGPA_ONLY(t):
        rec.kind = "policy_draft" if DRAFT_PAT.search(t) else "policy"
        if FINAL_PAT.search(t):
            rec.kind = "policy"
        rec.drive = _drive_of(t)
        return rec

    if STUDENT_PAT.search(t) and not NOISE_PAT.search(t):
        rec.kind = "student"
        rec.drive = _drive_of(t)
        return rec

    if NOISE_PAT.search(t):
        rec.kind = "noise"
    return rec


def STUDENT_CGPA_ONLY(t: str) -> bool:
    """A bare student fact ('CGPA is 7.2') is not a policy."""
    return bool(re.search(r"\b(cgpa|gpa|percentage|backlogs?)\b", t, re.I)) and \
        not POLICY_PAT.search(t)


def _drive_of(t: str) -> Optional[str]:
    m = re.search(r"\b([A-Z][A-Za-z0-9&.]+)\s+(?:drive|placement|hiring|recruitment)\b", t)
    if m and m.group(1).lower() not in {"the", "a", "campus", "placement"}:
        return m.group(1)
    return None

# ---------- who the question is about ----------

SUBJECT_PATS = [
    re.compile(r"\bis\s+([A-Z][a-z]+)\s+(?:eligible|qualified|shortlisted|fit|allowed|permitted)", re.I),
    re.compile(r"\b([A-Z][a-z]+)(?:'s)?\s+(?:eligibility|candidature|qualification)\b"),
    re.compile(r"\bfor\s+([A-Z][a-z]+)(?:'s)?\s+(?:drive|application|case)\b"),
]

STUDENT_NAME_PATS = [
    re.compile(r"\b(?:record|student)\s*:?\s*([A-Z][a-z]+)\s+(?:has|had|scored|secured|obtains?|holds|carries|earns?|is|stands)\b"),
    re.compile(r"\b([A-Z][a-z]+)(?:'s)?\s+(?:c\.?g\.?p\.?a|gpa|percentage|aggregate|backlogs?)\b", re.I),
]


def subject_name(question: str) -> Optional[str]:
    for pat in SUBJECT_PATS:
        m = pat.search(question)
        if m:
            return m.group(1)
    return None


def record_name(text: str) -> Optional[str]:
    for pat in STUDENT_NAME_PATS:
        m = pat.search(text)
        if m:
            return m.group(1)
    return None

# ---------- requirement extraction from policy text ----------

@dataclass
class Requirement:
    attr: str            # cgpa | backlogs | percentage | degree | year | other
    op: str              # min | max | eq | zero
    value: Optional[float]
    raw: str


REQ_PATTERNS = [
    ("cgpa", re.compile(
        r"\bc\.?g\.?p\.?a\b[^.;]{0,40}?(?:of|is|:)?\s*"
        r"(?:at least|minimum|min(?:imum)?\s*of|min\.?|>=|≥|above|over)?\s*" + _num, re.I)),
    ("cgpa", re.compile(
        r"(?:at least|minimum(?:\s*of)?|>=|≥)\s*" + _num + r"\s*c\.?g\.?p\.?a", re.I)),
    ("percentage", re.compile(
        r"\b(?:aggregate|overall)\s+percentage\b[^.;]{0,30}?" + _num + r"\s*%?", re.I)),
    ("percentage", re.compile(r"\bpercentage\b[^.;]{0,40}?" + _num + r"\s*%?", re.I)),
    ("percentage", re.compile(
        r"\b(?:minimum|at least|minimum of|min\.?)\s+" + _num + r"\s*%\b", re.I)),
    ("backlogs", re.compile(
        r"\b(?:zero|no|0)\s+(?:active\s+|pending\s+|standing\s+|outstanding\s+|live\s+)?backlogs?\b", re.I)),
    ("backlogs", re.compile(
        r"\b(?:must\s+have\s+)?clear(?:ed)?\s+(?:all\s+|their\s+|the\s+)?backlogs?\b", re.I)),
    ("backlogs", re.compile(
        r"\bbacklogs?\b[^.;]{0,30}?(?:at most|maximum|max\.?|<=|≤|no more than|fewer than|less than)?\s*"
        + _num, re.I)),
]


def extract_requirements(policy_text: str) -> list[Requirement]:
    """First matching requirement per attribute; later matches are distractors."""
    reqs: list[Requirement] = []
    seen_attrs: set[str] = set()
    taken: list[tuple[int, int]] = []
    for attr, pat in REQ_PATTERNS:
        if attr in seen_attrs:
            continue
        for m in pat.finditer(policy_text):
            s, e = m.span()
            if any(s < te and e > ts for ts, te in taken):
                continue
            taken.append((s, e))
            raw = m.group(0)
            if attr == "backlogs":
                if re.search(r"\b(zero|no|0|clear(?:ed)?)\b", raw, re.I):
                    reqs.append(Requirement(attr, "zero", 0.0, raw))
                else:
                    reqs.append(Requirement(attr, "max", float(m.group(1)), raw))
            else:
                if re.search(r"at least|minimum|min\.?|>=|≥|above|over", raw, re.I):
                    op = "min"
                elif re.search(r"at most|maximum|max\.?|<=|≤|no more than", raw, re.I):
                    op = "max"
                else:
                    op = "min"   # "CGPA of 7.0" read as a floor
                reqs.append(Requirement(attr, op, float(m.group(1)), raw))
            seen_attrs.add(attr)
            break
    return reqs

# ---------- student fact extraction ----------

FACT_CGPA = re.compile(r"\b(?:cgpa|gpa)\b[^.;]{0,30}?" + _num, re.I)
FACT_PCT = re.compile(r"\bpercentage\b[^.;]{0,30}?" + _num, re.I)
FACT_PCT_AGG = re.compile(r"\baggregate\b[^.;]{0,20}?" + _num + r"\s*%", re.I)
FACT_BL_N = re.compile(r"\b(\d+)\s+(?:active\s+|pending\s+|standing\s+|outstanding\s+)?backlogs?\b", re.I)
FACT_BL_ZERO = re.compile(
    r"\b(?:zero|no|0)\s+(?:active\s+|pending\s+|standing\s+|outstanding\s+|live\s+)?backlogs?\b", re.I)
FACT_BL_CLEARED = re.compile(r"\b(?:has\s+|have\s+)?clear(?:ed)?\s+(?:all\s+|the\s+)?backlogs?\b", re.I)


def extract_facts(text: str) -> dict[str, float]:
    facts: dict[str, float] = {}
    m = FACT_CGPA.search(text)
    if m:
        facts["cgpa"] = float(m.group(1))
    m = FACT_PCT.search(text) or FACT_PCT_AGG.search(text)
    if m:
        facts["percentage"] = float(m.group(1))
    m = FACT_BL_N.search(text)
    if m:
        facts["backlogs"] = float(m.group(1))
    elif FACT_BL_ZERO.search(text) or FACT_BL_CLEARED.search(text):
        facts["backlogs"] = 0.0
    return facts

# ---------- resolution ----------

def _as_policy_record(r: Record) -> Record:
    """Re-tag a correction whose text carries the policy itself."""
    kind = "policy_draft" if DRAFT_PAT.search(r.text) else "policy"
    return Record(rid=r.rid, text=r.text, kind=kind, drive=r.drive or _drive_of(r.text),
                  supersedes=r.supersedes, corrected=r.corrected)


def resolve_records(records: list[Record]) -> list[Record]:
    """Apply precedence: corrections over originals; final policy over draft."""
    live: dict[str, Record] = {r.rid: r for r in records}
    for r in records:
        if r.kind != "correction":
            continue
        if r.corrected and r.corrected in live:
            target = live[r.corrected]
            if target.kind in ("policy", "policy_draft") and POLICY_PAT.search(r.text) \
                    and not record_name(r.text):
                live[r.corrected] = _as_policy_record(r)
                live.pop(r.rid, None)   # the correction is consumed as policy
            else:
                live[r.corrected] = r
        elif r.drive:
            # a correction that rewrites a drive's policy without naming the record
            same_drive = [p for p in live.values()
                          if p.kind in ("policy", "policy_draft") and p.drive
                          and p.drive.lower() == r.drive.lower()]
            if same_drive and POLICY_PAT.search(r.text) and not record_name(r.text):
                live[same_drive[-1].rid] = _as_policy_record(r)
                live.pop(r.rid, None)   # the correction is consumed as policy
    # final policy replaces draft of the same drive
    drafts = [r for r in live.values() if r.kind == "policy_draft"]
    for d in drafts:
        final_same = [f for f in live.values()
                      if f.kind == "policy" and f.drive and d.drive
                      and f.drive.lower() == d.drive.lower()]
        if final_same:
            del live[d.rid]
    return list(live.values())


def operative_policy(live: list[Record], question: str) -> Optional[Record]:
    """Choose one unambiguous policy for the requested drive; never borrow another."""
    qdrive = _drive_of(question)
    candidates = [r for r in live if r.kind in ("policy", "policy_draft")]
    if qdrive:
        candidates = [r for r in candidates if r.drive and r.drive.lower() == qdrive.lower()]
    elif len({(r.drive or "").lower() for r in candidates}) > 1:
        return None
    finals = [r for r in candidates if r.kind == "policy"]
    candidates = finals or [r for r in candidates if r.kind == "policy_draft"]
    if not candidates or len({r.text for r in candidates}) != 1:
        return None  # multiple nonidentical policies require human clarification
    return min(candidates, key=lambda r: r.rid)

# This demonstration supports numeric CGPA, percentage and backlog criteria only.
# Detect common unsupported conditions; this is not a general policy parser.
UNSUPPORTED_POLICY = re.compile(
    r"\b(?:degree|diploma|bachelor|master|graduation|graduating|graduate|branch|discipline|"
    r"citizenship|nationality|experience|certification|interview|language proficiency|"
    r"age limit|age requirement|or|either|unless|except|conditional)\b", re.I)

# ---------- decision core ----------

def decide(case_id: str, question: str, docs: list[dict]) -> dict:
    records: list[Record] = []
    for i, d in enumerate(docs, 1):
        if isinstance(d, str):
            rid, text = f"D{i}", d
        else:
            rid = str(d.get("id") or d.get("doc_id") or f"D{i}")
            text = d.get("text") or d.get("content") or ""
        records.append(classify(rid, text))

    live = resolve_records(records)
    policy = operative_policy(live, question)
    subject = subject_name(question)

    student_facts: dict[str, tuple[float, str]] = {}
    conflicts: list[str] = []
    conflict_ids: dict[str, set[str]] = {}
    reasons_noise: list[str] = []
    for rec in live:
        if rec.kind == "noise":
            reasons_noise.append(rec.rid)
            continue
        if rec.kind in ("student", "correction"):
            name = record_name(rec.text)
            if subject and name and name.lower() != subject.lower():
                continue   # a record about another student never decides this one
            facts = extract_facts(rec.text)
            for k, v in facts.items():
                if k in student_facts and student_facts[k][0] != v:
                    conflicts.append(f"{k}: {student_facts[k][1]} vs {rec.rid}")
                    conflict_ids.setdefault(k, set()).update((student_facts[k][1], rec.rid))
                elif k not in student_facts:
                    student_facts[k] = (v, rec.rid)

    detail: dict = {"case_id": case_id, "policy": None, "facts": dict(student_facts),
                    "excluded": reasons_noise, "conflicts": conflicts,
                    "records": [{"id": r.rid, "kind": r.kind, "text": r.text}
                                for r in records],
                    "question": question}
    evidence: list[str] = []
    if policy is None:
        detail.update(decision=DECISION_INSUFFICIENT, evidence=[],
                      reason="No unambiguous operative policy found for the requested drive.")
        return detail

    reqs = extract_requirements(policy.text)
    detail["policy"] = policy.rid
    detail["requirements"] = [(r.attr, r.op, r.value) for r in reqs]
    evidence.append(policy.rid)
    if not reqs or UNSUPPORTED_POLICY.search(policy.text):
        detail.update(decision=DECISION_INSUFFICIENT, evidence=evidence,
                      reason="Policy contains no supported numeric requirement or includes a condition requiring manual interpretation.")
        return detail

    failing: list[Requirement] = []
    missing: list[Requirement] = []
    proofs: list[str] = []
    for req in reqs:
        if req.attr in conflict_ids:
            continue  # conflicting evidence cannot prove a disqualifier
        if req.attr not in student_facts:
            missing.append(req)
            continue
        val, rid = student_facts[req.attr]
        if _passes(req, val):
            proofs.append(rid)
        else:
            failing.append(req)

    if failing:
        # smallest proof of "no": the policy plus each failed fact
        for req in failing:
            rid = student_facts[req.attr][1]
            if rid not in evidence:
                evidence.append(rid)
        why = "; ".join(
            f"{student_facts[r.attr][0]:g} {r.attr} fails the {r.op} {r.value:g} required by {policy.rid}"
            for r in failing)
        detail.update(decision=DECISION_INELIGIBLE, evidence=evidence[:MAX_EVIDENCE], reason=why)
        return detail

    relevant_conflicts = {req.attr: conflict_ids[req.attr] for req in reqs if req.attr in conflict_ids}
    if relevant_conflicts:
        for ids in relevant_conflicts.values():
            for rid in sorted(ids):
                if rid not in evidence:
                    evidence.append(rid)
        why = "; ".join(f"{attr}: {', '.join(sorted(ids))}" for attr, ids in relevant_conflicts.items())
        detail.update(decision=DECISION_INSUFFICIENT, evidence=evidence[:MAX_EVIDENCE],
                      reason="Official records conflict: " + why + ".")
        return detail

    if missing:
        detail.update(decision=DECISION_INSUFFICIENT, evidence=evidence[:MAX_EVIDENCE],
                      reason="No record proves " + ", ".join(r.attr for r in missing) + ".")
        return detail

    for rid in proofs:
        if rid not in evidence:
            evidence.append(rid)
    why = "; ".join(
        f"{student_facts[r.attr][0]:g} {r.attr} meets the {r.op} {r.value:g} ({student_facts[r.attr][1]})"
        for r in reqs)
    detail.update(decision=DECISION_ELIGIBLE, evidence=evidence[:MAX_EVIDENCE], reason=why)
    return detail


def evaluate(case_id: str, question: str, docs: list[dict]) -> dict:
    d = decide(case_id, question, docs)
    return {"case_id": d["case_id"], "decision": d["decision"], "evidence": d["evidence"]}


def _passes(req: Requirement, val: float) -> bool:
    if req.op == "min":
        return val >= req.value
    if req.op == "max":
        return val <= req.value
    if req.op == "zero":
        return val == 0
    return True
