# Context War (Klymb Vibe Code Hackathon, Problem 1)

An eligibility agent for a fictional campus placement office. Give it a
question and a packet of 30 short records; it decides whether the student
qualifies and cites the smallest set of records (max five) that proves the
answer.

## Run

    pip install -r requirements.txt
    uvicorn app.main:app --port 8000

## API

POST /api/context-war

    {
      "case_id": "case-1",
      "question": "Is Asha eligible for the Nexa placement drive?",
      "documents": [{"id": "D1", "text": "..."}, ...]
    }

Response:

    {"case_id": "case-1", "decision": "eligible", "evidence": ["D1", "D3", "D5"]}

## Precedence rules

1. A final policy replaces its draft.
2. An official correction replaces the record it corrects.
3. A proven disqualifier rules the student out.
4. Otherwise: all requirements proven -> eligible; anything missing or
   conflicting at equal authority -> insufficient_info.

## UI

    uvicorn app.main:app --port 8000   # then open http://localhost:8000

A single-page tester: paste a question and a packet (one record per line,
optional "ID:" prefix), get the verdict, the one-line reason, evidence chips,
and every record with the cited ones highlighted plus a note on what was
ignored as rumor/noise. The explain detail comes from
POST /api/context-war/explain; the scored endpoint stays clean.

## Tests

    python -m pytest tests/ -q   # 16 tests: demo + adversarial suite
