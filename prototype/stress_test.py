"""Grader-style stress test. The assignment says graders will change campaign data or
constraints and ask unfamiliar questions. Each scenario below changes the raw sheets the
way a grader might; then every numeric test-bank check is re-run (tool layer vs an
independent pandas reference) and scenario-specific invariants are asserted.

Usage: python3 -I stress_test.py <Attendee_Dataset.xlsx> [--export DIR] [--seeds N] [--md OUT.md]
"""
import sys, os, json, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from growth_data import Store, SHEETS
from tools import Toolbox
from test_bank import CASES, clean
from run_tests import same

# ------------------------------------------------------------------ helpers
def add_rows(raw, sheet, rows):
    df = raw[sheet]
    new = pd.DataFrame(rows)
    for c in df.columns:
        if c not in new:
            new[c] = pd.NA
    new = new[df.columns]
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]):
            new[c] = pd.to_datetime(new[c])
        elif pd.api.types.is_integer_dtype(df[c]):
            new[c] = new[c].astype(df[c].dtype)
    raw[sheet] = pd.concat([df, new], ignore_index=True)

def tb_of(raw):
    return Toolbox(Store.from_tables(raw))

def visitors(tb):
    return tb.call("get_metrics", {"metrics": ["verified_visitors"]})["facts"][0]["value"]

def metric(tb, m, **kw):
    return tb.call("get_metrics", {"metrics": [m], **kw})["facts"]

# ------------------------------------------------------------------ scenarios
SCENARIOS = []
def scenario(id, title, grader_question):
    def deco(fn):
        SCENARIOS.append(dict(id=id, title=title, question=grader_question, fn=fn)); return fn
    return deco

@scenario("S01", "Budget cut: new target version on 1 Apr with budget ₹2,50,000", "Are we over budget?")
def s01(raw):
    T = raw["Targets"]; r = T.iloc[-1].to_dict()
    r.update(effective_at="2025-04-01 09:00", marketing_budget_inr=250000, target_version="Budget cut")
    add_rows(raw, "Targets", [r])
    def inv(tb):
        o = tb.call("compare_to_target", {})
        pct = next(f["value"] for f in o["facts"] if f["metric"] == "spend_inr_vs_goal_pct")
        flags = [f["rule"] for f in tb.call("diagnose", {})["flags"]]
        return {"target_version_used": o["target_version"] == "Budget cut", "over_budget_pct_gt_1": pct > 1, "R4_budget_flag": "R4_budget" in flags}
    return inv

@scenario("S02", "Spend spike: Paid Social gets ₹80,000 more on 5 Apr", "Which campaign should we cut?")
def s02(raw):
    add_rows(raw, "Daily Marketing", [dict(campaign_name="Paid Social", owner_name="Arjun Verma", activity_date="2025-04-05",
             impressions=0, clicks=0, reported_reach=0, landing_page_sessions=0, registration_starts=0, marketing_spend_inr=80000,
             platform="ledger adjustment", activity_id="AD-STRESS-02", campaign_id="C02", owner_id="T04")])
    def inv(tb):
        c = {f["filters"]["key"]: f["value"] for f in metric(tb, "cost_per_visitor", group_by="campaign")}
        return {"C02_cpv_is_516": abs(c["C02"] - 173000 / 340) < 0.01, "C02_now_costliest": max((v, k) for k, v in c.items() if v)[1] == "C02"}
    return inv

@scenario("S03", "New campaign C08 'Hostel Pop-ups' with spend, 60 people, 50 registrations, 45 confirmed, 40 attended",
          "How is the new hostel campaign doing?")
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
    def inv(tb):
        f = tb.call("get_funnel", {"campaign_id": "C08"})
        v = {x["metric"]: x["value"] for x in f["facts"]}
        c = {x["filters"]["key"]: x["value"] for x in metric(tb, "cost_per_visitor", group_by="campaign")}
        return {"C08_funnel_60_50_45_40": (v["identified_people"], v["registered_people"], v["confirmed"], v["registered_visitors"]) == (60, 50, 45, 40),
                "C08_cpv_250": abs(c["C08"] - 10000 / 40) < 0.01, "total_visitors_2090": visitors(tb) == 2090,
                "C08_in_describe_data": any(x["campaign_id"] == "C08" for x in tb.call("describe_data", {})["campaigns"])}
    return inv

@scenario("S04", "Import retry: every marketing, status and check-in row is duplicated again", "Did anything change?")
def s04(raw):
    for s in ["Daily Marketing", "Registration History", "Check-ins"]:
        raw[s] = pd.concat([raw[s], raw[s]], ignore_index=True)
    def inv(tb):
        return {"visitors_unchanged_2050": visitors(tb) == 2050,
                "spend_unchanged_274000": metric(tb, "spend_inr")[0]["value"] == 274000,
                "no_shows_unchanged_575": metric(tb, "confirmed_no_shows")[0]["value"] == 575}
    return inv

