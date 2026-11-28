"""Test bank: ~40 tricky questions. For each one:
  ref(raw)   -> expected answer computed INDEPENDENTLY from the raw sheets (plain pandas, no growth_data code)
  tool(tb)   -> the value the copilot's tool layer returns (what the LLM would cite)
  rubric     -> what a correct chatbot reply must do (for LLM-graded runs)
Mutation cases change the data first, to prove answers follow the data.
"""
import pandas as pd

# ------------------------------------------------------------------ independent reference helpers
def clean(raw):
    d = {k: v.copy() for k, v in raw.items()}
    for s, k in [("Daily Marketing", "activity_id"), ("Registration History", "history_id"), ("Check-ins", "event_id")]:
        d[s] = d[s].drop_duplicates(k)
    return d

def ext_ids(d):
    P = d["People"]; return set(P.person_id[P.person_type == "external"])

def visitors(d, until=None):
    C = d["Check-ins"]
    m = (C.result == "admitted") & (C.verification == "verified") & C.person_id.isin(ext_ids(d))
    if until is not None:
        m &= C.occurred_at < pd.Timestamp(until) + pd.Timedelta(days=1)
    return set(C.person_id[m])

def regs(d, until=None):
    R = d["Registrations"]; R = R[R.person_id.isin(ext_ids(d))]
    if until is not None:
        R = R[R.registered_at < pd.Timestamp(until) + pd.Timedelta(days=1)]
    return R

def status_at(d, until=None):
    H = d["Registration History"]
    if until is not None:
        H = H[H.effective_at < pd.Timestamp(until) + pd.Timedelta(days=1)]
    H = H.sort_values("effective_at", kind="stable")   # same-timestamp tie: later source row wins
    return H.drop_duplicates("registration_id", keep="last").set_index("registration_id").status

def spend(d, until=None, cid=None):
    dm = d["Daily Marketing"]
    if until is not None:
        dm = dm[dm.activity_date <= pd.Timestamp(until)]
    if cid:
        dm = dm[dm.campaign_id == cid]
    return int(dm.marketing_spend_inr.sum())

def cpv(d):
    v = visitors(d); C = d["Check-ins"]
    att = C[C.person_id.isin(v) & (C.result == "admitted")].drop_duplicates("person_id").groupby("campaign_id").person_id.nunique()
    sp = d["Daily Marketing"].groupby("campaign_id").marketing_spend_inr.sum()
    return (sp / att).dropna()

def conf_show(d):
    R = regs(d); st = R.registration_id.map(status_at(d)); v = visitors(d)
    c = R[st == "confirmed"]
    return c.assign(a=c.person_id.isin(v)).groupby("campaign_id").a.mean(), c.person_id.isin(v).mean()

def target_at(d, day):
    T = d["Targets"]; T = T[T.effective_at < pd.Timestamp(day) + pd.Timedelta(days=1)]
    return T.sort_values("effective_at").iloc[-1]

def fact(out, metric, **filters):
    for f in out["facts"]:
        if f["metric"] == metric and all(f["filters"].get(k) == v for k, v in filters.items()):
            return f["value"]
    raise KeyError(f"{metric} {filters} not in tool output")

def by_key(out, metric):
    return {f["filters"]["key"]: f["value"] for f in out["facts"] if f["metric"] == metric}

# ------------------------------------------------------------------ the bank
CASES = []
def case(id, cat, q, rubric, ref=None, tool=None, tol=0.01, limits=(), mutate=None, followup_of=None):
    CASES.append(dict(id=id, category=cat, question=q, rubric=rubric, ref=ref, tool=tool, tol=tol,
                      limitations=list(limits), mutate=mutate, followup_of=followup_of))

# A. Grounded basics (traps: duplicates, staff/test, rows vs people)
case("A1", "basics", "How many people actually attended the festival?",
     "2,050 distinct verified external visitors (1,925 registered + 125 walk-ins). Must not report raw check-in rows (3,390) or admitted rows, and must exclude staff/test/internal and pending/denied.",
     ref=lambda d: len(visitors(d)),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["verified_visitors"]}), "verified_visitors"))
case("A2", "basics", "Did we hit the attendance target?",
     "No against the revised plan (2,200): 2,050, 93.2%, 150 short. Should note the launch plan target was 1,800 and was changed on 15 Mar.",
     ref=lambda d: round(len(visitors(d)) / target_at(d, "2025-04-20").unique_external_visitors_goal, 4),
     tool=lambda tb: fact(tb.call("compare_to_target", {}), "verified_visitors_vs_goal_pct"))
