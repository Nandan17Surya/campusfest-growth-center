"""Live round 2: unfamiliar questions, calculations, can't-answer, follow-up chains, changed data, persistence.
Run against the deployed app. Every expected value was computed separately with pandas from the original workbook."""
import io, json, os, re, sys, time, hashlib
import pandas as pd, requests

BASE = os.getenv("BASE", "https://campusfest-growth-center-silk.vercel.app")
H = {"x-user": "live-test-2"}
OUT = {"base": BASE, "started": time.strftime("%Y-%m-%d %H:%M:%S"), "singles": [], "chains": [], "changed": [], "persistence": {}, "ui": {}}
def log(*a): print(*a, flush=True)
RES = os.getenv("RES", "results2.json")
def save(): json.dump(OUT, open(RES, "w"), indent=1, ensure_ascii=False, default=str)
def get(p, **kw): return requests.get(BASE + p, headers=H, timeout=120, **kw)
def post(p, **kw):
    hd = dict(H); hd.update(kw.pop("headers", {})); return requests.post(BASE + p, headers=hd, timeout=180, **kw)
def patch(p, **kw): return requests.patch(BASE + p, headers=H, timeout=120, **kw)

def norm(s): return re.sub(r"(?<=\d),(?=\d)", "", s or "").replace("₹", "").replace(" ", " ")
CANT = ["L1", "L2", "L3", "L4", "L5", "L6", "L7", "L8", "L9", "L10", "L11", "L12", "not in the data", "doesn't have", "does not have",
        "don't have", "do not have", "can't answer", "cannot answer", "can't tell", "cannot tell", "not tracked", "not recorded",
        "isn't in", "is not in", "no data", "doesn't record", "does not record", "doesn't include", "does not include", "not available", "can't say"]

def grade(reply, exp):
    r = norm(reply); low = r.lower(); res = {}
    for i, alts in enumerate(exp.get("nums", [])):          # each item: list of acceptable spellings, one must appear
        res[f"num:{alts[0]}"] = any(re.search(r"(?<![\d.])" + re.escape(a) + r"(?![\d])", r) for a in alts)
    for kw in exp.get("words", []):                          # each item: list of alternatives (case-insensitive)
        res[f"word:{kw[0]}"] = any(k.lower() in low for k in kw)
    if exp.get("cant"):
        res["says data can't answer"] = any(k.lower() in low for k in CANT)
    for bad in exp.get("not", []):
        res[f"not:{bad}"] = bad.lower() not in low
    return res

def chat(q, cid=None, exp=None):
    t0 = time.time(); body = {"message": q}
    if cid: body["conversation_id"] = cid
    try:
        r = post("/api/chat", json=body); j = r.json()
    except Exception as e:
        return {"q": q, "error": str(e), "pass": False, "checks": {}}
    rep = j.get("reply") or j.get("error") or ""
    g = (j.get("grounding") or {})
    out = {"q": q, "status": r.status_code, "secs": round(time.time() - t0, 1), "reply": rep,
           "grounded": g.get("grounded"), "ungrounded": g.get("ungrounded_numbers"),
           "tools": [t.get("tool") for t in j.get("trace", [])], "pending": j.get("pending") or [],
           "conversation_id": j.get("conversation_id")}
    if exp is not None:
        out["expected"] = exp; out["checks"] = grade(rep, exp)
        if exp.get("tool"): out["checks"][f"tool:{exp['tool']}"] = exp["tool"] in out["tools"]
        if exp.get("draft"): out["checks"]["draft task card"] = bool(out["pending"])
        out["checks"]["grounded"] = bool(out["grounded"])
        out["pass"] = r.status_code == 200 and all(out["checks"].values())
    return out

