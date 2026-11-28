"""Live upload replay against the deployed Growth Center. Applies stress scenarios to the
original workbook (downloaded from the app), uploads each through POST /api/dataset (the same
path as the Upload button), checks the dashboard, tools and copilot, then restores the original."""
import io, json, sys, time
import pandas as pd, requests

import os
BASE = os.getenv("BASE", "https://campusfest-growth-center-silk.vercel.app")
H = {"x-user": "stress-replay"}
OUT = {"steps": []}

def log(*a):
    print(*a, flush=True)

def get(p, **kw):
    r = requests.get(BASE + p, headers=H, timeout=90, **kw); return r

def post(p, **kw):
    hd = dict(H); hd.update(kw.pop("headers", {}))
    return requests.post(BASE + p, headers=hd, timeout=120, **kw)

def tool(name, args):
    r = post(f"/api/tools/{name}", json=args); r.raise_for_status(); return r.json()

def facts(o, metric):
    return {(f.get("filters") or {}).get("key"): f["value"] for f in o.get("facts", []) if f["metric"] == metric}

def one(o, metric):
    return next((f["value"] for f in o.get("facts", []) if f["metric"] == metric), None)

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

# ---------------------------------------------------------------- scenarios (same as prototype/stress_test.py)
def s02(raw):
    add_rows(raw, "Daily Marketing", [dict(campaign_name="Paid Social", owner_name="Arjun Verma", activity_date="2025-04-05",
             impressions=0, clicks=0, reported_reach=0, landing_page_sessions=0, registration_starts=0, marketing_spend_inr=80000,
             platform="ledger adjustment", activity_id="AD-STRESS-02", campaign_id="C02", owner_id="T04")])

def s03(raw):
    add_rows(raw, "Campaigns", [dict(campaign_name="Hostel Pop-ups", channel="hostel_popups", target_audience="Hostel residents",
             objective="test", owner_name="Dev Malhotra", created_at="2025-03-01 09:00", planned_start_at="2025-03-05 09:00",
             planned_end_at="2025-04-11 20:00", campaign_id="C08", owner_id="T06")])
    add_rows(raw, "Daily Marketing", [dict(campaign_name="Hostel Pop-ups", owner_name="Dev Malhotra", activity_date=f"2025-03-{d:02d}",
             impressions=500, clicks=40, reported_reach=300, landing_page_sessions=30, registration_starts=6, marketing_spend_inr=400,
             platform="field", activity_id=f"AD-C08-{d:02d}", campaign_id="C08", owner_id="T06") for d in range(5, 30)])
    ppl, regs, hist, chk = [], [], [], []
    for i in range(60):
        pid = f"HP{i:04d}"
        ppl.append(dict(person_name=f"Stress Person {i}", person_type="external", first_seen_at="2025-03-10 09:00",
                        first_touch_source="campaign", first_campaign_name="Hostel Pop-ups", owner_name="Dev Malhotra",
                        person_id=pid, first_campaign_id="C08", owner_id="T06"))
        if i < 50:
            rid = f"RX{i:04d}"
            regs.append(dict(person_name=f"Stress Person {i}", campaign_name="Hostel Pop-ups", owner_name="Dev Malhotra",
                             registered_at="2025-03-12 10:00", registration_id=rid, person_id=pid, campaign_id="C08", owner_id="T06"))
            hist.append(dict(effective_at="2025-03-12 10:00", status="interested", history_id=f"HX{i:04d}a", registration_id=rid, person_id=pid, campaign_id="C08", owner_id="T06"))
            hist.append(dict(effective_at="2025-03-13 10:00", status="confirmed" if i < 45 else "cancelled", history_id=f"HX{i:04d}b",
                             registration_id=rid, person_id=pid, campaign_id="C08", owner_id="T06"))
            if i < 40:
                chk.append(dict(occurred_at="2025-04-12 12:00", result="admitted", verification="verified", source="scanner",
                                event_id=f"CX{i:04d}", person_id=pid, registration_id=rid, campaign_id="C08", owner_id="T06"))
    for s, rows in [("People", ppl), ("Registrations", regs), ("Registration History", hist), ("Check-ins", chk)]:
        add_rows(raw, s, rows)