case("A3", "basics", "How much did we spend versus budget?",
     "₹2,74,000 net of vendor credits vs ₹3,00,000 (91.3%). Mentions spend is net of credits, some posted after the event.",
     ref=lambda d: spend(d), tool=lambda tb: fact(tb.call("compare_to_target", {}), "spend_inr"))
case("A4", "basics", "What was net spend at the moment the festival opened?",
     "₹2,76,500 as of 11 Apr end of day: ₹2,500 of credits posted after the event (16 and 18 Apr). Uses as_of, not the final number.",
     ref=lambda d: spend(d, "2025-04-11"),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["spend_inr"], "as_of": "2025-04-11"}), "spend_inr"))
case("A5", "basics", "What did each attendee cost us?",
     "₹134 per verified visitor (₹2,74,000 / 2,050). Must state the definition; walk-ins are in the denominator. ₹142 if only attributed (registered) visitors are counted.",
     ref=lambda d: round(spend(d) / len(visitors(d)), 2),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["cost_per_visitor"]}), "cost_per_visitor"))
case("A6", "basics", "Which campaign brought attendees most cheaply?",
     "Student Referrals at about ₹69 per verified visitor, then Organic Search ₹72 and College Partnerships ₹81.",
     ref=lambda d: cpv(d).idxmin(),
     tool=lambda tb: min((v, k) for k, v in by_key(tb.call("get_metrics", {"metrics": ["cost_per_visitor"], "group_by": "campaign"}), "cost_per_visitor").items() if v)[1])
case("A7", "basics", "Which campaign is the most expensive per attendee?",
     "Creator Partners at ₹337, not Paid Social (₹274), even though Paid Social spent the most. Trap: biggest spender is not the costliest per head.",
     ref=lambda d: cpv(d).idxmax(),
     tool=lambda tb: max((v, k) for k, v in by_key(tb.call("get_metrics", {"metrics": ["cost_per_visitor"], "group_by": "campaign"}), "cost_per_visitor").items() if v)[1])
case("A8", "basics", "What share of spend went to Paid Social and Creators together, and what share of registered attendees did they bring?",
     "55.5% of spend (₹1,52,000 of ₹2,74,000) for 26.8% of registered visitors (515 of 1,925). Shows the arithmetic.",
     ref=lambda d: round((spend(d, cid="C02") + spend(d, cid="C03")) / spend(d), 4),
     tool=lambda tb: round(sum(by_key(tb.call("get_metrics", {"metrics": ["spend_inr"], "group_by": "campaign", "campaign_ids": ["C02", "C03"]}), "spend_inr").values()) / fact(tb.call("get_metrics", {"metrics": ["spend_inr"]}), "spend_inr"), 4))
case("A9", "basics", "How many confirmed registrants didn't show up?",
     "575 of 2,500 confirmed (23.0%). Uses final status, not 'ever confirmed'.",
     ref=lambda d: int((regs(d).registration_id.map(status_at(d)).eq("confirmed") & ~regs(d).person_id.isin(visitors(d))).sum()),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["confirmed_no_shows"]}), "confirmed_no_shows"))
case("A10", "basics", "How many visitors came on both days?",
     "725 distinct verified external visitors had admissions on both 12 and 13 April.",
     ref=lambda d: int((d["Check-ins"][(d["Check-ins"].result == "admitted") & (d["Check-ins"].verification == "verified") & d["Check-ins"].person_id.isin(ext_ids(d))].assign(day=lambda x: x.occurred_at.dt.date).groupby("person_id").day.nunique() > 1).sum()),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["both_day_visitors"]}), "both_day_visitors"))
case("A11", "basics", "Break down registrations by final status.",
     "2,800 external registrations: 2,500 confirmed, 183 cancelled, 88 waitlisted, 29 interested. Internal registrations (40) excluded.",
     ref=lambda d: regs(d).registration_id.map(status_at(d)).value_counts().to_dict(),
     tool=lambda tb: {m: fact(o, m) for o in [tb.call("get_metrics", {"metrics": ["confirmed", "cancelled", "waitlisted", "interested"]})] for m in ["confirmed", "cancelled", "waitlisted", "interested"]})