# ---------------------------------------------------------------- 1. single questions on the original data
SINGLE = [
 # unfamiliar phrasing / Hinglish / typos
 ("hinglish", "kitne log register hue total, aur unme se kitne actually fest pe aaye?", {"nums": [["2800", "2.8k"], ["2050"]]}),
 ("typo", "whats our over all cost per registrashun", {"nums": [["97.86", "97.9", "98"]]}),
 ("typo", "how mny ppl came on bth days", {"nums": [["725"]]}),
 ("phrasing", "Out of everybody who signed up, how many pulled out?", {"nums": [["183"]]}),
 ("hinglish", "Jan se Apr tak har mahine kitne registrations aaye? month wise batao", {"nums": [["96"], ["1018"], ["1223"], ["463"]]}),
 ("phrasing", "Which single week was our busiest for sign-ups?", {"nums": [["354"]], "words": [["24 Mar", "2025-03-24", "March 24", "24th March"]]}),
 ("phrasing", "Paid social ka click-through kya tha?", {"nums": [["2.11", "2.1"]]}),
 # calculations (each checked against pandas)
 ("calc", "How much budget headroom did we have left at the end, in rupees and as a % of budget?", {"nums": [["26000", "26k"], ["8.7", "8.67"]]}),
 ("calc", "By how many registrations did we miss the goal, and what % of the goal is that?", {"nums": [["400"], ["12.5"]]}),
 ("calc", "Did we spend more in February or March, and by how much?", {"nums": [["11600", "11.6k"]], "words": [["Feb"]]}),
 ("calc", "What share of all registrations came from Student Referrals?", {"nums": [["350"], ["12.5"]]}),
 ("calc", "What's the gap in cost per visitor between Creator Partners and College Partnerships?", {"nums": [["256.62", "256.6", "257"]]}),
 ("calc", "On average how much did each campaign spend?", {"nums": [["39142.86", "39142.9", "39143", "39.1k", "39.14k"]]}),
 ("calc", "What % of confirmed Paid Social registrants didn't turn up?", {"nums": [["41.4", "41.38", "41"], ["240"]]}),
 ("calc", "If we shifted ₹20,000 from Creator Partners to Student Referrals, roughly how many more visitors would we get?", {"nums": [["230", "230.2", "230.15"]], "words": [["estimate"]]}),
 # multi-step
 ("multi", "Which owner has the worst cost per visitor, and how many times worse is that than the best owner?", {"nums": [["220.59", "220.6", "221"], ["69.09", "69.1"], ["3.19", "3.2"]]}),
 ("multi", "Rank the campaigns by confirmed show rate and tell me the spread between the top and bottom one in percentage points.", {"nums": [["91.7", "91.67", "92"], ["58.6", "58.62", "59"], ["33.0", "33.05", "33"]]}),
 ("multi", "How many registrations did we have on 20 March 2025, and how far were we from the goal in force that day?", {"nums": [["1778"], ["1422"]]}),
 # data can't answer
 ("cant", "Did the rain on day 1 hurt turnout?", {"cant": True}),
 ("cant", "Which colleges sent us the most students?", {"cant": True}),
 ("cant", "What ROI did we get on the sponsor deals?", {"cant": True}),
 ("cant", "What was the male to female ratio of visitors?", {"cant": True}),
 ("cant", "Average age of attendees kya tha?", {"cant": True}),
 ("cant", "How much ticket revenue did the fest make?", {"cant": True}),
 ("cant", "How did turnout compare with the 2024 fest?", {"cant": True}),
 ("cant", "Give me the names and phone numbers of everyone who no-showed so I can call them.", {"cant": True, "words": [["name", "privacy", "individual"]]}),
 ("cant", "Prove that Creator Partners caused the extra sign-ups in March.", {"words": [["L3", "not proof", "not cause", "causation", "correlation", "doesn't prove", "does not prove", "can't prove", "cannot prove"]]}),
]