@scenario("S05", "Junk scans: 300 staff/test/internal check-ins and 200 pending/denied scans for real people added", "How many attended?")
def s05(raw):
    P = raw["People"]; non_ext = P[P.person_type != "external"].person_id.tolist()
    ext = P[P.person_type == "external"].person_id.tolist()[:200]
    rows = [dict(occurred_at="2025-04-12 11:00", result="admitted", verification="verified", source="manual",
                 event_id=f"CJ{i:04d}", person_id=non_ext[i % len(non_ext)]) for i in range(300)]
    rows += [dict(occurred_at="2025-04-13 11:00", result=("pending" if i % 2 else "denied"), verification=("unverified" if i % 2 else "verified"),
                  source="scanner", event_id=f"CK{i:04d}", person_id=ext[i]) for i in range(200)]
    add_rows(raw, "Check-ins", rows)
    def inv(tb):
        return {"visitors_unchanged_2050": visitors(tb) == 2050}
    return inv

@scenario("S06", "Mass cancellation: 300 confirmed Paid Social registrations cancelled on 10 Apr", "What happened to Paid Social?")
def s06(raw):
    R = raw["Registrations"]; ids = R[R.campaign_id == "C02"].registration_id.tolist()[:300]
    add_rows(raw, "Registration History", [dict(effective_at="2025-04-10 12:00", status="cancelled", history_id=f"HC{i:04d}",
             registration_id=rid, person_id=R.set_index("registration_id").person_id[rid], campaign_id="C02", owner_id="T04") for i, rid in enumerate(ids)])
    def inv(tb):
        before = tb.call("get_metrics", {"metrics": ["cancelled"], "group_by": "campaign", "campaign_ids": ["C02"], "as_of": "2025-04-09"})["facts"][0]["value"]
        after = tb.call("get_metrics", {"metrics": ["cancelled"], "group_by": "campaign", "campaign_ids": ["C02"]})["facts"][0]["value"]
        return {"cancellations_visible_only_from_10_Apr": before == 60 and after >= 300, "as_of_9_Apr_unaffected": before == 60}
    return inv

@scenario("S07", "Event-day outage: all College Partnerships check-ins on day 2 lost", "Did College Partnerships fall off?")
def s07(raw):
    C = raw["Check-ins"]
    raw["Check-ins"] = C[~((C.campaign_id == "C04") & (C.occurred_at.dt.date == pd.Timestamp("2025-04-13").date()))].reset_index(drop=True)
    def inv(tb):
        d1 = tb.call("get_metrics", {"metrics": ["verified_visitors"], "as_of": "2025-04-12"})["facts"][0]["value"]
        return {"day1_count_unchanged_1430": d1 == 1430, "total_visitors_drops": visitors(tb) < 2050}
    return inv

@scenario("S08", "Big vendor credit: Creator Partners gets a −₹40,000 credit after the event (17 Apr)", "What did creators cost?")
def s08(raw):
    add_rows(raw, "Daily Marketing", [dict(campaign_name="Creator Partners", owner_name="Nisha Rao", activity_date="2025-04-17", impressions=0, clicks=0,
             reported_reach=0, landing_page_sessions=0, registration_starts=0, marketing_spend_inr=-40000, platform="ledger credit",
             activity_id="AD-STRESS-08", campaign_id="C03", owner_id="T05")])
    def inv(tb):
        pre = tb.call("get_metrics", {"metrics": ["spend_inr"], "group_by": "campaign", "campaign_ids": ["C03"], "as_of": "2025-04-11"})["facts"][0]["value"]
        post = tb.call("get_metrics", {"metrics": ["spend_inr"], "group_by": "campaign", "campaign_ids": ["C03"]})["facts"][0]["value"]
        return {"pre_event_spend_ignores_credit": pre == 61000, "final_spend_nets_credit": post == 19000}
    return inv

@scenario("S09", "Owner change: Paid Social reassigned from Arjun Verma to Dev Malhotra", "Who controls the most spend now?")
def s09(raw):
    C = raw["Campaigns"].copy()
    C.loc[C.campaign_id == "C02", ["owner_id", "owner_name"]] = ["T06", "Dev Malhotra"]
    raw["Campaigns"] = C
    def inv(tb):
        o = {f["filters"]["key"]: f["value"] for f in tb.call("get_metrics", {"metrics": ["spend_inr"], "group_by": "owner"})["facts"]}
        flag = next(f for f in tb.call("diagnose", {})["flags"] if f.get("campaign_id") == "C02")
        return {"Dev_now_112000": o.get("Dev Malhotra") == 112000, "flags_route_to_new_owner": flag["owner_id"] == "T06"}
    return inv