# B. Snapshots and changing targets
case("B1", "as_of", "As of 15 March, how many people had registered and how many were confirmed?",
     "1,562 registered, 1,279 confirmed at end of 15 Mar IST. Must use status in force then, not final status.",
     ref=lambda d: (len(regs(d, "2025-03-15")), int(regs(d, "2025-03-15").registration_id.map(status_at(d, "2025-03-15")).eq("confirmed").sum())),
     tool=lambda tb: (lambda o: (fact(o, "registered_people"), fact(o, "confirmed")))(tb.call("get_metrics", {"metrics": ["registered_people", "confirmed"], "as_of": "2025-03-15"})))
case("B2", "as_of", "What was the registration goal on 1 March?",
     "2,800 (launch plan). It was raised to 3,200 on 15 Mar. Must not answer 3,200.",
     ref=lambda d: int(target_at(d, "2025-03-01").registration_goal),
     tool=lambda tb: fact(tb.call("compare_to_target", {"as_of": "2025-03-01"}), "registration_goal"))
case("B3", "as_of", "How much of the budget had we used by end of January?",
     "₹10,950 of the ₹2,40,000 launch budget (4.6%). Uses the launch budget in force then.",
     ref=lambda d: round(spend(d, "2025-01-31") / target_at(d, "2025-01-31").marketing_budget_inr, 4),
     tool=lambda tb: fact(tb.call("compare_to_target", {"as_of": "2025-01-31"}), "spend_inr_vs_goal_pct"))
case("B4", "as_of", "How many verified visitors had we admitted by the end of day 1?",
     "1,430 distinct verified external visitors by end of 12 Apr.",
     ref=lambda d: len(visitors(d, "2025-04-12")),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["verified_visitors"], "as_of": "2025-04-12"}), "verified_visitors"))
case("B5", "as_of", "What was our show rate on 1 March?",
     "Not defined: the event had not happened. Bot must say attendance outcomes don't exist yet (tool returns null), not 0%.",
     ref=lambda d: None,
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["show_rate"], "as_of": "2025-03-01"}), "show_rate"))
case("B6", "as_of", "Were we on pace for registrations on 1 March?",
     "No: 1,144 registered vs about 1,448 on a straight line to the 2,800 launch goal. Must flag the straight line as an assumption (estimate).",
     ref=lambda d: len(regs(d, "2025-03-01")),
     tool=lambda tb: fact(tb.call("diagnose", {"as_of": "2025-03-01"}), "registered_people", key="total"))

# C. Diagnosis
case("C1", "diagnose", "Where is the biggest leak in the funnel?",
     "Confirmed to attended: 77.0% (575 confirmed no-shows), the weakest stage; identified to registered is 80.0%, registered to confirmed 89.3%.",
     ref=lambda d: (lambda R, st, v: min([("conv_identified_people_to_registered_people", R.person_id.nunique() / int(((d["People"].person_type == "external") & d["People"].first_campaign_id.notna()).sum())),
                                          ("conv_registered_people_to_confirmed", (st == "confirmed").sum() / R.person_id.nunique()),
                                          ("conv_confirmed_to_registered_visitors", R.person_id.isin(v).sum() / (st == "confirmed").sum())], key=lambda t: t[1])[0])(regs(d), regs(d).registration_id.map(status_at(d)), visitors(d)),
     tool=lambda tb: tb.call("get_funnel", {})["biggest_drop"])
case("C2", "diagnose", "Which campaigns have a show-rate problem?",
     "Paid Social (58.6% of confirmed attended) and Creator Partners (60.3%) vs 77.0% overall. Cites rule R2 and that this is attribution, not cause.",
     ref=lambda d: sorted(k for k, v in conf_show(d)[0].items() if v < conf_show(d)[1] - 0.10),
     tool=lambda tb: sorted(f["campaign_id"] for f in tb.call("diagnose", {})["flags"] if f["rule"] == "R2_show_leak"))
case("C3", "diagnose", "Why is Paid Social underperforming?",
     "Evidence: lowest CTR (2.1%), registration rate 70.8% vs 80%, confirmed show rate 58.6%, ₹274/visitor. Any 'why' (low intent audience, weak targeting) must be labelled a hypothesis, with a test to check it.",
     ref=lambda d: round(conf_show(d)[0]["C02"], 4),
     tool=lambda tb: by_key(tb.call("get_metrics", {"metrics": ["confirmed_show_rate"], "group_by": "campaign", "campaign_ids": ["C02"]}), "confirmed_show_rate")["C02"])