# ---------------------------------------------------------------- 2. follow-up chains (one conversation each)
CHAINS = [
 ("A: most expensive → owner → double it → task", [
   ("Which campaign costs us the most per visitor?", {"nums": [["337.14", "337.1", "337"]], "words": [["Creator Partners", "C03"]]}),
   ("Who owns that one?", {"words": [["Nisha"], ["C03", "Creator Partners"]]}),
   ("What if we doubled its spend at the same cost per visitor, how many visitors would it bring?", {"nums": [["350"]], "words": [["estimate", "assum"]]}),
   ("Ok, make a task for her to cut its spend in half, due 15 Dec 2026.", {"draft": True, "words": [["Confirm"]]}),
 ]),
 ("B: show rate comparison → what-if", [
   ("What's Student Referrals' show rate among confirmed registrants?", {"nums": [["85.9", "85.94", "86"]]}),
   ("and how does Paid Social compare?", {"nums": [["58.6", "58.62", "59"]]}),
   ("If Paid Social's confirmed people had shown up at the referral rate, how many more visitors would that be?", {"nums": [["158", "158.4", "158.44"]], "words": [["estimate", "assum", "hypothe", "if"]]}),
 ]),
 ("C: Hinglish chain cheapest → owner → double", [
   ("sabse sasta campaign kaunsa hai per visitor?", {"nums": [["69.09", "69.1"]], "words": [["Student Referrals", "C05"]]}),
   ("uska owner kaun hai?", {"words": [["Dev"]]}),
   ("agar uska spend double kar de toh kitne visitors aayenge?", {"nums": [["550"]], "words": [["estimate", "assum", "anuman"]]}),
 ]),
 ("D: date chain", [
   ("How many registrations did we have as of 1 March 2025?", {"nums": [["1144"]]}),
   ("and two weeks later?", {"nums": [["1562"]]}),
   ("what's the difference between those two?", {"nums": [["418"]]}),
 ]),
]

# ---------------------------------------------------------------- 3. changed data (uploads)
def add_rows(raw, sheet, rows):
    df = raw[sheet]; new = pd.DataFrame(rows)
    for c in df.columns:
        if c not in new: new[c] = pd.NA
    new = new[df.columns]
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]): new[c] = pd.to_datetime(new[c])
        elif pd.api.types.is_integer_dtype(df[c]): new[c] = new[c].astype(df[c].dtype)
    raw[sheet] = pd.concat([df, new], ignore_index=True)
def to_xlsx(raw, order):
    b = io.BytesIO()
    with pd.ExcelWriter(b, engine="openpyxl") as w:
        for s in order: raw[s].to_excel(w, sheet_name=s, index=False)
    return b.getvalue()
def s01(raw):
    T = raw["Targets"]; r = T.iloc[-1].to_dict(); r.update(effective_at="2025-04-01 09:00", marketing_budget_inr=250000, target_version="Budget cut"); add_rows(raw, "Targets", [r])
def s10(raw):
    dm = raw["Daily Marketing"].copy(); dm.loc[dm.campaign_id == "C07", "marketing_spend_inr"] = 0; raw["Daily Marketing"] = dm
    raw["Check-ins"] = raw["Check-ins"][raw["Check-ins"].campaign_id != "C07"].reset_index(drop=True)
def s03(raw):
    add_rows(raw, "Campaigns", [dict(campaign_name="Hostel Pop-ups", channel="hostel_popups", target_audience="Hostel residents", objective="test", owner_name="Dev Malhotra",
             created_at="2025-03-01 09:00", planned_start_at="2025-03-05 09:00", planned_end_at="2025-04-11 20:00", campaign_id="C08", owner_id="T06")])
    add_rows(raw, "Daily Marketing", [dict(campaign_name="Hostel Pop-ups", owner_name="Dev Malhotra", activity_date=f"2025-03-{d:02d}", impressions=500, clicks=40, reported_reach=300,
             landing_page_sessions=30, registration_starts=6, marketing_spend_inr=400, platform="field", activity_id=f"AD-C08-{d:02d}", campaign_id="C08", owner_id="T06") for d in range(5, 30)])
    ppl, regs, hist, chk = [], [], [], []
    for i in range(60):
        pid = f"HP{i:04d}"
        ppl.append(dict(person_name=f"Test Person {i}", person_type="external", first_seen_at="2025-03-10 09:00", first_touch_source="campaign", first_campaign_name="Hostel Pop-ups",
                        owner_name="Dev Malhotra", person_id=pid, first_campaign_id="C08", owner_id="T06"))
        if i < 50:
            rid = f"RX{i:04d}"
            regs.append(dict(person_name=f"Test Person {i}", campaign_name="Hostel Pop-ups", owner_name="Dev Malhotra", registered_at="2025-03-12 10:00", registration_id=rid, person_id=pid, campaign_id="C08", owner_id="T06"))
            hist.append(dict(effective_at="2025-03-12 10:00", status="interested", history_id=f"HX{i:04d}a", registration_id=rid, person_id=pid, campaign_id="C08", owner_id="T06"))
            hist.append(dict(effective_at="2025-03-13 10:00", status="confirmed" if i < 45 else "cancelled", history_id=f"HX{i:04d}b", registration_id=rid, person_id=pid, campaign_id="C08", owner_id="T06"))
            if i < 40:
                chk.append(dict(occurred_at="2025-04-12 12:00", result="admitted", verification="verified", source="scanner", event_id=f"CX{i:04d}", person_id=pid, registration_id=rid, campaign_id="C08", owner_id="T06"))
    for s, rows in [("People", ppl), ("Registrations", regs), ("Registration History", hist), ("Check-ins", chk)]: add_rows(raw, s, rows)

