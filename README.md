# Context War — synthetic eligibility reasoning demo

A rule-based eligibility reasoning project built for a fictional campus placement office. It accepts a question and a packet of synthetic records, returns one of eligible, ineligible or insufficient_info, and cites up to five relevant records with an optional explanation.

## Local run

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and choose Decide with the included fictional demo packet. The app does not require an LLM key or external data.

## Verification

```bash
python -m pytest tests -q
# Optional UI check with the local server running:
python -m pip install playwright
python -m playwright install chromium
python scripts/check_browser.py
```

All 21 tests pass, including 30 independent boundary packets tested through the engine and both HTTP routes. The browser check exercises eligible, ineligible and insufficient-information results at 390x844 and 1280x800. These synthetic tests are not real-world accuracy evidence or an independent fairness review.

## API

POST /api/context-war accepts:

```json
{
  "case_id": "fixture",
  "question": "Is Asha eligible for the Nexa placement drive?",
  "documents": [
    {"id": "P1", "text": "Nexa placement drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs."},
    {"id": "S1", "text": "Official student record: Asha has a CGPA of 7.2."},
    {"id": "S2", "text": "Official student record: Asha has zero active backlogs."}
  ]
}
```

The fictional result is eligible, citing P1, S1 and S2. POST /api/context-war/explain additionally returns explanatory record details.

Precedence: final policy replaces draft, official correction replaces the corrected record, proven disqualification takes precedence, and conflicting or missing evidence produces insufficient_info.

## Scope

This is a finished local technical demonstration of rule extraction, evidence selection, input validation and transparent decision support. Never submit actual student records or use it to make real hiring/admission decisions. A real service would require human oversight, privacy and fairness review, authenticated tenancy, monitoring and independently validated accuracy. Existing hosted endpoints have not been updated by this review.

This is the canonical implementation. The private Vercel adapter is retained only for compatibility.
