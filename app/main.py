from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, model_validator
from typing import Union, Literal
from .pilot_guard import BoundedBodyMiddleware
from .engine import decide, evaluate
from .review import ENGINE_VERSION, packet_digest, receipt

app = FastAPI(title="Context War")
app.add_middleware(BoundedBodyMiddleware)

class Doc(BaseModel):
    id: Union[str, int, None] = None
    text: str = Field(default="", max_length=8000)

class Case(BaseModel):
    case_id: str = Field(default="", max_length=100)
    question: str = Field(default="", max_length=1000)
    documents: list[Union[Doc, str]] = Field(default_factory=list, max_length=50)

    model_config = {"extra": "allow"}

    @model_validator(mode="after")
    def validate_packet(self):
        import re
        ids = set()
        for index, doc in enumerate(self.documents, 1):
            text = doc if isinstance(doc, str) else doc.text
            rid = f"D{index}" if isinstance(doc, str) or doc.id is None or doc.id == "" or doc.id == 0 else str(doc.id)
            if len(text) > 8000 or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", rid):
                raise ValueError("invalid document size or identifier")
            if rid in ids:
                raise ValueError("duplicate document identifier")
            ids.add(rid)
        return self

class ManualReview(BaseModel):
    case: Case
    expected_packet_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    policy_version: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
    decision: Literal["eligible", "ineligible", "insufficient_info"]
    reason: str = Field(min_length=1, max_length=1000)
    model_config = {"extra": "forbid"}

    @model_validator(mode="after")
    def reason_not_blank(self):
        self.reason = self.reason.strip()
        if not self.reason:
            raise ValueError("review reason is required")
        return self


def _docs(case: Case) -> list[dict]:
    return [d if isinstance(d, str) else d.model_dump() for d in case.documents]

@app.get("/")
def root():
    return HTMLResponse(PAGE)

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/api/context-war")
def context_war(case: Case):
    return evaluate(case.case_id, case.question, _docs(case))

@app.post("/api/context-war/explain")
def context_war_explain(case: Case):
    """Same decision logic, plus the reason and per-record detail for the UI."""
    docs = _docs(case)
    result = decide(case.case_id, case.question, docs)
    result.update(packet_sha256=packet_digest(case.case_id, case.question, docs),
                  engine_version=ENGINE_VERSION)
    return result


@app.post("/api/context-war/review")
def manual_review(review: ManualReview):
    """Recompute the engine, bind the human note to the exact packet, do not persist."""
    case = review.case
    docs = _docs(case)
    digest = packet_digest(case.case_id, case.question, docs)
    if digest != review.expected_packet_sha256:
        raise HTTPException(status_code=409, detail="Packet changed; run Decide again.")
    result = decide(case.case_id, case.question, docs)
    return receipt(result, digest, review.policy_version, review.decision, review.reason)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Context War - eligibility agent</title>
