# Context War: build write-up

Klymb Vibe Code Hackathon, Problem 1 (Context War). Entry by Ninad Hirani.

## The reading that shaped the build

The problem is really about evidence: which five records, or fewer, prove the
verdict. The scoring formula makes that the design brief. The decision is worth
40 points, evidence is worth 60, and evidence scores 120 x matching IDs /
(submitted + expected), so both a missing record and a padded answer cost
points. Everything below serves one goal: get the verdict right, cite the
minimum set, never cite a record that cannot help.

## How the agent decides

1. Classify every record: final policy, draft policy, official correction,
   official student record, or noise (rumors, WhatsApp forwards, group-chat
   chatter, unrelated distractors). Noise never decides anything, however
   policy-shaped it reads, unless it carries an official marker
   (official / registrar / verified / certified / transcript).
2. Apply precedence: a correction replaces the record it corrects (and the
   superseded record must not appear in evidence); a final policy replaces its
   drive's draft; a lone draft with no final still governs.
3. Match the question to its drive, so a second drive's policy cannot leak in
   and a draft of the unasked drive cannot interfere.
4. Extract requirements (CGPA floor, zero-or-limited backlogs, percentage) and
   student facts, matching records to the question's student by name so other
   students' official records never poison the fact set.
5. Verdict: a proven disqualifier rules the student out (policy + that one
   record is the smallest proof). All requirements proven means eligible
   (policy + one record per requirement). Anything missing, or two official
   records in conflict, means insufficient_info (policy + the gap's records).

## Why a deterministic engine, not a live LLM call

Judges run up to 100 cases one at a time, each within 30 seconds, and the rules
forbid API keys in the repo or demo. A rule engine answers in milliseconds, is
valid by construction (distinct IDs from the request, at most five, no invented
IDs), and its behaviour is fully testable before submission. The AI in this
project is in the building, not the serving path.

## Testing: adversarial suite first

After the five demo tests passed, an 11-case adversarial suite was written
BEFORE touching the engine again (tests/test_adversarial.py). Its first run
caught five real defects, all fixed in the same pass:

1. a draft-only packet returned insufficient_info instead of using the draft;
2. an ineligible verdict cited passing proofs alongside the failing fact;
3. another student's official record poisoned the subject's fact set;
4. rumor-shaped policy texts ("Rumor: the cutoff dropped to 5.0") could govern;
5. a policy correction that did not name a record ID was silently ignored.

16/16 tests pass (5 demo + 11 adversarial). The scored endpoint stays byte-clean
({case_id, decision, evidence}); the one-line reason and per-record detail live
on POST /api/context-war/explain, which the built-in UI uses.

## What is pre-built

Nothing. Every line was produced during the 48-hour window; the full directed
build history is in PROMPTS.md.