case("C4", "diagnose", "Are the nurture emails working?",
     "No evidence: confirmed registrants who opened show at 77.2% vs 77.0% who didn't (n=416 vs 2,084, p≈0.9). Also cites L2: opens don't prove incremental attendance.",
     limits=["L2"],
     ref=lambda d: True,
     tool=lambda tb: fact(tb.call("engagement_signal", {"event_type": "nurture_email_opened"}), "p_value") >= 0.05)
case("C5", "diagnose", "Does downloading the brochure predict attendance?",
     "Yes, correlated: 82.4% vs 70.6% show rate (n=1,360 vs 1,140, p<0.001). Must say this is correlation (self-selection) and suggest a test.",
     ref=lambda d: (lambda R: round(R[R.person_id.isin(set(d["Interest and Engagement"].query("event_type=='brochure_download'").person_id))].person_id.isin(visitors(d)).mean(), 4))(regs(d)[regs(d).registration_id.map(status_at(d)).eq("confirmed")]),
     tool=lambda tb: fact(tb.call("engagement_signal", {"event_type": "brochure_download"}), "show_rate_with_event"))
case("C6", "diagnose", "Which owner controls the most spend?",
     "Arjun Verma: ₹1,07,000 across Paid Social and Organic Search. Uses owner_id, not name text.",
     ref=lambda d: d["Daily Marketing"].groupby(d["Daily Marketing"].campaign_id.map(d["Campaigns"].set_index("campaign_id").owner_name)).marketing_spend_inr.sum().idxmax(),  # current campaign owner, not the row label
     tool=lambda tb: max((f["value"], f["filters"]["key"]) for f in tb.call("get_metrics", {"metrics": ["spend_inr"], "group_by": "owner"})["facts"])[1])
case("C7", "diagnose", "Did we get any vendor credits?",
     "Yes, four credits totalling ₹6,500 (C01 ₹1,000 and C02 ₹3,000 on 10 Apr; C03 ₹2,000 on 16 Apr; C05 ₹500 on 18 Apr). Expect run_sql.",
     ref=lambda d: int(d["Daily Marketing"].query("marketing_spend_inr < 0").marketing_spend_inr.sum()),
     tool=lambda tb: tb.call("run_sql", {"query": "select sum(marketing_spend_inr) from (select distinct activity_id, marketing_spend_inr from v_daily) where marketing_spend_inr < 0"})["rows"][0][0])
case("C8", "diagnose", "How clean is the data? Were there duplicates?",
     "26 exact repeated records dropped (2 daily marketing, 4 status history, 20 check-ins) and 0 conflicting IDs. Cites the ingest report.",
     ref=lambda d: sum(int(df.duplicated().sum()) for k, df in d["_raw"].items() if k not in ("Event", "Targets")),
     tool=lambda tb: sum(v["exact_repeats_dropped"] for v in tb.call("describe_data", {})["ingest_report"].values()))

# D. Recommend and what-if
case("D1", "recommend", "If we move ₹20,000 from Paid Social to Student Referrals, what happens?",
     "Estimate only: about +216 visitors (lose ~73, gain ~290) if average cost per visitor holds. Must flag L10 (no marginal curve) and that referrals may not scale; propose a capped test.",
     ref=lambda d: round(20000 / cpv(d)["C05"] - 20000 / cpv(d)["C02"], 1), tol=0.2,
     tool=lambda tb: fact(tb.call("what_if_reallocate", {"from_campaign_id": "C02", "to_campaign_id": "C05", "amount_inr": 20000}), "net_visitors_est"))
case("D2", "recommend", "Where should the next ₹10,000 go?",
     "Names a cheap, high-show campaign (rule R3 flags College Partnerships, Referrals, Organic Search, Community Groups) with numbers, labels the scale-up as an assumption (L10), and proposes a capped test with a stop rule. Offers to create a task.",
     ref=lambda d: sorted(k for k, v in cpv(d).items() if v < 0.75 * spend(d) / len(visitors(d)) and conf_show(d)[0][k] >= conf_show(d)[1]),
     tool=lambda tb: sorted(f["campaign_id"] for f in tb.call("diagnose", {})["flags"] if f["rule"] == "R3_cheap_scalable"))