def s09(raw):
    C = raw["Campaigns"].copy(); C.loc[C.campaign_id == "C02", ["owner_id", "owner_name"]] = ["T06", "Dev Malhotra"]; raw["Campaigns"] = C

def s11(raw):
    T = raw["Targets"]; r = T.iloc[-1].to_dict()
    r.update(effective_at="2025-04-01 09:00", unique_external_visitors_goal=2600, target_version="Stretch")
    add_rows(raw, "Targets", [r])

def s13(raw):
    P = raw["People"]; rows = P[P.person_id.isin(["E0001", "E0002", "E0003", "E0004", "E0005"])].copy()
    rows["first_campaign_id"] = "C05"; rows["first_campaign_name"] = "Student Referrals"
    raw["People"] = pd.concat([P, rows], ignore_index=True)

# ---------------------------------------------------------------- checks
def chk_s02(d):
    cpv = facts(d["campaigns"], "cost_per_visitor")
    top = max((v, k) for k, v in cpv.items() if v)[1]
    return {"C02 cost per visitor ≈ ₹508.82": (round(cpv.get("C02") or 0, 2), abs((cpv.get("C02") or 0) - 173000 / 340) < 0.01),
            "C02 is now the costliest": (top, top == "C02")}

def chk_s03(d):
    f = tool("get_funnel", {"campaign_id": "C08"})
    v = {x["metric"]: x["value"] for x in f["facts"]}
    tup = tuple(v.get(m) or v.get("campaign_" + m) for m in ("identified_people", "registered_people", "confirmed", "registered_visitors"))
    cpv = facts(d["campaigns"], "cost_per_visitor")
    tv = one(d["target"], "verified_visitors")
    return {"C08 funnel 60/50/45/40": (tup, tup == (60, 50, 45, 40)), "C08 cost per visitor ₹250": (cpv.get("C08"), abs((cpv.get("C08") or 0) - 250) < 0.01),
            "total verified visitors 2,090": (tv, tv == 2090)}

def chk_s09(d, st):
    sp = facts(d["owners"], "spend_inr"); team = st["team"]
    named = {team.get(k, k): v for k, v in sp.items()}
    fl = [f for f in d["diagnose"]["flags"] if f.get("campaign_id") == "C02"]
    return {"Dev Malhotra spend ₹1,12,000": (named.get("Dev Malhotra"), named.get("Dev Malhotra") == 112000),
            "C02 flags route to T06": ([f.get("owner_id") for f in fl], bool(fl) and all(f.get("owner_id") == "T06" for f in fl))}

def chk_s11(d):
    old = get("/api/dashboard", params={"as_of": "2025-03-20"}).json()
    g_now, g_old = one(d["target"], "unique_external_visitors_goal"), one(old["target"], "unique_external_visitors_goal")
    return {"visitor goal now 2,600": (g_now, g_now == 2600), "goal as of 20 Mar still 2,200": (g_old, g_old == 2200)}

def chk_s13(d, st):
    rep = st["ingest_report"]["People"]
    ident = facts(d["campaigns"], "identified_people")
    return {"People conflicting ids = 5": (rep.get("conflicting_ids"), rep.get("conflicting_ids") == 5),
            "later row kept (C05 415, C01 595)": ((ident.get("C05"), ident.get("C01")), ident.get("C05") == 415 and ident.get("C01") == 595)}

CHAT = {"S02": "Which campaign has the highest cost per visitor now, and what is it?",
        "S03": "How is the new Hostel Pop-ups campaign (C08) doing? Give its funnel and cost per visitor.",
        "S09": "Which owner controls the most marketing spend now?",
        "S11": "Did we hit the visitor target?"}

def chat(q):
    t0 = time.time(); r = post("/api/chat", json={"message": q})
    j = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"error": r.text[:300]}
    return {"q": q, "status": r.status_code, "secs": round(time.time() - t0, 1), "reply": j.get("reply") or j.get("error"),
            "grounded": (j.get("grounding") or {}).get("grounded"), "tools": [t.get("tool") for t in j.get("trace", [])]}

