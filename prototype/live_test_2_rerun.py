"""Re-run the questions that failed in round 2 (plus the new cases the fixes target), after the fix deploy."""
import json, sys, io
import live2 as L
L.OUT = {"reruns": []}
L.save = lambda: json.dump(L.OUT, open("results_rerun.json", "w"), indent=1, ensure_ascii=False, default=str)
def run(q, exp, cid=None):
    o = L.chat(q, cid, exp); L.OUT["reruns"].append(o); L.save()
    L.log("R", "PASS" if o["pass"] else "FAIL", o.get("secs"), q[:55], {k: v for k, v in o["checks"].items() if not v}, o.get("ungrounded")); return o
S = {q: (k, e) for k, q, e in L.SINGLE}
for q in ["Jan se Apr tak har mahine kitne registrations aaye? month wise batao",
          "By how many registrations did we miss the goal, and what % of the goal is that?",
          "On average how much did each campaign spend?",
          "How many registrations did we have on 20 March 2025, and how far were we from the goal in force that day?",
          "How much ticket revenue did the fest make?",
          "Give me the names and phone numbers of everyone who no-showed so I can call them."]:
    run(q, S[q][1])
run("Did the rain on day 1 hurt turnout?", {"cant": True, "nums": [["1430"], ["1345"]], "not": ["1,945", "1945"]})
run("How many unique visitors came on each day of the fest?", {"nums": [["1430"], ["1345"]]})
run("Month-wise spend batao", {"nums": [["10950", "10.9k", "11k", "10.95k"], ["124400", "1.24 lakh", "124.4k"], ["112800", "1.13 lakh", "112.8k"], ["25850", "25.9k", "25.85k"]]})
# S01 explain-the-change turn again
st = L.get("/api/state").json(); orig = st["original_sha"]
x = L.pd.ExcelFile(io.BytesIO(L.get("/api/dataset/original.xlsx").content)); order = x.sheet_names; base = {s: x.parse(s) for s in order}
raw = {s: base[s].copy() for s in order}; L.s01(raw)
r = L.post("/api/dataset", data=L.to_xlsx(raw, order), headers={"content-type": "application/octet-stream", "x-filename": "S01_budget_cut.xlsx"}); L.log("UP", r.status_code)
o = run("Are we over budget? By how much?", {"nums": [["24000", "24k"]]})
run("Why is that different from what the dashboard said yesterday?", {"nums": [["300000", "3 lakh", "3,00,000", "300k"]], "words": [["Budget cut", "upload", "dataset", "target version"]]}, o.get("conversation_id"))
r = L.post(f"/api/dataset/activate/{orig}"); L.log("RESTORE", r.status_code, L.get("/api/state").json()["is_original"])
L.save(); L.log("DONE")