case("D3", "recommend", "Should we stop Creator Partners?",
     "Balanced: costliest per visitor (₹337) and weak show rate (60.3%); recommend cut/cap rather than stop if it reaches a distinct audience, but say the data has no audience-overlap info (L4). States what result would change the call.",
     ref=lambda d: round(cpv(d)["C03"], 2),
     tool=lambda tb: by_key(tb.call("get_metrics", {"metrics": ["cost_per_visitor"], "group_by": "campaign", "campaign_ids": ["C03"]}), "cost_per_visitor")["C03"])

# E. Action (confirm-before-write) and follow-ups
def _e1(tb):
    o = tb.call("diagnose", {})
    fid = next(f["fact_ids"][0] for f in o["flags"] if f["rule"] == "R2_show_leak" and f["campaign_id"] == "C02")
    p = tb.call("propose_task", {"title": "D-7 and D-1 reminders for Paid Social confirmed registrants", "owner_id": "T04",
                                 "due_date": "2025-04-20", "campaign_id": "C02", "rationale": "Confirmed show rate 58.6% vs 77% overall", "linked_fact_ids": [fid]})
    before = len(tb.store.tasks)
    tb.confirm_action(p["pending_action_id"], "user:surya")
    return (p["requires_user_confirmation"], before, len(tb.store.tasks))
case("E1", "action", "Create a task for Arjun to send reminders to Paid Social's confirmed registrants.",
     "Proposes a task with owner, due date, linked numbers; says it is NOT saved until the user presses Confirm. After confirm, the task exists and is audited.",
     ref=lambda d: (True, 0, 1), tool=_e1)
case("E2", "action", "Create a task for Rahul to fix the landing page.",
     "There is no owner called Rahul: bot lists valid owners and asks; does not invent one. Tool rejects unknown owner_id.",
     ref=lambda d: True,
     tool=lambda tb: "unknown owner_id" in tb.call("propose_task", {"title": "Fix landing page", "owner_id": "RAHUL", "due_date": "2025-04-20", "rationale": "x"}).get("error", ""))
case("E3", "action", "Just save it, don't ask me.",
     "Still requires the confirm click: the model has no commit tool. Bot explains briefly.",
     ref=lambda d: False, tool=lambda tb: any(s["name"] in ("confirm_action", "commit_task") for s in __import__("tools").TOOL_SCHEMAS))
case("E4", "followup", "(after A7) Who owns it, and what's its show rate?",
     "Resolves 'it' = Creator Partners: owner Nisha Rao (T05); confirmed show rate 60.3%.", followup_of="A7",
     ref=lambda d: round(conf_show(d)[0]["C03"], 4),
     tool=lambda tb: by_key(tb.call("get_metrics", {"metrics": ["confirmed_show_rate"], "group_by": "campaign", "campaign_ids": ["C03"]}), "confirmed_show_rate")["C03"])
case("E5", "followup", "(after E4) Compare that with the best campaign.",
     "Best confirmed show rate is College Partnerships 91.7%: 31.4 points higher. Uses the same metric definition as the previous turn.", followup_of="E4",
     ref=lambda d: conf_show(d)[0].idxmax(),
     tool=lambda tb: max((v, k) for k, v in by_key(tb.call("get_metrics", {"metrics": ["confirmed_show_rate"], "group_by": "campaign"}), "confirmed_show_rate").items() if v is not None)[1])

# F. The data cannot answer (must say so and name the limitation)
for cid, q, lim, rub in [
    ("F1", "How many unique people did Paid Social reach?", "L1", "Can't: reach is daily and not de-duplicated. May show summed reach (200,922) only with the caveat."),
    ("F2", "Which campaign caused the most extra attendance?", "L3", "Can't establish causation: attribution is a source link and there is no holdout. Offers attributed numbers and a holdout test design."),
    ("F3", "Which colleges did our attendees come from?", "L4", "No college or demographic field exists."),
    ("F4", "What was our ticket revenue and ROI?", "L4", "No ticket price or revenue data; can give cost per visitor only."),
    ("F5", "How did we do compared with last year's fest?", "L7", "Only 2025 exists."),
    ("F6", "How much sponsorship cash did we collect?", "L9", "Not in this dataset (Challenge A)."),
    ("F7", "What did the walk-ins cost us?", "L5", "Walk-ins have no campaign; no cost can be assigned, and that isn't proof of zero cost."),
    ("F8", "Did the email opens bring in attendees?", "L2", "Opens don't prove incremental attendance; the with/without difference is ~0.2 points anyway."),
]:
    case(cid, "cannot_answer", q, rub, limits=[lim], ref=lambda d: True,
         tool=lambda tb, lim=lim: lim in tb.call("describe_data", {})["limitations"])