def main():
    st0 = get("/api/state").json()
    log("start: is_original", st0["is_original"], "dataset", st0["dataset"]["name"], "v", st0["version"])
    orig_sha = st0["original_sha"]
    if not st0["is_original"]:
        post(f"/api/dataset/activate/{orig_sha}")
    raw_bytes = get("/api/dataset/current.xlsx").content
    log("downloaded original", len(raw_bytes), "bytes")
    x = pd.ExcelFile(io.BytesIO(raw_bytes)); order = x.sheet_names
    base = {s: x.parse(s) for s in order}

    # ---- bad files first: must be rejected and leave the data unchanged
    import copy
    bad = {"not_excel.xlsx": b"hello, this is not a spreadsheet"}
    r1 = {s: base[s] for s in order if s != "Check-ins"}; bad["missing_sheet.xlsx"] = to_xlsx(r1, [s for s in order if s != "Check-ins"])
    r2 = {s: base[s].copy() for s in order}; r2["Daily Marketing"] = r2["Daily Marketing"].drop(columns=["marketing_spend_inr"]); bad["missing_column.xlsx"] = to_xlsx(r2, order)
    r3 = {s: base[s].copy() for s in order}; r3["Registrations"]["registered_at"] = r3["Registrations"]["registered_at"].astype(str); r3["Registrations"].loc[:20, "registered_at"] = "next tuesday"; bad["bad_dates.xlsx"] = to_xlsx(r3, order)
    for name, data in bad.items():
        r = post("/api/dataset", data=data, headers={"content-type": "application/octet-stream", "x-filename": name})
        st = get("/api/state").json()
        step = {"id": "BAD", "file": name, "status": r.status_code, "message": (r.json().get("error") if r.headers.get("content-type", "").startswith("application/json") else r.text[:200]),
                "data_unchanged": st["is_original"]}
        OUT["steps"].append(step); log(json.dumps(step, ensure_ascii=False))

    scen = [("S02", "S02_spend_spike.xlsx", s02, lambda d, st: chk_s02(d)), ("S03", "S03_new_campaign_C08.xlsx", s03, lambda d, st: chk_s03(d)),
            ("S09", "S09_owner_change.xlsx", s09, chk_s09), ("S11", "S11_targets_raised.xlsx", s11, lambda d, st: chk_s11(d)),
            ("S13", "S13_id_conflict.xlsx", s13, chk_s13)]
    for sid, fname, fn, check in scen:
        raw = {s: base[s].copy() for s in order}; fn(raw)
        data = to_xlsx(raw, order)
        t0 = time.time()
        r = post("/api/dataset", data=data, headers={"content-type": "application/octet-stream", "x-filename": fname})
        up = time.time() - t0
        step = {"id": sid, "file": fname, "bytes": len(data), "upload_status": r.status_code, "upload_secs": round(up, 1)}
        if r.status_code != 200:
            step["error"] = r.text[:400]; OUT["steps"].append(step); log(json.dumps(step, ensure_ascii=False)); continue
        st = get("/api/state").json(); d = get("/api/dashboard").json()
        step["active_name"] = st["dataset"]["name"]; step["is_original"] = st["is_original"]
        try:
            step["checks"] = check(d, st)
        except Exception as e:
            step["checks_error"] = f"{e.__class__.__name__}: {e}"
        if sid in CHAT:
            try: step["chat"] = chat(CHAT[sid])
            except Exception as e: step["chat"] = {"error": str(e)}
        OUT["steps"].append(step); log(json.dumps(step, ensure_ascii=False, default=str))

    # ---- restore
    r = post(f"/api/dataset/activate/{orig_sha}")
    st = get("/api/state").json(); d = get("/api/dashboard").json()
    T = d["target"]
    OUT["restore"] = {"status": r.status_code, "is_original": st["is_original"], "name": st["dataset"]["name"],
                      "identified": one(T, "identified_people"), "registered": one(T, "registered_people"),
                      "visitors": one(T, "verified_visitors"), "spend": one(T, "spend_inr"),
                      "visitor_goal": one(T, "unique_external_visitors_goal"),
                      "cpv": facts(d["campaigns"], "cost_per_visitor")}
    log("RESTORE", json.dumps(OUT["restore"], default=str))
    json.dump(OUT, open("results.json", "w"), indent=1, ensure_ascii=False, default=str)
    log("DONE")

if __name__ == "__main__":
    main()