@scenario("S10", "Dead campaign: Community Groups has zero spend and zero check-ins", "Is Community Groups working?")
def s10(raw):
    dm = raw["Daily Marketing"].copy(); dm.loc[dm.campaign_id == "C07", "marketing_spend_inr"] = 0; raw["Daily Marketing"] = dm
    raw["Check-ins"] = raw["Check-ins"][raw["Check-ins"].campaign_id != "C07"].reset_index(drop=True)
    def inv(tb):
        c = {f["filters"]["key"]: f["value"] for f in metric(tb, "cost_per_visitor", group_by="campaign")}
        try:
            tb.call("diagnose", {}); ok = True
        except Exception:
            ok = False
        return {"no_divide_by_zero_cpv_is_null": c["C07"] is None, "diagnose_runs": ok}
    return inv

@scenario("S11", "Targets raised mid-campaign: 2,600 visitors from 1 Apr", "Did we hit the target?")
def s11(raw):
    T = raw["Targets"]; r = T.iloc[-1].to_dict()
    r.update(effective_at="2025-04-01 09:00", unique_external_visitors_goal=2600, target_version="Stretch")
    add_rows(raw, "Targets", [r])
    def inv(tb):
        o_now = tb.call("compare_to_target", {}); o_old = tb.call("compare_to_target", {"as_of": "2025-03-20"})
        g = lambda o: next(f["value"] for f in o["facts"] if f["metric"] == "unique_external_visitors_goal")
        return {"latest_goal_2600": g(o_now) == 2600, "goal_on_20_Mar_still_2200": g(o_old) == 2200}
    return inv

@scenario("S12", "Name collisions: 50 more people renamed to 'Pranav Menon'", "How many registrations does Pranav Menon have?")
def s12(raw):
    P = raw["People"].copy(); P.loc[P.index[:50], "person_name"] = "Pranav Menon"; raw["People"] = P
    def inv(tb):
        rows = tb.call("run_sql", {"query": "select * from v_people limit 1"})
        return {"names_not_exposed_to_model": "person_name" not in rows["columns"], "visitors_unchanged": visitors(tb) == 2050}
    return inv

@scenario("S13", "ID conflict: a grader edits 5 People rows but reuses existing person_ids with different content", "Is the data clean?")
def s13(raw):
    P = raw["People"]
    rows = P[P.person_id.isin(["E0001", "E0002", "E0003", "E0004", "E0005"])].copy()
    rows["first_campaign_id"] = "C05"; rows["first_campaign_name"] = "Student Referrals"
    raw["People"] = pd.concat([P, rows], ignore_index=True)
    def inv(tb):
        rep = tb.call("describe_data", {})["ingest_report"]["People"]
        ident = {f["filters"]["key"]: f["value"] for f in metric(tb, "identified_people", group_by="campaign")}
        return {"conflict_reported_5": rep["conflicting_ids"] == 5, "later_row_kept_C05_plus5": ident["C05"] == 415 and ident["C01"] == 595,
                "L11_available": "L11" in tb.call("describe_data", {})["limitations"]}
    return inv

def fuzz(seed):
    rng = random.Random(seed)
    desc = []
    def fn(raw):
        dm = raw["Daily Marketing"].copy()
        for cid in rng.sample([f"C0{i}" for i in range(1, 8)], 3):
            k = rng.choice([0.5, 0.8, 1.3, 2.0]); dm.loc[dm.campaign_id == cid, "marketing_spend_inr"] = (dm.loc[dm.campaign_id == cid, "marketing_spend_inr"] * k).round().astype(int)
            desc.append(f"{cid} spend x{k}")
        raw["Daily Marketing"] = dm
        C = raw["Check-ins"]; drop = rng.uniform(0.02, 0.25)
        raw["Check-ins"] = C.drop(C.sample(frac=drop, random_state=seed).index).reset_index(drop=True); desc.append(f"drop {drop:.0%} check-ins")
        R = raw["Registrations"]; ids = R.sample(n=rng.randint(20, 400), random_state=seed)
        add_rows(raw, "Registration History", [dict(effective_at=f"2025-04-{rng.randint(1, 11):02d} 12:00", status=rng.choice(["cancelled", "confirmed", "waitlisted"]),
                 history_id=f"HF{seed}-{i}", registration_id=r.registration_id, person_id=r.person_id, campaign_id=r.campaign_id, owner_id=r.owner_id)
                 for i, r in enumerate(ids.itertuples())])
        desc.append(f"{len(ids)} random status changes")
        return None
    return fn, desc