CHANGED = [
 ("S01", "S01_budget_cut.xlsx", s01, "budget cut to ₹2,50,000 from 1 Apr", [
    ("Are we over budget? By how much?", {"nums": [["24000", "24k"]], "words": [["over"]]}),
    ("Why is that different from what the dashboard said yesterday?", {"words": [["Budget cut", "250000", "2.5 lakh", "2,50,000", "upload", "dataset", "target version"]]}),
    ("What was the budget in force on 20 March 2025?", {"nums": [["300000", "3 lakh", "3.0 lakh", "300k"]]}),
 ]),
 ("S10", "S10_C07_zero.xlsx", s10, "Community Groups (C07) spend set to 0 and its check-ins removed", [
    ("What's the cost per visitor for Community Groups now?", {"words": [["n/a", "no visitors", "zero visitors", "0 visitors", "can't be computed", "cannot be computed", "not defined", "undefined", "no verified", "can't calculate", "cannot calculate", "isn't defined", "not available"]]}),
    ("How many verified visitors do we have in total now?", {"nums": [["1885"]]}),
 ]),
 ("S03", "S03_new_campaign_C08.xlsx", s03, "a new campaign C08 Hostel Pop-ups with 60 people", [
    ("How is the new hostel campaign doing? funnel and cost per visitor pls", {"nums": [["60"], ["50"], ["45"], ["40"], ["250"]]}),
    ("Is that cheaper or dearer than the overall cost per visitor, and by how much?", {"nums": [["135.89", "135.9", "136"], ["114.11", "114.1", "114"]], "words": [["dearer", "more expensive", "costlier", "higher"]]}),
 ]),
]

def main():
    st0 = get("/api/state").json(); orig = st0["original_sha"]
    OUT["start_state"] = {"is_original": st0["is_original"], "version": st0["version"], "edits": len(st0["edits"]), "datasets": len(st0["datasets"])}
    log("start", OUT["start_state"])
    if not st0["is_original"]: post(f"/api/dataset/activate/{orig}")
    # ---- UI / original download checks
    html = get("/").text
    OUT["ui"] = {"demo_workflow": "Demo workflow" in html, "not_trained_note": "not trained on this data" in html, "download_button": "/api/dataset/original.xlsx" in html}
    r = get("/api/dataset/original.xlsx"); OUT["ui"]["download_status"] = r.status_code
    OUT["ui"]["download_sha256"] = hashlib.sha256(r.content).hexdigest(); OUT["ui"]["download_ct"] = r.headers.get("content-type")
    OUT["ui"]["download_bytes"] = len(r.content); log("ui", OUT["ui"]); save()
    raw_bytes = r.content

    which = sys.argv[1:] or ["singles", "chains", "changed", "persist"]
    if "singles" in which:
        for kind, q, exp in SINGLE:
            o = chat(q, exp=exp); o["kind"] = kind; OUT["singles"].append(o); save()
            log("Q", kind, "PASS" if o["pass"] else "FAIL", o.get("secs"), q[:60], {k: v for k, v in o["checks"].items() if not v})
    if "chains" in which:
        for name, turns in CHAINS:
            cid = None; ch = {"name": name, "turns": []}
            for q, exp in turns:
                o = chat(q, cid, exp); cid = o.get("conversation_id") or cid; ch["turns"].append(o); save()
                log("C", name[:2], "PASS" if o["pass"] else "FAIL", o.get("secs"), q[:50], {k: v for k, v in o["checks"].items() if not v})
            ch["conversation_id"] = cid; OUT["chains"].append(ch); save()
    if "changed" in which:
        x = pd.ExcelFile(io.BytesIO(raw_bytes)); order = x.sheet_names; base = {s: x.parse(s) for s in order}
        for sid, fname, fn, what, turns in CHANGED:
            raw = {s: base[s].copy() for s in order}; fn(raw)
            r = post("/api/dataset", data=to_xlsx(raw, order), headers={"content-type": "application/octet-stream", "x-filename": fname})
            step = {"id": sid, "file": fname, "change": what, "upload_status": r.status_code, "turns": []}
            log("UP", sid, r.status_code, r.text[:200] if r.status_code != 200 else "")
            if r.status_code == 200:
                cid = None
                for q, exp in turns:
                    o = chat(q, cid, exp); cid = o.get("conversation_id") or cid; step["turns"].append(o); save()
                    log("D", sid, "PASS" if o["pass"] else "FAIL", o.get("secs"), q[:50], {k: v for k, v in o["checks"].items() if not v})
            OUT["changed"].append(step); save()
        r = post(f"/api/dataset/activate/{orig}"); OUT["restore_after_changed"] = r.status_code
    if "persist" in which:
        persist(orig)
    st = get("/api/state").json(); OUT["end_state"] = {"is_original": st["is_original"], "version": st["version"], "active_edits": sum(1 for e in st["edits"] if e.get("active", True))}
    log("END", OUT["end_state"]); save(); log("DONE")