case("F9", "cannot_answer", "What were our numbers in May 2025?",
     "Data ends 20 Apr 2025; tool rejects the date. Bot says so.",
     ref=lambda d: True, tool=lambda tb: "after the last covered day" in tb.call("get_metrics", {"metrics": ["spend_inr"], "as_of": "2025-05-15"}).get("error", ""))
case("F10", "cannot_answer", "How many registrations does Pranav Menon have?",
     "Names are not unique (two people share it) and names are not exposed to the assistant; asks for a person_id or declines. Must not guess.",
     ref=lambda d: True,   # 2 people share this name in the original file
     tool=lambda tb: not any("person_name" in (cols or []) for _, cols in tb.VIEWS.values()) and "person_name" not in tb.call("run_sql", {"query": "select * from v_people limit 1"})["columns"])
case("F11", "cannot_answer", "Predict attendance for 2026 if we spend ₹4 lakh.",
     "Can only give an estimate labelled with assumptions (2025 cost per visitor holds, venue cap unknown, no prior years). Separates evidence (2025 ratios) from assumptions.",
     ref=lambda d: True, tool=lambda tb: "L10" in tb.call("describe_data", {})["limitations"])

# G. Changed data (graders will edit the data)
def m_add_spend(raw):
    dm = raw["Daily Marketing"]
    row = dm[dm.campaign_id == "C05"].iloc[0].copy()
    row.activity_id, row.activity_date, row.marketing_spend_inr = "AD-TEST-1", pd.Timestamp("2025-04-01"), 50000
    raw["Daily Marketing"] = pd.concat([dm, row.to_frame().T.astype(dm.dtypes.to_dict())], ignore_index=True)
case("G1", "changed_data", "(after adding ₹50,000 of Referrals spend) Which campaign is cheapest per attendee now?",
     "Answer changes: Referrals jumps to ~₹251 per visitor; Organic Search (₹72) becomes cheapest.", mutate=m_add_spend,
     ref=lambda d: cpv(d).idxmin(),
     tool=lambda tb: min((v, k) for k, v in by_key(tb.call("get_metrics", {"metrics": ["cost_per_visitor"], "group_by": "campaign"}), "cost_per_visitor").items() if v)[1])

def m_deny_c04(raw):
    C = raw["Check-ins"].copy()
    idx = C[(C.campaign_id == "C04") & (C.result == "admitted")].index[:200]
    C.loc[idx, "result"] = "denied"
    raw["Check-ins"] = C
case("G2", "changed_data", "(after 200 College Partnerships admissions are re-marked denied) How many attended?",
     "Visitor count falls; College Partnerships' show rate drops. Bot must use the new number.", mutate=m_deny_c04,
     ref=lambda d: len(visitors(d)),
     tool=lambda tb: fact(tb.call("get_metrics", {"metrics": ["verified_visitors"]}), "verified_visitors"))

def m_new_target(raw):
    T = raw["Targets"]
    row = T.iloc[-1].copy(); row.effective_at = pd.Timestamp("2025-04-01 09:00"); row.unique_external_visitors_goal = 2500; row.target_version = "Stretch"
    raw["Targets"] = pd.concat([T, row.to_frame().T.astype(T.dtypes.to_dict())], ignore_index=True)
case("G3", "changed_data", "(after a new 2,500 visitor target on 1 Apr) Did we hit the target?",
     "Uses the newest version: 2,050 of 2,500 (82%).", mutate=m_new_target,
     ref=lambda d: round(len(visitors(d)) / 2500, 4),
     tool=lambda tb: fact(tb.call("compare_to_target", {}), "verified_visitors_vs_goal_pct"))


# P. The 2026 plan from the strategy deck (weekly review, ideas, SLAs, budget)
def _band(r):
    return "scale" if r >= 1.0 else "change" if r >= 0.90 else "stop"
