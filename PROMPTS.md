# AI-usage log (PROMPTS.md)

How this build was directed and revised. Newest entries at the bottom.

## Session 1 - Fri 18 Dec, ~8:15 PM IST (kickoff)

- Read all three problem statements live on klymb.ai and picked Problem 1
  (Context War): the spec pins the endpoint, the JSON shape and the scoring
  formula, so the solution can be scored deterministically against our own
  tests before submission.
- Directed the build toward a deterministic rule engine (policy precedence,
  corrections, minimal-evidence selection) instead of free-form LLM
  generation at request time, so live judging never depends on an API key
  and responses stay valid-by-construction (distinct IDs, max five).
- First pass wrote the record classifier, requirement and fact extractors,
  the precedence resolver and the evaluator, plus five tests modelled on
  the demo case.
- Deliberate steering applied after the first pass:
  - evidence for a passing student must be policy + one record per proved
    requirement, never extra records (the demo scores 88 when one needed
    record is missing and 85 when two unrelated ones are added);
  - corrections must replace the original record AND the corrected record
    must not appear in evidence;
  - a lone draft with no final must still count as the operative policy,
    otherwise honest packets get mis-scored.

## Session 2 - Sat 19 Dec, ~10:00 AM IST (scheduled build block)

- Wrote an adversarial test suite (tests/test_adversarial.py, 11 cases) before
  touching the engine: rumor/forward records that must never be cited and must
  never decide; a single changed fact flipping eligible -> ineligible; official
  corrections that reverse eligibility in both directions; a packet whose only
  policy is a draft; a two-drive packet where the draft of the unasked drive
  must not interfere; a packet carrying other students' official records; a
  30-record packet padded with mess-menu distractors; backlog word variants
  ("no pending backlogs"); and a correction that rewrites a policy without
  naming the record it replaces.
- The suite caught five real defects on its first run:
  1. a draft-only packet returned insufficient_info instead of using the draft
     as the operative policy (the README promised this; the code did not do it);
  2. an ineligible verdict cited passing proofs alongside the failing fact,
     when the smallest honest evidence set is policy + the failed fact;
  3. a record about a different student ("Rohit has a CGPA of 5.9") poisoned
     Asha's fact set; records are now name-matched against the question;
  4. rumor texts shaped like policies ("Rumor: the Nexa cutoff dropped to 5.0")
     were classified as policies and could govern; noise now wins whenever no
     official marker (official/registrar/verified/certified/transcript) is present;
  5. a correction that rewrites a drive's policy ("the requirement is now a
     CGPA of at least 8.0") was never applied unless it named a record ID; such
     corrections now replace the same-drive policy, are cited by their own ID,
     and the correction record is consumed so it cannot double as a student fact.
- Hardened the extractors in the same pass: backlog phrasing variants (no/zero/
  0 active, pending, standing, outstanding, live; "cleared all backlogs" on both
  the policy and the student side), aggregate-percentage phrasings, and one
  requirement per attribute so a distractor number later in the same policy
  sentence cannot create a second, contradictory requirement.
- Kept the scored endpoint byte-clean: POST /api/context-war still returns only
  {case_id, decision, evidence}; the one-line why and per-record detail live on
  a separate POST /api/context-war/explain used by the UI.
- Built the UI: GET / now serves a single-page tester (question + one record per
  line, prefilled with the demo packet). It shows the verdict badge, the
  one-line reason, evidence chips, and every record with cited ones highlighted
  (the record's own ID is highlighted inside its text) plus a note listing which
  records were ignored as rumor/noise.
- Live server check: health, scored endpoint, explain endpoint and the page all
  answered correctly over HTTP. 16/16 tests pass (5 demo + 11 adversarial).
- Nothing published, pushed or deployed; everything stays local pending the
  owner's answer to the 18 Dec publishing question.