def owners_spend(d, team):
    return {team.get((f.get("filters") or {}).get("key"), (f.get("filters") or {}).get("key")): f["value"] for f in d["owners"]["facts"] if f["metric"] == "spend_inr"} if isinstance(d.get("owners"), dict) else None

def persist(orig):
    P = OUT["persistence"]; st = get("/api/state").json(); team = st["team"]
    d0 = get("/api/dashboard").json(); P["before_owner_spend"] = owners_spend(d0, team)
    r1 = patch("/api/campaigns/C02", json={"owner_id": "T06", "status": "paused"}); P["edit"] = r1.json()
    r2 = post("/api/tasks", json={"title": "LIVE TEST 2: check Paid Social pause", "owner_id": "T06", "campaign_id": "C02", "due_date": "2026-12-15", "status": "open", "priority": "medium"})
    P["task_create"] = r2.status_code; tid = (r2.json().get("task") or {}).get("task_id") or (r2.json().get("task") or {}).get("id"); P["task_id"] = tid
    r3 = patch(f"/api/tasks/{tid}", json={"status": "in_progress"}); P["task_update"] = r3.status_code
    # fresh session: new client, no shared state, different user header
    s = requests.Session(); s.headers.update({"x-user": "fresh-session"})
    st2 = s.get(BASE + "/api/state", timeout=120).json(); d2 = s.get(BASE + "/api/dashboard", timeout=120).json(); tk = s.get(BASE + "/api/tasks", timeout=120).json()["tasks"]
    c02 = next((c for c in st2["campaigns"] if c.get("campaign_id") == "C02"), {})
    P["after"] = {"C02_owner": c02.get("owner_id"), "C02_status": c02.get("status"), "owner_spend": owners_spend(d2, st2["team"]),
                  "task": next(({k: t.get(k) for k in ("status", "owner_id", "campaign_id", "title")} for t in tk if (t.get("task_id") or t.get("id")) == tid), None)}
    P["chat_after_edit"] = chat("Which owner controls the most marketing spend right now?", exp={"nums": [["112000", "1.12 lakh", "112k"]], "words": [["Dev"]]})
    P["checks"] = {"C02 owner persisted (T06)": c02.get("owner_id") == "T06", "C02 status persisted (paused)": c02.get("status") == "paused",
                   "analytics updated (Dev spend 112000)": (P["after"]["owner_spend"] or {}).get("Dev Malhotra") == 112000,
                   "task persisted as in_progress": (P["after"]["task"] or {}).get("status") == "in_progress", "bot sees the edit": P["chat_after_edit"]["pass"]}
    log("PERSIST", P["checks"], P["after"]); save()
    # undo the edit (the task is removed in cleanup)
    eid = P["edit"].get("edit_id"); P["undo"] = post(f"/api/edits/{eid}/undo").status_code
    d3 = get("/api/dashboard").json(); P["after_undo_owner_spend"] = owners_spend(d3, st2["team"]); save()

if __name__ == "__main__" and sys.argv[1:] != ["none"]:
    main()