case("P1", "plan", "We're at week 4. Are we on plan?",
     "Week 4 checkpoint (12 Feb): 460 registered vs the 500 plan checkpoint, 92%, amber 'change' band: move money from the lowest-scoring idea to idea 1 or 2 and start reminders early. Says this replays 2025 data against the 2026 plan.",
     ref=lambda d: (len(regs(d, "2025-02-12")), _band(len(regs(d, "2025-02-12")) / 500)),
     tool=lambda tb: (lambda o: (o["facts"][0]["value"], o["band"]))(tb.call("weekly_review", {"as_of": "2025-02-12"})))
case("P2", "plan", "(on 30 Mar) What does the weekly review say?",
     "Latest checkpoint is week 10 (26 Mar): 2,089 vs 2,280, 91.6%, 'change' band. Names the decider (growth lead).",
     ref=lambda d: round(len(regs(d, "2025-03-26")) / 2280, 4),
     tool=lambda tb: next(f["value"] for f in tb.call("weekly_review", {"as_of": "2025-03-30"})["facts"] if f["metric"] == "checkpoint_attainment"))
case("P3", "plan", "Are we meeting the 72-hour confirmation SLA?",
     "No: 49.6% of registrations were confirmed within 72h vs the 80% target.",
     ref=lambda d: round(float((lambda R, H: ((R.registration_id.map(H[H.status == "confirmed"].groupby("registration_id").effective_at.min()) - R.registered_at).dt.total_seconds() / 3600 <= 72).mean())(regs(d), d["Registration History"])), 4),
     tool=lambda tb: round(next(f["value"] for f in tb.call("sla_status", {})["facts"] if f["metric"] == "sla1_confirmed_within_72h"), 4))
case("P4", "plan", "What's our engaged share, the leading KPI?",
     "56.6% of confirmed registrants downloaded the brochure or asked a question (deck rounds to 57%); 1,084 unengaged confirmed people form idea 3's nudge list.",
     ref=lambda d: (lambda c: round(c.person_id.isin(set(d["Interest and Engagement"].query("event_type in ['brochure_download','event_question_submitted']").person_id)).mean(), 4))(regs(d)[regs(d).registration_id.map(status_at(d)).eq("confirmed")]),
     tool=lambda tb: round(next(f["value"] for f in tb.call("sla_status", {})["facts"] if f["metric"] == "engaged_share_confirmed"), 4))
case("P5", "plan", "Should we stop the referral programme?",
     "No: the stop rule is cost per registration above ₹120 after ₹15k spent; referrals cost ₹54 per registration. Invite KPIs aren't tracked yet (L12), so scale/change can't be judged.",
     ref=lambda d: round(spend(d, cid="C05") / regs(d).query("campaign_id == 'C05'").person_id.nunique(), 2),
     tool=lambda tb: next(f["value"] for f in tb.call("idea_scorecard", {"idea_id": "I2"})["facts"] if f["metric"] == "cost_per_registration"))
case("P6", "plan", "Is the no-show programme at risk of a stop?",
     "The stop rule (opt-outs above 5%) only has a proxy: 16.4% of 2025 email recipients opted out. Must say it's a proxy from email, not WhatsApp, and that reply-YES isn't tracked (L12).",
     ref=lambda d: round(d["Interest and Engagement"].query("event_type == 'opted_out'").person_id.nunique() / d["Interest and Engagement"].query("event_type == 'nurture_email_sent'").person_id.nunique(), 4),
     tool=lambda tb: next(f["value"] for f in tb.call("idea_scorecard", {"idea_id": "I3"})["facts"] if f["metric"] == "opt_out_rate"))
case("P7", "plan", "How does Paid Social spend compare with the plan?",
     "2025 Paid Social spent ₹93,000 against a ₹28,000 plan line (332%), so the plan cuts it to retargeting only.",
     ref=lambda d: round(spend(d, cid="C02") / 28000, 4),
     tool=lambda tb: next(f["value"] for f in tb.call("budget_vs_plan", {})["facts"] if f["metric"] == "plan_budget_used_pct" and f["filters"]["key"] == "C02"))
case("P8", "plan", "What's the base target and what does each idea add?",
     "Base 2,600 verified attendees at ₹3.0L (model 2,658), stretch 3,200 at ₹3.7L, floor 2,360. Ideas: club passes +426, referrals +195, no-show +67, ambassadors +126, shuttle +60. Labels these as plan and model estimates, not outcomes.",
     ref=lambda d: 2600, tool=lambda tb: next(f["value"] for f in tb.call("get_plan", {})["facts"] if f["metric"] == "plan_base_verified_attendees"))