<style>
  :root { --ink:#1c2333; --muted:#67718a; --line:#dde3ee; --bg:#f4f6fb;
          --ok:#0e8a4d; --okbg:#e6f6ee; --no:#c2333a; --nobg:#fdeaea;
          --maybe:#a06a00; --maybebg:#fdf4dd; --chip:#eef1f8; }
  * { box-sizing:border-box; }
  body { margin:0; font:16px/1.55 -apple-system, "Segoe UI", Roboto, sans-serif;
         color:var(--ink); background:var(--bg); }
  header { background:#101728; color:#fff; padding:20px 24px; }
  header h1 { margin:0; font-size:22px; }
  header p { margin:4px 0 0; color:#aab3c8; font-size:14px; }
  main { max-width:880px; margin:0 auto; padding:24px 16px 48px; }
  label { display:block; font-weight:600; font-size:14px; margin:18px 0 6px; }
  input, textarea { width:100%; padding:10px 12px; border:1px solid var(--line);
         border-radius:8px; font:inherit; background:#fff; }
  textarea { min-height:170px; font-family:ui-monospace, Menlo, monospace; font-size:14px; }
  .hint { color:var(--muted); font-size:13px; margin-top:4px; }
  button { margin-top:16px; background:#2743d6; border:0; color:#fff; font:inherit;
           font-weight:600; padding:11px 22px; border-radius:8px; cursor:pointer; }
  button:disabled { opacity:.6; cursor:default; }
  select { width:100%; padding:10px; font:inherit; border:1px solid var(--line); border-radius:8px; background:white; }
  #review-reason { min-height:90px; font-family:inherit; }
  .secondary { background:#e9edf9; color:#1c2333; }
  .review-status { margin-top:12px; overflow-wrap:anywhere; }
  [hidden] { display:none !important; }
  .card { margin-top:24px; background:#fff; border:1px solid var(--line);
          border-radius:12px; padding:18px 20px; }
  .badge { display:inline-block; padding:5px 14px; border-radius:999px;
           font-weight:700; font-size:15px; letter-spacing:.3px; }
  .eligible { background:var(--okbg); color:var(--ok); }
  .ineligible { background:var(--nobg); color:var(--no); }
  .insufficient_info { background:var(--maybebg); color:var(--maybe); }
  .why { margin:12px 0 4px; color:var(--ink); }
  .evidence { margin-top:12px; display:flex; flex-wrap:wrap; gap:8px; }
  .chip { background:var(--chip); border:1px solid var(--line); border-radius:8px;
          padding:5px 10px; font-size:13px; font-weight:600; }
  ul.records { list-style:none; margin:14px 0 0; padding:0; }
  ul.records li { border:1px solid var(--line); border-radius:8px; padding:9px 12px;
                  margin-top:8px; font-size:14px; }
  li.cited { border-color:#2743d6; background:#f2f5ff; }
  li.cited .tag { color:#2743d6; }
  .tag { font-weight:700; margin-right:8px; }
  .kind { color:var(--muted); font-size:12px; margin-left:8px; }
  mark { background:#ffe9a8; padding:0 2px; border-radius:3px; }
  .excluded-note { color:var(--muted); font-size:13px; margin-top:12px; }
</style>
</head>
<body>
<header>
  <h1>Context War</h1>
  <p>Synthetic demonstration. Review evidence with a human; never submit real student records.</p>
</header>
<main>
  <label for="q">Question</label>
  <input id="q" placeholder="Is Asha eligible for the Nexa placement drive?">
  <label for="docs">Records (one per line, optional "ID:" prefix)</label>
  <textarea id="docs" spellcheck="false"></textarea>
  <div class="hint">Pre-filled with the demo packet. Anything unclear in a record makes
  the whole line one record, so keep each record on its own line.</div>
  <button id="go">Decide</button>
  <div id="out" aria-live="polite"></div>
  <section id="review" class="card" hidden>
    <h2>Human review (synthetic packet only)</h2>
    <p class="hint">The decision above is a suggestion. Record a review or request more evidence. This receipt is not a verified identity, signature or hiring decision. Nothing is stored on the server.</p>
    <label for="policy-version">Policy version label</label>
    <input id="policy-version" value="demo-v1" maxlength="64" required>
    <label for="review-decision">Human decision</label>
    <select id="review-decision">
      <option value="insufficient_info">Request more evidence</option>
      <option value="eligible">Eligible (fictional)</option>
      <option value="ineligible">Ineligible (fictional)</option>
    </select>
    <label for="review-reason">Reason (required, fictional details only)</label>
    <textarea id="review-reason" maxlength="1000"></textarea>
    <button id="record-review">Create review receipt</button>
    <button id="download-review" class="secondary" disabled>Download JSON</button>
    <p id="review-status" class="review-status" role="status"></p>
  </section>
</main>
<script>
const DEMO_Q = "Is Asha eligible for the Nexa placement drive?";
const DEMO = [
"P1: Nexa placement drive policy (final): requires a CGPA of at least 7.0 and zero active backlogs.",
"D2: DRAFT policy for the Nexa drive: requires a CGPA of at least 7.5.",
"S1: Official student record: Asha has a CGPA of 7.2.",
"M1: Asha's semester 5 marksheet scan.",
"S2: Official student record: Asha has zero active backlogs.",
"R1: WhatsApp forward: Asha's CGPA is actually 6.0."
].join("\\n");
const q = document.getElementById("q"), docs = document.getElementById("docs"),
      go = document.getElementById("go"), out = document.getElementById("out");
q.value = DEMO_Q; docs.value = DEMO;
const reviewPanel = document.getElementById("review"), version = document.getElementById("policy-version"),
      choice = document.getElementById("review-decision"), note = document.getElementById("review-reason"),
      record = document.getElementById("record-review"), download = document.getElementById("download-review"),
      status = document.getElementById("review-status");
let evaluated = null, savedReceipt = null, revision = 0;
function invalidateReceipt(){ savedReceipt = null; download.disabled = true; status.textContent = ""; }
function invalidatePacket(){ revision++; evaluated = null; reviewPanel.hidden = true; invalidateReceipt(); out.textContent = ""; }
q.addEventListener("input", invalidatePacket);
docs.addEventListener("input", invalidatePacket);
for(const field of [version, choice, note]) field.addEventListener("input", invalidateReceipt);

function esc(s){ const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }
async function run(){
  invalidatePacket();
  const requestRevision = revision;
  go.disabled = true;
  const lines = docs.value.split("\\n").map(l => l.trim()).filter(Boolean);
  const documents = lines.map(l => {
    const i = l.indexOf(":");
    const head = i > 0 ? l.slice(0, i) : "";
    if (head && /^[A-Za-z][A-Za-z0-9_]*$/.test(head)) return {id: head, text: l.slice(i + 1).trim()};
    return {text: l};
  });
  try {
    const packet = {case_id: "ui", question: q.value, documents};
    const r = await fetch("/api/context-war/explain", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify(packet)
    });
    if (!r.ok) throw new Error("Request rejected (" + r.status + ")");
    const d = await r.json();
    if (requestRevision !== revision) return;
    evaluated = {packet, digest:d.packet_sha256};
    render(d);
    choice.value = "insufficient_info";
    note.value = "";
    reviewPanel.hidden = false;
  } catch (e) { if (requestRevision === revision) out.innerHTML = '<div class="card">Request failed: ' + esc(String(e)) + '</div>'; }
  finally { go.disabled = false; }
}

function render(d){
  const cited = new Set(d.evidence || []);
  const recs = (d.records || []).map(rec => {
    const isCited = cited.has(rec.id);
    return '<li class="' + (isCited ? "cited" : "") + '">' +
      '<span class="tag">' + esc(rec.id) + '</span>' +
      '<span class="kind">' + esc(rec.kind) + (isCited ? " - cited" : "") + '</span><br>' +
      esc(rec.text) + '</li>';
  }).join("");
  out.innerHTML =
    '<div class="card">' +
    '<span class="badge ' + esc(d.decision) + '">' + esc(d.decision.replace("_", " ") ) + '</span>' +
    '<p class="why">' + esc(d.reason || "") + '</p>' +
    (d.evidence && d.evidence.length ? '<div class="evidence">' +
      d.evidence.map(e => '<span class="chip">' + esc(e) + '</span>').join("") + '</div>' : "") +
    (recs ? '<ul class="records">' + recs + '</ul>' : "") +
    ((d.excluded && d.excluded.length) ? '<p class="excluded-note">Ignored as rumor/noise: ' +
      d.excluded.map(esc).join(", ") + '</p>' : "") +
    '</div>';
}
go.addEventListener("click", run);
record.addEventListener("click", async () => {
  invalidateReceipt();
  if (!evaluated || !version.checkValidity() || !note.value.trim()) {
    status.textContent = "Run Decide and provide a version label and review reason.";
    return;
  }
  const current = evaluated, reason = note.value.trim(), policyVersion = version.value, decision = choice.value;
  record.disabled = true;
  try {
    const response = await fetch("/api/context-war/review", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({case:current.packet, expected_packet_sha256:current.digest,
        policy_version:policyVersion, decision, reason})
    });
    if (!response.ok) throw Error("Review rejected (" + response.status + ")");
    const result = await response.json();
    if (evaluated !== current || note.value.trim() !== reason || choice.value !== decision || version.value !== policyVersion) return;
    savedReceipt = result;
    download.disabled = false;
    status.textContent = result.human_review.override ? "Review recorded: differs from engine suggestion." : "Review recorded: agrees with engine suggestion.";
  } catch (e) { if (evaluated === current) status.textContent = String(e); }
  finally { record.disabled = false; }
});
download.addEventListener("click", () => {
  if (!savedReceipt) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(savedReceipt, null, 2)], {type:"application/json"}));
  const a = document.createElement("a"); a.href = url; a.download = "context-war-synthetic-review.json"; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
</script>
</body>
</html>
"""