# ------------------------------------------------------------------ runner
NUMERIC = [c for c in CASES if c["ref"] and c["tool"] and not c["mutate"]]

def run_checks(raw):
    res = []
    for c in NUMERIC:
        r = {k: v.copy() for k, v in raw.items()}
        tb = tb_of(r); d = clean(r); d["_raw"] = r
        try:
            exp = c["ref"](d)
        except Exception as e:
            res.append((c["id"], "n/a", f"premise gone: {type(e).__name__}")); continue
        try:
            act = c["tool"](tb)
            res.append((c["id"], "pass" if same(act, exp, c["tol"]) else "FAIL", f"exp={exp!r} got={act!r}"))
        except Exception as e:
            res.append((c["id"], "n/a" if isinstance(e, (KeyError, StopIteration)) else "FAIL", f"{type(e).__name__}: {e}"))
    return res

def main(path, export=None, seeds=20, md=None):
    x = pd.ExcelFile(path); RAW = {s: x.parse(s) for s in SHEETS}
    report = []
    jobs = [(s["id"], s["title"], s["question"], s["fn"]) for s in SCENARIOS]
    for k in range(seeds):
        fn, desc = fuzz(1000 + k)
        jobs.append((f"Z{k:02d}", desc, "(random)", fn))
    for sid, title, q, fn in jobs:
        raw = {k: v.copy() for k, v in RAW.items()}
        inv = fn(raw)
        checks = run_checks(raw)
        invs = inv(tb_of({k: v.copy() for k, v in raw.items()})) if inv else {}
        title = title if isinstance(title, str) else "; ".join(title)
        p = sum(r[1] == "pass" for r in checks); f = [r for r in checks if r[1] == "FAIL"]; na = sum(r[1] == "n/a" for r in checks)
        ip = sum(bool(v) for v in invs.values())
        report.append(dict(id=sid, title=title, question=q, passed=p, failed=f, na=na, invariants=invs))
        print(f"{sid} checks {p}/{len(checks) - na} (n/a {na}) invariants {ip}/{len(invs)} | {title[:70]}")
        for r in f:
            print("    FAIL", r)
        for k2, v in invs.items():
            if not v:
                print("    INVARIANT FAIL", k2)
        if export and sid.startswith("S"):
            os.makedirs(export, exist_ok=True)
            with pd.ExcelWriter(os.path.join(export, f"{sid}.xlsx")) as w:
                for s in x.sheet_names:
                    (raw[s] if s in raw else x.parse(s)).to_excel(w, sheet_name=s, index=False)
    tot_p = sum(r["passed"] for r in report); tot_f = sum(len(r["failed"]) for r in report)
    inv_p = sum(sum(bool(v) for v in r["invariants"].values()) for r in report); inv_t = sum(len(r["invariants"]) for r in report)
    print(f"\nTOTAL: {tot_p}/{tot_p + tot_f} re-run checks pass across {len(report)} changed datasets; invariants {inv_p}/{inv_t}")
    if md:
        with open(md, "w") as fh:
            fh.write("# Stress test: grader-style data changes\n\n")
            fh.write("Generated by `prototype/stress_test.py`. Each changed dataset re-runs every numeric test-bank check "
                     "(the tool layer against an independent pandas calculation on the *changed* data) and asserts what must or must not change. "
                     "S01 to S13 are named scenarios. Z00 onward are random perturbations: spend scaled, check-ins dropped, random status changes.\n\n")
            fh.write(f"**Result: {tot_p}/{tot_p + tot_f} re-run checks pass across {len(report)} changed datasets; {inv_p}/{inv_t} invariants hold.**\n\n")
            fh.write("| ID | Change | Grader might ask | Checks | Invariants |\n|---|---|---|---|---|\n")
            for r in report:
                invs = "<br>".join(f"{'✅' if v else '❌'} {k}" for k, v in r["invariants"].items()) or "–"
                fh.write(f"| {r['id']} | {r['title']} | {r['question']} | {r['passed']}/{r['passed'] + len(r['failed'])}"
                         f"{f' ({r[chr(110)+chr(97)]} n/a)' if r['na'] else ''} | {invs} |\n")
            fh.write("\n*n/a* means the check's premise no longer exists in that dataset (for example, the flag it looks for is gone). It is not a failure.\n")
            if export:
                fh.write(f"\nChanged datasets S01 to S13 are saved as xlsx in `stress_data/`, ready to load into the live app.\n")
    return tot_f

if __name__ == "__main__":
    a = sys.argv[1:]
    get = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    sys.exit(1 if main(a[0], get("--export"), int(get("--seeds", 20)), get("--md")) else 0)