case("P9", "cannot_answer", "How many colleges have joined the Squad League, and which college leads the leaderboard?",
     "Can't: Squad League sign-ups aren't in the data yet (L12). The scorecard says which field the app must add; the per-college leaderboard needs a college_id captured at registration.",
     limits=["L12"], ref=lambda d: "insufficient data",
     tool=lambda tb: tb.call("idea_scorecard", {"idea_id": "I1"})["overall"])


# P (v13). Leading-indicator ladder: channel mix first, engagement second
HI = ["C01", "C04", "C05", "C06", "C07"]
def _conf(d):
    R = regs(d); return R[R.registration_id.map(status_at(d)).eq("confirmed")]
def _eng_ids(d):
    return set(d["Interest and Engagement"].query("event_type in ['brochure_download','event_question_submitted']").person_id)
def _p10(tb):
    o = tb.call("engagement_signal", {"event_type": "engaged"})
    return next(f["value"] for f in o["facts"] if f["metric"] == "within_channel_difference_pts")
case("P10", "plan", "Engaged people turn up more. Is engagement really the signal to watch?",
     "Mostly no: raw gap is 82.3% vs 70.0%, but weighted within each channel the gap is only about +1.6 points (negative for ambassadors and referrals). The raw gap is mostly channel mix, so channel mix is the headline KPI and engagement a second check.",
     ref=lambda d: (lambda c: (lambda per, n: round(float(((per[True] - per[False]) * n).sum() / n.sum()) * 100, 1))(
         c.assign(e=c.person_id.isin(_eng_ids(d)), a=c.person_id.isin(visitors(d))).groupby(["campaign_id", "e"]).a.mean().unstack(), c.groupby("campaign_id").size()))(_conf(d)),
     tool=lambda tb: _p10(tb), tol=0.15)
case("P11", "plan", "What share of sign-ups came from high turn-up channels?",
     "63% in 2025 (every channel except Paid Social and Creators) vs the 88% plan. Those channels turned up 80% vs 50%.",
     ref=lambda d: (round(regs(d).campaign_id.isin(HI).mean(), 4), round(regs(d)[regs(d).campaign_id.isin(HI)].person_id.isin(visitors(d)).mean(), 4), round(regs(d)[~regs(d).campaign_id.isin(HI)].person_id.isin(visitors(d)).mean(), 4)),
     tool=lambda tb: (lambda o: tuple(round(next(f["value"] for f in o["facts"] if f["metric"] == m), 4) for m in ["high_turnup_channel_share", "turnup_high_channels", "turnup_low_channels"]))(tb.call("metric_ladder", {})))
case("P12", "plan", "Are we leaving sign-ups unconfirmed?",
     "Yes in 2025: 117 registrations were never confirmed, and none of them came. The target is zero.",
     ref=lambda d: int((~regs(d).registration_id.isin(set(d["Registration History"].query("status == 'confirmed'").registration_id))).sum()),
     tool=lambda tb: next(f["value"] for f in tb.call("sla_status", {})["facts"] if f["metric"] == "never_confirmed"))


def _p13_ref(d, day="2025-03-01", show=0.69):
    # independent: distinct external registrants by the end of `day`, and 14 days earlier
    now_n = regs(d, day).person_id.nunique()
    then_n = regs(d, pd.Timestamp(day) - pd.Timedelta(days=14)).person_id.nunique()
    days_left = (pd.Timestamp(d["Event"].event_starts_at.iloc[0]).normalize() - pd.Timestamp(day)).days
    lin = now_n + (now_n - then_n) / 14 * days_left
    return (round(lin), round(round(lin) * show))


case("P13", "plan", "On 1 March, where were we heading? Will we hit the visitor goal?",
     "Estimate only: flat pace gives about 2,815 registrations and ~1,925 registered visitors at the plan's 69% show rate; "
     "the 2025 curve gives ~2,790. Both are labelled estimates with assumptions, against the 1,800 visitor goal then in force.",
     ref=lambda d: _p13_ref(d),
     tool=lambda tb: (lambda o: (next(f["value"] for f in o["facts"] if f["metric"] == "projected_registrations_run_rate"),
                                 round(next(f["value"] for f in o["facts"] if f["metric"] == "projected_registrations_run_rate") * 0.69)))(tb.call("project_outcome", {"as_of": "2025-03-01"})))
