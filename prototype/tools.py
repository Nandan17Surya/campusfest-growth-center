"""LLM-facing tool layer. Each tool returns JSON with `facts` (citable numbers),
`caveats` (limitation ids) and, for writes, a *pending* action that only the user
can confirm. The model is given TOOL_SCHEMAS; it never gets a commit tool.
"""
from __future__ import annotations
import math, re, sqlite3, uuid
from datetime import datetime, timedelta, date
import pandas as pd
from growth_data import Store, Snapshot, Fact, METRICS, LIMITATIONS, UNATTRIBUTED
from plan import PLAN, UNTRACKED

BASE_METRICS = [m for m in METRICS]

# ------------------------------------------------------------------ schemas
def _obj(props, required=()):
    return {"type": "object", "properties": props, "required": list(required), "additionalProperties": False}

AS_OF = {"type": "string", "description": "YYYY-MM-DD, end of that day IST. Omit for the latest data."}
TOOL_SCHEMAS = [
    {"name": "describe_data", "description": "Metric definitions, tables, date range, target versions, ingest report and the list of things the data CANNOT answer (limitations L1..). Call this when unsure whether a question is answerable.",
     "input_schema": _obj({})},
    {"name": "get_metrics", "description": "Deterministic metrics. group_by: total | campaign | channel | owner. Returns one fact per metric per group, with definitions.",
     "input_schema": _obj({"metrics": {"type": "array", "items": {"type": "string", "enum": BASE_METRICS}},
                           "group_by": {"type": "string", "enum": ["total", "campaign", "channel", "owner"]},
                           "campaign_ids": {"type": "array", "items": {"type": "string"}},
                           "as_of": AS_OF}, ["metrics"])},
    {"name": "get_funnel", "description": "Full funnel identified -> registered -> confirmed -> verified visitor, with stage conversion and the biggest drop.",
     "input_schema": _obj({"campaign_id": {"type": "string"}, "as_of": AS_OF})},
    {"name": "compare_to_target", "description": "Actuals vs the target version in force at as_of (identified, registrations, visitors, budget), with gap and % attained.",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "get_trend", "description": "Weekly series (weeks start Monday) for registered_people, identified_people or spend_inr.",
     "input_schema": _obj({"metric": {"type": "string", "enum": ["registered_people", "identified_people", "spend_inr"]}, "as_of": AS_OF}, ["metric"])},
    {"name": "diagnose", "description": "Rule-based flags (cost, show-rate leaks, budget, pacing). Each flag cites facts and suggests an action and owner. Rules and thresholds are returned too.",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "engagement_signal", "description": "Show rate of confirmed registrants with vs without an engagement event ('engaged' = brochure OR question), with sample sizes, a two-proportion z-test, and a within-channel check that separates a real gap from channel mix. Correlation only.",
     "input_schema": _obj({"event_type": {"type": "string", "enum": ["engaged", "brochure_download", "event_question_submitted", "nurture_email_opened", "nurture_email_clicked", "opted_out", "page_visit", "registration_start"]}}, ["event_type"])},
    {"name": "what_if_reallocate", "description": "ESTIMATE of moving budget between campaigns using average cost per visitor. Output is labelled as an estimate with its assumptions.",
     "input_schema": _obj({"from_campaign_id": {"type": "string"}, "to_campaign_id": {"type": "string"}, "amount_inr": {"type": "integer", "minimum": 1}}, ["from_campaign_id", "to_campaign_id", "amount_inr"])},
    {"name": "get_plan", "description": "The 2026 plan from the strategy deck: North Star, base/stretch/floor targets, budget split, five ranked ideas with owners and scale/change/stop rules, weekly-review checkpoints, SLAs. All values are PLAN (not outcomes).",
     "input_schema": _obj({})},
    {"name": "weekly_review", "description": "Monday review: registrations vs the plan's checkpoint for the latest review week at as_of, the band (scale/change/stop) and the action the deck prescribes.",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "idea_scorecard", "description": "For one of the five plan ideas (I1..I5): each scale/change/stop rule, the KPI value from data if it is tracked, and the verdict. Untracked KPIs are reported as missing, with the field needed.",
     "input_schema": _obj({"idea_id": {"type": "string", "enum": ["I1", "I2", "I3", "I4", "I5"]}, "as_of": AS_OF}, ["idea_id"])},
    {"name": "metric_ladder", "description": "The deck's leading-indicator ladder at as_of: confirmed share of sign-ups, high turn-up channel share of sign-ups vs the 88% plan, engaged share, reminder YES (untracked), turn-up by channel.",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "sla_status", "description": "Operating targets from the plan: confirmation within 72h, nudge coverage, waitlist backfill time, plus the leading KPI (engaged share of confirmed).",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "budget_vs_plan", "description": "Spend to date per campaign vs the plan's budget split, with % used.",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "project_outcome", "description": "ESTIMATE of where the campaign lands at event start, from data visible at as_of: registrations projected two ways (flat 14-day run rate; 2025 registration curve from the plan), times the plan's show-rate assumption, against the target in force. After the event it returns the actual instead.",
     "input_schema": _obj({"as_of": AS_OF})},
    {"name": "run_sql", "description": "Read-only SQL (SQLite dialect here, Postgres in the app) over views v_campaigns, v_daily, v_people, v_registrations, v_status_history, v_checkins, v_interactions, v_targets, v_tasks. No names are exposed. Max 200 rows. Use only when no metric tool fits; you must apply dedupe/date/external filters yourself, so state them.",
     "input_schema": _obj({"query": {"type": "string"}}, ["query"])},
    {"name": "list_tasks", "description": "Tasks in the campaign manager, optionally filtered.",
     "input_schema": _obj({"status": {"type": "string", "enum": ["open", "done", "all"]}, "owner_id": {"type": "string"}, "campaign_id": {"type": "string"}})},
    {"name": "propose_task", "description": "Draft a task. Does NOT save it: returns a pending action the user must confirm in the UI. Link the fact ids that motivated it.",
     "input_schema": _obj({"title": {"type": "string", "maxLength": 140}, "owner_id": {"type": "string"},
                           "due_date": {"type": "string"}, "campaign_id": {"type": "string"},
                           "rationale": {"type": "string", "maxLength": 600},
                           "linked_fact_ids": {"type": "array", "items": {"type": "string"}},
                           "success_metric": {"type": "string"}}, ["title", "owner_id", "due_date", "rationale"])},
    {"name": "propose_task_update", "description": "Draft a change to an existing task (status, owner, due date). Also needs user confirmation.",
     "input_schema": _obj({"task_id": {"type": "string"}, "status": {"type": "string", "enum": ["open", "in_progress", "done", "cancelled"]},
                           "owner_id": {"type": "string"}, "due_date": {"type": "string"}}, ["task_id"])},
]
READ_TOOLS = {s["name"] for s in TOOL_SCHEMAS} - {"propose_task", "propose_task_update"}


class Toolbox:
    def __init__(self, store: Store, today: str | None = None, plan: dict | None = None):
        self.store = store
        self.plan = plan or PLAN   # the app passes a copy with budget lines edited in the campaign manager
        self.pending: dict[str, dict] = {}
        self.audit: list[dict] = []
        self.today = pd.Timestamp(today).date() if today else store.default_as_of()
        self.facts_seen: dict[str, dict] = {}   # this conversation's citable numbers

    # ------------------------------------------------------------ dispatch
    def call(self, name: str, args: dict, user: str = "assistant") -> dict:
        if name not in {s["name"] for s in TOOL_SCHEMAS}:
            return {"error": f"unknown tool {name}"}
        try:
            out = getattr(self, "t_" + name)(**(args or {}))
        except (ValueError, KeyError) as e:
            out = {"error": str(e)}
        for f in out.get("facts", []):
            self.facts_seen[f["id"]] = f
        for row in out.get("rows", []):          # ad-hoc SQL cells are citable via the sql fact id
            for v in row:
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    self.facts_seen[f"sqlcell-{len(self.facts_seen)}"] = {"value": v, "unit": "count"}
        self.audit.append({"at": datetime.now().isoformat(timespec="seconds"), "by": user, "tool": name,
                           "args": args, "data_version": self.store.version,
                           "fact_ids": [f["id"] for f in out.get("facts", [])]})
        out["data_version"] = self.store.version
        return out

    def _snap(self, as_of) -> Snapshot:
        if as_of:
            d = pd.Timestamp(as_of).date()
            ev = self.store.event
            if d < pd.Timestamp(ev.history_start).date():
                raise ValueError(f"as_of {d} is before the data starts ({ev.history_start.date()})")
            if d > self.store.default_as_of():
                raise ValueError(f"as_of {d} is after the last covered day ({self.store.default_as_of()}); no data exists for it")
        return self.store.snapshot(as_of)

    def _campaign(self, cid):
        c = self.store.t["Campaigns"].set_index("campaign_id")
        if cid not in c.index:
            raise ValueError(f"unknown campaign_id {cid}; valid: {', '.join(c.index)}")
        return c.loc[cid]

    def _owners(self):
        c = self.store.t["Campaigns"]
        return dict(zip(c.owner_id, c.owner_name))

    # ------------------------------------------------------------ read tools
    def t_describe_data(self):
        st = self.store
        ev = st.event
        T = st.t["Targets"]
        return {
            "event": {k: str(v) for k, v in ev.items()},
            "campaigns": st.t["Campaigns"][["campaign_id", "campaign_name", "channel", "owner_id", "owner_name"]].to_dict("records"),
            "targets": T.astype(str).to_dict("records"),
            "metrics": {k: {"unit": u, "evidence": e, "definition": d} for k, (u, e, d) in METRICS.items()},
            "limitations": LIMITATIONS,
            "ingest_report": st.ingest_report,
            "facts": [],
        }

    def t_get_metrics(self, metrics, group_by="total", campaign_ids=None, as_of=None):
        sn = self._snap(as_of)
        bad = [m for m in metrics if m not in METRICS]
        if bad:
            raise ValueError(f"unknown metrics {bad}")
        for c in campaign_ids or []:
            self._campaign(c)
        facts, rows = [], []
        if group_by == "total" and not campaign_ids:
            tot = sn.totals()
            for m in metrics:
                facts.append(sn.fact(m, tot.get(m), {"group": "total"}).to_dict())
        else:
            g = sn.table("campaign" if group_by == "total" else group_by, campaign_ids)
            if group_by == "total":
                g = Snapshot.add_ratios(g.sum().to_frame("SELECTED").T.astype(float))
                g = sn.blank_attendance(g.astype(object))
            names = sn.campaigns.set_index("campaign_id").campaign_name.to_dict()
            for key, r in g.iterrows():
                for m in metrics:
                    facts.append(sn.fact(m, r.get(m), {"group_by": group_by, "key": key, "name": names.get(key, key)}).to_dict())
        caveats = sorted({c for m in metrics for c in _metric_caveats(m)})
        if sn.phase == "pre_event" and any(m in Snapshot.ATTENDANCE_METRICS + ("verified_visitors",) for m in metrics):
            caveats.append("Event had not started at this as_of date, so attendance outcomes are empty by design.")
        return {"as_of": str(sn.as_of), "phase": sn.phase, "facts": facts, "caveats": caveats}

    def t_get_funnel(self, campaign_id=None, as_of=None):
        sn = self._snap(as_of)
        if campaign_id:
            self._campaign(campaign_id)
            r = sn.table("campaign", [campaign_id]).iloc[0].to_dict()
            r["registration_rate"] = r["registered_people"] / r["identified_people"] if r["identified_people"] else None
            filt = {"campaign_id": campaign_id}
        else:
            r, filt = sn.totals(), {"group": "total"}
        stages = [("identified_people", r["campaign_identified_people"] if not campaign_id else r["identified_people"]),
                  ("registered_people", r["registered_people"]), ("confirmed", r["confirmed"]),
                  ("registered_visitors", r["registered_visitors"] if sn.phase != "pre_event" else None)]
        facts = [sn.fact(m, v, filt).to_dict() for m, v in stages]
        conv = []
        for (a, va), (b, vb) in zip(stages, stages[1:]):
            if va and vb is not None:
                f = Fact(metric=f"conv_{a}_to_{b}", value=vb / va, as_of=str(sn.as_of), filters=filt, unit="pct",
                         evidence="derived", definition=f"{b} / {a}")
                conv.append(f.to_dict())
        worst = min(conv, key=lambda f: f["value"]) if conv else None
        extra = []
        if not campaign_id and sn.phase != "pre_event":
            extra = [sn.fact("walk_in_visitors", r["walk_in_visitors"], filt).to_dict(),
                     sn.fact("verified_visitors", r["verified_visitors"], filt).to_dict()]
        note = "identified stage excludes walk-ins (they enter at the gate)" if not campaign_id else ""
        return {"as_of": str(sn.as_of), "phase": sn.phase, "facts": facts + conv + extra,
                "biggest_drop": worst and worst["metric"], "note": note, "caveats": ["L3"]}

    def t_compare_to_target(self, as_of=None):
        sn = self._snap(as_of)
        if sn.target is None:
            return {"facts": [], "error": "no target version was in force on that date"}
        t, tot = sn.target, sn.totals()
        pairs = [("identified_people", "identified_external_people_goal"), ("registered_people", "registration_goal"),
                 ("verified_visitors", "unique_external_visitors_goal"), ("spend_inr", "marketing_budget_inr")]
        facts = []
        for m, goal in pairs:
            a, gval = tot[m], int(t[goal])
            facts += [sn.fact(m, a, {"group": "total"}).to_dict(),
                      Fact(metric=goal, value=gval, as_of=str(sn.as_of), unit="inr" if "budget" in goal else "count", evidence="observed",
                           definition=f"Target field {goal} from version '{t.target_version}' effective {t.effective_at}", sources=["Targets"]).to_dict(),
                      Fact(metric=f"{m}_vs_goal_pct", value=a / gval, as_of=str(sn.as_of), unit="pct", evidence="derived",
                           definition=f"{m} / {goal}").to_dict(),
                      Fact(metric=f"{m}_gap", value=a - gval, as_of=str(sn.as_of), unit="inr" if "budget" in goal else "count", evidence="derived",
                           definition=f"{m} - {goal}").to_dict()]
        return {"as_of": str(sn.as_of), "phase": sn.phase, "target_version": t.target_version,
                "target_effective_at": str(t.effective_at), "facts": facts,
                "caveats": ["Targets changed on 2025-03-15; comparisons use the version in force at as_of."]}

    def t_get_trend(self, metric, as_of=None):
        sn = self._snap(as_of)
        s = sn.weekly(metric)
        facts = [Fact(metric=f"weekly_{metric}", value=float(v) if metric == "spend_inr" else int(v), as_of=str(sn.as_of),
                      filters={"week_start": k}, unit="inr" if metric == "spend_inr" else "count", evidence="observed",
                      definition=f"{METRICS[metric][2]} Bucketed by week starting Monday.").to_dict() for k, v in s.items()]
        return {"as_of": str(sn.as_of), "facts": facts}

    RULES = {
        "R1_expensive": "cost_per_visitor > 1.5 x overall cost_per_visitor (post-event) or cost_per_registration > 1.5 x overall (pre-event)",
        "R2_show_leak": "confirmed_show_rate more than 10 points below overall (post-event)",
        "R3_cheap_scalable": "cost_per_visitor < 0.75 x overall and confirmed_show_rate >= overall (post-event)",
        "R4_budget": "spend above 100% of budget, or above 90% with more than 14 days to the event",
        "R5_pacing": "pre-event: registrations below the straight-line path from 15 Jan to the registration goal at event start",
        "R6_pending_status": "registrations still 'interested' or 'waitlisted' at as_of (confirmation backlog)",
    }

    def t_diagnose(self, as_of=None):
        sn = self._snap(as_of)
        g = sn.table("campaign").drop(index=UNATTRIBUTED)
        tot = sn.totals()
        owners = sn.campaigns.set_index("campaign_id")
        flags, facts = [], []

        def F(m, v, key):
            f = sn.fact(m, v, {"key": key}).to_dict(); facts.append(f); return f["id"]

        post = sn.phase == "post_event"
        cpv_all, csr_all, cpr_all = tot["cost_per_visitor"], tot["confirmed_show_rate"], tot["cost_per_registration"]
        base_ids = [F("cost_per_visitor", cpv_all, "total"), F("confirmed_show_rate", csr_all, "total")] if post else [F("cost_per_registration", cpr_all, "total")]
        for cid, r in g.iterrows():
            o = owners.loc[cid]
            if post and r.cost_per_visitor and r.cost_per_visitor > 1.5 * cpv_all:
                flags.append({"rule": "R1_expensive", "severity": "high", "campaign_id": cid, "campaign": o.campaign_name,
                              "fact_ids": [F("cost_per_visitor", r.cost_per_visitor, cid), F("spend_inr", r.spend_inr, cid)] + base_ids,
                              "suggested_action": f"Cap or cut {o.campaign_name} spend; test moving a slice to the cheapest campaigns.",
                              "owner_id": o.owner_id, "owner_name": o.owner_name})
            if not post and r.cost_per_registration and r.cost_per_registration > 1.5 * cpr_all:
                flags.append({"rule": "R1_expensive", "severity": "medium", "campaign_id": cid, "campaign": o.campaign_name,
                              "fact_ids": [F("cost_per_registration", r.cost_per_registration, cid)] + base_ids,
                              "suggested_action": f"Review {o.campaign_name} creative/targeting; registrations are costly.",
                              "owner_id": o.owner_id, "owner_name": o.owner_name})
            if post and r.confirmed_show_rate is not None and r.confirmed_show_rate < csr_all - 0.10:
                flags.append({"rule": "R2_show_leak", "severity": "high", "campaign_id": cid, "campaign": o.campaign_name,
                              "fact_ids": [F("confirmed_show_rate", r.confirmed_show_rate, cid), F("confirmed_no_shows", r.confirmed_no_shows, cid)] + base_ids,
                              "suggested_action": "Add reminder + commitment step (D-7/D-1) for this campaign's confirmed registrants.",
                              "owner_id": o.owner_id, "owner_name": o.owner_name})
            if post and r.cost_per_visitor and r.cost_per_visitor < 0.75 * cpv_all and r.confirmed_show_rate >= csr_all:
                flags.append({"rule": "R3_cheap_scalable", "severity": "opportunity", "campaign_id": cid, "campaign": o.campaign_name,
                              "fact_ids": [F("cost_per_visitor", r.cost_per_visitor, cid), F("confirmed_show_rate", r.confirmed_show_rate, cid)] + base_ids,
                              "suggested_action": f"Candidate to scale; test whether {o.campaign_name} holds its cost at higher volume (L10).",
                              "owner_id": o.owner_id, "owner_name": o.owner_name})
        if sn.target is not None:
            budget = int(sn.target.marketing_budget_inr)
            days_left = (pd.Timestamp(sn.s.event.event_starts_at).date() - sn.as_of).days
            used = tot["spend_inr"] / budget
            if used > 1 or (used > 0.9 and days_left > 14):
                bf = Fact(metric="budget_used_pct", value=used, as_of=str(sn.as_of), unit="pct", evidence="derived", definition="spend_inr / marketing_budget_inr").to_dict()
                facts.append(bf)
                flags.append({"rule": "R4_budget", "severity": "high",
                              "fact_ids": [F("spend_inr", tot["spend_inr"], "total"), bf["id"]],
                              "suggested_action": "Freeze new commitments and review the remaining plan."})
            if sn.phase == "pre_event":
                start = pd.Timestamp(sn.s.event.history_start).date()
                total_days = (pd.Timestamp(sn.s.event.event_starts_at).date() - start).days
                expected = int(sn.target.registration_goal) * (sn.as_of - start).days / total_days
                ef = Fact(metric="straight_line_registrations_expected", value=round(expected), as_of=str(sn.as_of), unit="count",
                          evidence="estimate", definition="registration_goal x days elapsed / days from 15 Jan to event start",
                          assumptions=["Registrations accrue evenly over time; real curves back-load near the event."]).to_dict()
                facts.append(ef)
                if tot["registered_people"] < expected:
                    flags.append({"rule": "R5_pacing", "severity": "medium",
                                  "fact_ids": [F("registered_people", tot["registered_people"], "total"), ef["id"]],
                                  "suggested_action": "Behind a straight-line path; check which campaign's weekly registrations dropped."})
        backlog = tot["interested"] + tot["waitlisted"]
        if backlog:
            flags.append({"rule": "R6_pending_status", "severity": "medium" if sn.phase == "pre_event" else "info",
                          "fact_ids": [F("interested", tot["interested"], "total"), F("waitlisted", tot["waitlisted"], "total")],
                          "suggested_action": "Confirm or release these registrations (waitlist backfill SLA)." if sn.phase == "pre_event"
                          else "Post-event: these people never got a confirmed seat; review the waitlist process next year."})
        return {"as_of": str(sn.as_of), "phase": sn.phase, "rules": self.RULES, "flags": flags, "facts": facts,
                "caveats": ["L3", "Flags are rule outputs, not proof of cause."]}

    def t_engagement_signal(self, event_type):
        sn = self._snap(None)
        if sn.phase != "post_event":
            raise ValueError("attendance outcome not available yet")
        conf = sn.regs[sn.regs.status == "confirmed"]
        types = ["brochure_download", "event_question_submitted"] if event_type == "engaged" else [event_type]   # 'engaged' = the deck's definition
        ppl = set(sn.interactions[sn.interactions.event_type.isin(types)].person_id)
        m = conf.person_id.isin(ppl)
        a, b = conf[m].visited, conf[~m].visited
        n1, n2 = len(a), len(b)
        if n1 < 30 or n2 < 30:
            return {"facts": [], "insufficient": f"too few people in a group (n={n1}, {n2}); no conclusion"}
        p1, p2 = a.mean(), b.mean()
        p = (a.sum() + b.sum()) / (n1 + n2)
        z = (p1 - p2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
        pval = math.erfc(abs(z) / math.sqrt(2))
        filt = {"event_type": event_type, "population": "confirmed registrants"}
        facts = [Fact(metric="show_rate_with_event", value=p1, as_of=str(sn.as_of), filters=filt, unit="pct", evidence="derived", definition="verified visitors / confirmed registrants who had the event").to_dict(),
                 Fact(metric="show_rate_without_event", value=p2, as_of=str(sn.as_of), filters=filt, unit="pct", evidence="derived", definition="same, without the event").to_dict(),
                 Fact(metric="n_with_event", value=n1, as_of=str(sn.as_of), filters=filt, evidence="observed", definition="confirmed registrants with the event").to_dict(),
                 Fact(metric="n_without_event", value=n2, as_of=str(sn.as_of), filters=filt, evidence="observed", definition="confirmed registrants without it").to_dict(),
                 Fact(metric="difference_pts", value=round((p1 - p2) * 100, 1), as_of=str(sn.as_of), filters=filt, unit="pts", evidence="derived", definition="(with - without) x 100").to_dict(),
                 Fact(metric="p_value", value=round(pval, 4), as_of=str(sn.as_of), filters=filt, unit="ratio", evidence="derived", definition="two-proportion z-test, two-sided").to_dict()]
        # within-channel check: is the gap real, or just channel mix? (size-weighted per-campaign difference)
        cc = conf.assign(ev=m)
        per = cc.groupby(["campaign_id", "ev"]).visited.mean().unstack()
        n = cc.groupby("campaign_id").size()
        per = per.dropna()
        adj = float(((per[True] - per[False]) * n[per.index]).sum() / n[per.index].sum()) if len(per) else None
        names = sn.campaigns.set_index("campaign_id").campaign_name.to_dict()
        facts.append(Fact(metric="within_channel_difference_pts", value=round(adj * 100, 1) if adj is not None else None, as_of=str(sn.as_of),
                          filters=filt, unit="pts", evidence="derived",
                          definition="per-campaign (with - without) show rate, weighted by confirmed registrants in each campaign, x 100").to_dict())
        for cid, r in per.iterrows():
            facts.append(Fact(metric="campaign_difference_pts", value=round((r[True] - r[False]) * 100, 1), as_of=str(sn.as_of),
                              filters={**filt, "key": cid, "name": names.get(cid, cid)}, unit="pts", evidence="derived",
                              definition="(with - without) show rate within this campaign, x 100").to_dict())
        verdict = ("no reliable difference" if pval >= 0.05 else "difference is statistically reliable, but correlational (self-selection: engaged people may have come anyway)")
        if adj is not None and pval < 0.05 and abs(adj) < abs(p1 - p2) / 2:
            verdict += "; most of the raw gap is channel mix: within each channel it is much smaller"
        return {"facts": facts, "verdict": verdict, "caveats": ["L2", "L3"]}

    def t_what_if_reallocate(self, from_campaign_id, to_campaign_id, amount_inr):
        sn = self._snap(None)
        g = sn.table("campaign")
        fr, to = self._campaign(from_campaign_id), self._campaign(to_campaign_id)
        rf, rt = g.loc[from_campaign_id], g.loc[to_campaign_id]
        if amount_inr > rf.spend_inr:
            raise ValueError(f"{fr.campaign_name} only spent ₹{int(rf.spend_inr)}; cannot move ₹{amount_inr}")
        lost = amount_inr / rf.cost_per_visitor
        gained = amount_inr / rt.cost_per_visitor
        assumptions = ["Average cost per visitor holds at the margin for both campaigns (L10). Real returns usually diminish when scaling.",
                       "Attribution = registration campaign (L3). Cannot separate people who would have come anyway.",
                       "Uses 2025 post-event ratios as a forecast for a future run."]
        facts = [sn.fact("cost_per_visitor", rf.cost_per_visitor, {"key": from_campaign_id}).to_dict(),
                 sn.fact("cost_per_visitor", rt.cost_per_visitor, {"key": to_campaign_id}).to_dict(),
                 Fact(metric="visitors_lost_est", value=round(lost, 1), as_of=str(sn.as_of), filters={"from": from_campaign_id, "amount": amount_inr}, evidence="estimate", definition="amount / cost_per_visitor(from)", assumptions=assumptions).to_dict(),
                 Fact(metric="visitors_gained_est", value=round(gained, 1), as_of=str(sn.as_of), filters={"to": to_campaign_id, "amount": amount_inr}, evidence="estimate", definition="amount / cost_per_visitor(to)", assumptions=assumptions).to_dict(),
                 Fact(metric="net_visitors_est", value=round(gained - lost, 1), as_of=str(sn.as_of), filters={"from": from_campaign_id, "to": to_campaign_id, "amount": amount_inr}, evidence="estimate", definition="gained - lost", assumptions=assumptions).to_dict()]
        return {"facts": facts, "assumptions": assumptions, "evidence": "estimate"}

    # ------------------------------------------------------------ plan (strategy deck)
    def _pf(self, metric, value, unit="count", definition="", filters=None, evidence="plan"):
        return Fact(metric=metric, value=value, as_of=str(self.store.default_as_of()), filters=filters or {}, unit=unit,
                    evidence=evidence, definition=definition, sources=[self.plan["source"]]).to_dict()

    def t_get_plan(self):
        T = self.plan["targets"]
        facts = [self._pf(f"plan_{k}_verified_attendees", v["verified_attendees"], definition=f"2026 {k} target from the deck") for k, v in T.items()]
        facts += [self._pf("plan_base_budget_inr", T["base"]["budget_inr"], "inr", "2026 base budget"),
                  self._pf("plan_stretch_budget_inr", T["stretch"]["budget_inr"], "inr", "2026 stretch budget (sponsor top-up)")]
        facts += [self._pf("plan_venue_layout_per_day", self.plan["venue"]["planned_layout_per_day"], definition="planned layout capacity per day at BIEC (venue standing capacity 15,000 per Cvent)"),
                  self._pf("plan_show_rate_target", self.plan["show_rate_plan"]["with_ideas_3_to_5"], "pct", "planned show rate with ideas 3-5 (69% -> 77% from channel mix, then 82%)")]
        facts += [self._pf("plan_idea_extra_attendees", i["extra_attendees"], definition="model estimate of attendees lost if the idea is removed",
                           filters={"idea_id": i["id"]}, evidence="estimate") for i in self.plan["ideas"]]
        return {"plan": self.plan, "facts": facts, "untracked_kpis": UNTRACKED,
                "caveats": ["Plan values are targets and model estimates, not outcomes.", "L12"]}

    def _review_week(self, as_of):
        start = pd.Timestamp(self.plan["weekly_review"]["week_1_starts"]).date()
        d = pd.Timestamp(as_of).date() if as_of else self.store.default_as_of()
        weeks = [w for w in self.plan["weekly_review"]["checkpoints"] if start + timedelta(days=7 * w) <= d]
        return (max(weeks) if weeks else None), start

    def t_weekly_review(self, as_of=None):
        w, start = self._review_week(as_of)
        if w is None:
            nxt = min(self.plan["weekly_review"]["checkpoints"])
            return {"facts": [], "note": f"No checkpoint has passed yet; the first is week {nxt} ({start + timedelta(days=7 * nxt)})."}
        cp_date = start + timedelta(days=7 * w)
        sn = self._snap(str(cp_date))
        actual = sn.regs.person_id.nunique()
        goal = self.plan["weekly_review"]["checkpoints"][w]
        ratio = actual / goal
        band = next(b for b in self.plan["weekly_review"]["bands"] if ratio >= b["min"])
        filt = {"week": w, "checkpoint_date": str(cp_date)}
        facts = [sn.fact("registered_people", actual, filt).to_dict(),
                 self._pf("plan_checkpoint_registrations", goal, definition=f"base-plan cumulative registrations at week {w}", filters=filt),
                 Fact(metric="checkpoint_attainment", value=ratio, as_of=str(cp_date), filters=filt, unit="pct", evidence="derived",
                      definition="registered_people / plan checkpoint").to_dict()]
        upcoming = [k for k in self.plan["weekly_review"]["checkpoints"] if k > w]
        return {"week": w, "checkpoint_date": str(cp_date), "band": band["band"], "prescribed_action": band["action"],
                "bands": self.plan["weekly_review"]["bands"], "decider": self.plan["weekly_review"]["decider"],
                "next_checkpoint_week": upcoming[0] if upcoming else None, "facts": facts,
                "caveats": ["Checkpoints are the 2026 base plan; with 2025 data loaded this is a replay of 2025 against the 2026 plan."]}

    def _kpi(self, sn, kpi, campaign_id):
        """Value of a plan KPI from the data, or None if the data has no field for it."""
        if kpi in UNTRACKED:
            return None
        g = sn.table("campaign")
        if kpi == "cost_per_registration":
            return g.loc[campaign_id, "cost_per_registration"]
        if kpi == "show_rate":
            return None if sn.phase == "pre_event" else g.loc[campaign_id, "show_rate"]
        if kpi == "engaged_share_confirmed":
            conf = sn.regs[sn.regs.status == "confirmed"]
            if campaign_id:
                conf = conf[conf.campaign_id == campaign_id]
            eng = set(sn.interactions[sn.interactions.event_type.isin(["brochure_download", "event_question_submitted"])].person_id)
            return conf.person_id.isin(eng).mean() if len(conf) else None
        if kpi == "opt_out_rate":
            I = sn.interactions
            sent = I[I.event_type == "nurture_email_sent"].person_id.nunique()
            return I[I.event_type == "opted_out"].person_id.nunique() / sent if sent else None
        raise ValueError(kpi)

    @staticmethod
    def _cmp(v, op, x):
        return {">=": v >= x, ">": v > x, "<": v < x, "<=": v <= x, "==": v == x}.get(op) if op != "between" else x[0] <= v < x[1]

    def t_idea_scorecard(self, idea_id, as_of=None):
        idea = next((i for i in self.plan["ideas"] if i["id"] == idea_id), None)
        if not idea:
            raise ValueError(f"unknown idea {idea_id}")
        sn = self._snap(as_of)
        cid = idea["campaign_id"]
        facts, rows = [], []
        spend = int(sn.table("campaign").loc[cid, "spend_inr"]) if cid else None
        for r in idea["rules"]:
            parts = [r] + ([r["and"]] if "and" in r else [])
            vals, missing = [], []
            for p in parts:
                v = self._kpi(sn, p["kpi"], cid)
                if v is None or (isinstance(v, float) and pd.isna(v)):
                    missing.append(p["kpi"]); vals.append(None); continue
                unit = "inr" if "cost" in p["kpi"] else "pct"
                f = Fact(metric=p["kpi"], value=float(v), as_of=str(sn.as_of), filters={"idea_id": idea_id, "campaign_id": cid}, unit=unit,
                         evidence="derived", definition=f"plan KPI for {idea['name']}").to_dict()
                facts.append(f); vals.append(f)
            if missing:
                verdict = "cannot evaluate"
                why = "; ".join(f"{k} is not tracked (needs: {UNTRACKED.get(k, 'n/a')})" if k in UNTRACKED else f"{k} has no value yet" for k in missing)
            else:
                ok = all(self._cmp(f["value"], p["op"], p["value"]) for f, p in zip(vals, parts))
                if "after_spend_inr" in r and spend is not None and spend < r["after_spend_inr"]:
                    verdict, why = "not yet", f"rule applies after ₹{r['after_spend_inr']} spent; spent ₹{spend}"
                else:
                    verdict, why = ("triggered" if ok else "not triggered"), ""
            if any(p["kpi"] == "opt_out_rate" for p in parts) and verdict != "cannot evaluate":
                why = (why + "; " if why else "") + "PROXY: measured on 2025 email-nurture opt-outs; the 2026 rule is about WhatsApp nudges"
            rows.append({"band": r["band"], "rule": {k: v for k, v in r.items() if k != "action"}, "action": r["action"],
                         "verdict": verdict, "why": why, "fact_ids": [f["id"] for f in vals if f]})
        if spend is not None:
            facts.append(sn.fact("spend_inr", spend, {"key": cid}).to_dict())
        triggered = [x["band"] for x in rows if x["verdict"] == "triggered"]
        overall = "stop" if "stop" in triggered else "change" if "change" in triggered else "scale" if "scale" in triggered else                   ("insufficient data" if all(x["verdict"] == "cannot evaluate" for x in rows) else "hold")
        return {"idea": {k: idea[k] for k in ("id", "name", "owner_id", "owner_name", "campaign_id", "when")}, "overall": overall,
                "rules": rows, "facts": facts,
                "caveats": ["Thresholds are the deck's starting assumptions, re-tuned after week 2.", "L12"]}

    def t_metric_ladder(self, as_of=None):
        sn = self._snap(as_of)
        R = sn.regs
        lk = self.plan["leading_kpi"]
        hi = R.campaign_id.isin(lk["high_turnup_channels"])
        post = sn.phase != "pre_event"
        F = lambda m, v, unit, d, filt=None, ev="derived": Fact(metric=m, value=(None if v is None or (isinstance(v, float) and pd.isna(v)) else v),
                                                              as_of=str(sn.as_of), filters=filt or {}, unit=unit, evidence=ev, definition=d).to_dict()
        conf = R.status == "confirmed"
        facts = [F("confirmed_share_of_signups", float(conf.mean()) if len(R) else None, "pct", "registrations whose latest status is confirmed / registrations"),
                 F("unconfirmed_turnup", float(R[~conf].visited.mean()) if post and (~conf).any() else None, "pct", "share of not-confirmed registrants who came (post-event only)"),
                 F("high_turnup_channel_share", float(hi.mean()) if len(R) else None, "pct", lk["definition"]),
                 self._pf("plan_high_turnup_channel_share", lk["plan"], "pct", "2026 plan for the share of sign-ups from high turn-up channels"),
                 F("turnup_high_channels", float(R[hi].visited.mean()) if post else None, "pct", "registered visitors / registrations, high turn-up channels"),
                 F("turnup_low_channels", float(R[~hi].visited.mean()) if post else None, "pct", "registered visitors / registrations, Paid Social + Creator Partners"),
                 F("engaged_share_confirmed", self._kpi(sn, "engaged_share_confirmed", None), "pct", self.plan["secondary_kpi"]["definition"])]
        if post:
            g = sn.table("campaign").drop(index=UNATTRIBUTED)
            names = sn.campaigns.set_index("campaign_id").campaign_name.to_dict()
            facts += [F("show_rate", float(v), "pct", METRICS["show_rate"][2], {"key": k, "name": names[k]}) for k, v in g.show_rate.items() if v is not None]
        return {"as_of": str(sn.as_of), "ladder": self.plan["ladder"], "untracked": {"reminder_yes_rate": UNTRACKED["reply_yes_rate"]},
                "facts": facts, "caveats": ["Turn-up values are attribution by registration campaign (L3).", "L12"]}

    def t_sla_status(self, as_of=None):
        sn = self._snap(as_of)
        H = self.store.t["Registration History"]
        H = H[H.effective_at < sn.cut]
        R = sn.regs[sn.regs.registered_at <= sn.cut - timedelta(hours=72)]      # only registrations old enough to judge
        first_conf = H[H.status == "confirmed"].groupby("registration_id").effective_at.min()
        lag_h = (R.registration_id.map(first_conf) - R.registered_at).dt.total_seconds() / 3600
        sla1 = float((lag_h <= 72).mean()) if len(R) else None
        Hs = H.sort_values("effective_at", kind="stable")
        w = Hs[Hs.status == "waitlisted"].groupby("registration_id").effective_at.min()
        c_after = Hs.merge(w.rename("w_at"), left_on="registration_id", right_index=True)
        c_after = c_after[(c_after.status == "confirmed") & (c_after.effective_at > c_after.w_at)].groupby("registration_id").agg(c=("effective_at", "min"), w=("w_at", "first"))
        promo_h = ((c_after.c - c_after.w).dt.total_seconds() / 3600)
        eng = self._kpi(sn, "engaged_share_confirmed", None)
        conf = sn.regs[sn.regs.status == "confirmed"]
        engaged_ids = set(sn.interactions[sn.interactions.event_type.isin(["brochure_download", "event_question_submitted"])].person_id)
        unengaged = int((~conf.person_id.isin(engaged_ids)).sum())
        F = lambda m, v, unit, d, ev="derived": Fact(metric=m, value=v, as_of=str(sn.as_of), unit=unit, evidence=ev, definition=d).to_dict()
        facts = [F("sla1_confirmed_within_72h", sla1, "pct", "share of registrations at least 72h old whose first 'confirmed' version came within 72h of registering"),
                 F("waitlisted_now", int(sn.regs.status.eq("waitlisted").sum()), "count", "registrations whose latest status is waitlisted", "observed"),
                 F("waitlist_promotions", int(len(promo_h)), "count", "registrations that went waitlisted -> confirmed", "observed"),
                 F("median_hours_waitlist_to_confirmed", float(promo_h.median()) if len(promo_h) else None, "hours", "median hours from first waitlisted to confirmed, for those promoted"),
                 F("engaged_share_confirmed", eng, "pct", self.plan["leading_kpi"]["definition"]),
                 F("unengaged_confirmed", unengaged, "count", "confirmed registrants with no brochure download or question: the nudge list for idea 3", "observed")]
        never = int(R.registration_id.map(first_conf).isna().sum()) if len(R) else 0
        facts.append(F("never_confirmed", int(sn.regs.registration_id.map(first_conf).isna().sum()), "count",
                       "registrations with no 'confirmed' version on or before as_of", "observed"))
        status = [{"sla": "SLA0", "target": 0, "fact_id": facts[-1]["id"], "met": facts[-1]["value"] == 0, "name": "no sign-up left unconfirmed"},
                  {"sla": "SLA1", "target": 0.80, "fact_id": facts[0]["id"], "met": sla1 is not None and sla1 >= 0.80},
                  {"sla": "SLA2", "target": 1.00, "met": None, "why": "nudges are not tracked in the data yet (needs WhatsApp send log); nudge list size is given"},
                  {"sla": "SLA3", "target_hours": 24, "met": None if not len(promo_h) else bool(promo_h.median() <= 24), "fact_id": facts[3]["id"],
                   "why": "proxy: time a waitlisted person waited for a seat; cancellation-to-refill time is not tracked"}]
        return {"as_of": str(sn.as_of), "slas": status, "leading_kpi_target_note": "2025 engaged share was 57%; idea 3 aims to raise attendance of the unengaged",
                "facts": facts, "caveats": ["L12"]}

    def t_budget_vs_plan(self, as_of=None):
        sn = self._snap(as_of)
        g = sn.table("campaign")
        names = sn.campaigns.set_index("campaign_id").campaign_name.to_dict()
        facts, rows = [], []
        for k, b in self.plan["budget"].items():
            spent = int(g.loc[k, "spend_inr"]) if k in g.index else None
            pf = self._pf("plan_budget_inr", b, "inr", "2026 base-plan budget line", {"key": k})
            facts.append(pf)
            row = {"key": k, "name": names.get(k, {"SHUTTLE": "Shuttle pilot", "NOSHOW": "No-show program"}.get(k, k)), "plan_fact": pf["id"]}
            if spent is not None:
                sf = sn.fact("spend_inr", spent, {"key": k}).to_dict()
                uf = Fact(metric="plan_budget_used_pct", value=spent / b, as_of=str(sn.as_of), filters={"key": k}, unit="pct",
                          evidence="derived", definition="spend_inr / plan budget line").to_dict()
                facts += [sf, uf]; row.update(spend_fact=sf["id"], used_fact=uf["id"])
            else:
                row["note"] = "no spend ledger line for this item in the data"
            rows.append(row)
        return {"as_of": str(sn.as_of), "rows": rows, "facts": facts,
                "caveats": ["With 2025 data loaded, spend is 2025 actuals against 2026 plan lines (a replay)."]}


    # ------------------------------------------------------------ projection (estimate)
    def t_project_outcome(self, as_of=None):
        sn = self._snap(as_of)
        ev = self.store.event
        start = pd.Timestamp(ev.event_starts_at).date()
        tot = sn.totals()
        goal = int(sn.target.unique_external_visitors_goal) if sn.target is not None else None
        reg_goal = int(sn.target.registration_goal) if sn.target is not None else None
        facts = [sn.fact("registered_people", tot["registered_people"], {"group": "total"}).to_dict()]
        out = {"as_of": str(sn.as_of), "phase": sn.phase, "facts": facts}
        if goal is not None:
            gf = Fact(metric="unique_external_visitors_goal", value=goal, as_of=str(sn.as_of), evidence="observed",
                      definition=f"visitor goal in target version '{sn.target.target_version}'", sources=["Targets"]).to_dict()
            facts.append(gf)
        if sn.phase != "pre_event":
            vf = sn.fact("verified_visitors", tot["verified_visitors"], {"group": "total"}).to_dict()
            facts.append(vf)
            out.update(method="actual", note="The event has started, so this is the observed count, not a projection.")
            if goal:
                facts.append(Fact(metric="verified_visitors_vs_goal_pct", value=tot["verified_visitors"] / goal, as_of=str(sn.as_of),
                                  unit="pct", evidence="derived", definition="verified_visitors / unique_external_visitors_goal").to_dict())
            return out
        days_left = (start - sn.as_of).days
        prev = self.store.snapshot(sn.as_of - timedelta(days=14))
        run_rate = (tot["registered_people"] - prev.totals()["registered_people"]) / 14
        lin = tot["registered_people"] + run_rate * days_left
        wk_start = pd.Timestamp(self.plan["weekly_review"]["week_1_starts"]).date()
        week = (sn.as_of + timedelta(days=1) - wk_start).days / 7          # end of the as_of day, in weeks
        end_week = (start - wk_start).days / 7
        pts = [(0.0, 0.0)] + sorted((float(w), v) for w, v in self.plan["weekly_review"]["curve_2025"].items()) + [(end_week, 1.0)]
        share = next((a[1] + (b[1] - a[1]) * (week - a[0]) / (b[0] - a[0]) for a, b in zip(pts, pts[1:]) if a[0] <= week <= b[0]), None)
        # below ~16% of the curve (before week 4) the ratio is too unstable to use
        by_curve = tot["registered_people"] / share if share and share >= 0.16 else None
        show = self.plan["show_rate_plan"]["2025"]
        E = lambda m, v, d, u="count": Fact(metric=m, value=v, as_of=str(sn.as_of), unit=u, evidence="estimate", definition=d,
                                           sources=["Registrations", self.plan["source"]]).to_dict()
        rr = E("registration_run_rate_14d", round(run_rate, 1), "registered_people added in the last 14 days / 14", "per_day")
        dl = Fact(metric="days_to_event", value=days_left, as_of=str(sn.as_of), evidence="derived", definition="event start date - as_of").to_dict()
        pl = E("projected_registrations_run_rate", round(lin), "registered_people + run rate x days to event (assumes the pace stays flat; 2025 sign-ups were back-loaded, so this is the low end)")
        sr = Fact(metric="plan_show_rate_assumption", value=show, as_of=str(sn.as_of), unit="pct", evidence="plan",
                  definition="show rate assumed by the plan for an unchanged channel mix (2025 actual 68.75%)", sources=[self.plan["source"]]).to_dict()
        facts += [rr, dl, pl, sr]
        projs = [lin]
        if by_curve:
            pc = E("projected_registrations_curve", round(by_curve), f"registered_people / share of 2025 registrations in by week {week:.1f} ({share:.0%}, interpolated between the plan's weekly checkpoints)")
            facts.append(pc); projs.append(by_curve)
        lo, hi = min(projs), max(projs)
        vlo = E("projected_visitors_low", round(lo * show), "low projected registrations x plan show rate; walk-ins not included")
        vhi = E("projected_visitors_high", round(hi * show), "high projected registrations x plan show rate; walk-ins not included")
        facts += [vlo, vhi]
        if goal:
            facts.append(E("projected_visitors_high_vs_goal_pct", hi * show / goal, "projected_visitors_high / visitor goal", "pct"))
        if reg_goal:
            facts.append(Fact(metric="registration_goal", value=reg_goal, as_of=str(sn.as_of), evidence="observed",
                              definition="registration goal in the target version in force", sources=["Targets"]).to_dict())
        out.update(method="range of two estimates", assumptions=[
            "Flat pace: the last 14 days' sign-up rate continues to event start.",
            "Curve: 2026 sign-ups arrive on the same weekly curve as 2025 (from the plan).",
            f"Show rate {show:.0%} is the plan's figure for an unchanged channel mix, not a measured outcome for this year.",
            "Walk-ins are not projected (they only appear at the gate)."],
            caveats=["L3", "L7"] + (["Too early to project: fewer than 100 registrations so far, so treat both numbers as noise."] if tot["registered_people"] < 100 else []))
        return out

    # ------------------------------------------------------------ sql
    VIEWS = {
        "v_campaigns": ("Campaigns", ["campaign_id", "campaign_name", "channel", "owner_id", "owner_name", "planned_start_at", "planned_end_at"]),
        "v_daily": ("Daily Marketing", ["activity_id", "campaign_id", "activity_date", "impressions", "clicks", "reported_reach", "landing_page_sessions", "registration_starts", "marketing_spend_inr", "platform"]),
        "v_people": ("People", ["person_id", "person_type", "first_seen_at", "first_touch_source", "first_campaign_id"]),
        "v_registrations": ("Registrations", ["registration_id", "person_id", "campaign_id", "registered_at"]),
        "v_status_history": ("Registration History", ["history_id", "registration_id", "person_id", "campaign_id", "effective_at", "status"]),
        "v_checkins": ("Check-ins", ["event_id", "person_id", "registration_id", "campaign_id", "occurred_at", "result", "verification", "source"]),
        "v_interactions": ("Interest and Engagement", ["interaction_id", "person_id", "campaign_id", "occurred_at", "event_type"]),
        "v_targets": ("Targets", None),
    }

    def _sql_db(self):
        con = sqlite3.connect(":memory:")
        for v, (sheet, cols) in self.VIEWS.items():
            df = self.store.t[sheet]
            df = df[cols] if cols else df
            df = df.copy()
            for c in df.columns:
                if pd.api.types.is_datetime64_any_dtype(df[c]):
                    df[c] = df[c].dt.strftime("%Y-%m-%d %H:%M:%S")
            df.to_sql(v, con, index=False)
        pd.DataFrame(self.store.tasks or [], columns=TASK_COLS).to_sql("v_tasks", con, index=False)
        allowed = set(self.VIEWS) | {"v_tasks"}

        def auth(action, a1, a2, db, src):
            if action == sqlite3.SQLITE_SELECT or action == sqlite3.SQLITE_FUNCTION:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ:
                return sqlite3.SQLITE_OK if a1 in allowed else sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_DENY
        con.set_authorizer(auth)
        return con

    def t_run_sql(self, query):
        q = query.strip().rstrip(";")
        if ";" in q or not re.match(r"(?is)^\s*(select|with)\b", q):
            raise ValueError("only a single SELECT/WITH statement is allowed")
        con = self._sql_db()
        try:
            df = pd.read_sql_query(f"SELECT * FROM ({q}) LIMIT 201", con)
        except Exception as e:
            raise ValueError(f"query rejected: {e}")
        trunc = len(df) > 200
        df = df.head(200)
        f = Fact(metric="sql_result", value=len(df), as_of=str(self.store.default_as_of()), filters={"query": q},
                 unit="rows", evidence="derived", definition="row count of an ad-hoc read-only query; values in `rows` are citable via this fact id")
        return {"columns": list(df.columns), "rows": df.astype(object).where(df.notna(), None).values.tolist(),
                "truncated": trunc, "facts": [f.to_dict()],
                "caveats": ["Ad-hoc SQL: raw tables include import duplicates, internal/test people and all statuses; say which filters you applied."]}

    # ------------------------------------------------------------ tasks (write path)
    def t_list_tasks(self, status="open", owner_id=None, campaign_id=None):
        ts = self.store.tasks
        if status != "all":
            ts = [t for t in ts if (t.get("status") in ("open", "in_progress")) == (status == "open")]
        if owner_id:
            ts = [t for t in ts if t.get("owner_id") == owner_id]
        if campaign_id:
            ts = [t for t in ts if t.get("campaign_id") == campaign_id]
        return {"tasks": ts, "facts": [Fact(metric="task_count", value=len(ts), as_of=str(self.today), filters={"status": status, "owner_id": owner_id, "campaign_id": campaign_id}, evidence="observed", definition="tasks matching the filter").to_dict()]}

    def t_propose_task(self, title, owner_id, due_date, rationale, campaign_id=None, linked_fact_ids=None, success_metric=None):
        owners = self._owners()
        if owner_id not in owners:
            raise ValueError(f"unknown owner_id {owner_id}; valid: {owners}")
        if campaign_id:
            self._campaign(campaign_id)
        due = pd.Timestamp(due_date).date()
        if due < self.today:
            raise ValueError(f"due_date {due} is in the past (today is {self.today})")
        unknown = [f for f in linked_fact_ids or [] if f not in self.facts_seen]
        if unknown:
            raise ValueError(f"linked_fact_ids not produced in this conversation: {unknown}")
        payload = {"title": title.strip()[:140], "owner_id": owner_id, "owner_name": owners[owner_id], "due_date": str(due),
                   "campaign_id": campaign_id, "rationale": rationale[:600], "linked_fact_ids": linked_fact_ids or [],
                   "success_metric": success_metric}
        return self._pend("create_task", payload)

    def t_propose_task_update(self, task_id, status=None, owner_id=None, due_date=None):
        t = next((t for t in self.store.tasks if t["task_id"] == task_id), None)
        if not t:
            raise ValueError(f"no task {task_id}")
        ch = {k: v for k, v in {"status": status, "owner_id": owner_id, "due_date": due_date}.items() if v}
        if "owner_id" in ch and ch["owner_id"] not in self._owners():
            raise ValueError("unknown owner_id")
        return self._pend("update_task", {"task_id": task_id, "changes": ch, "before": {k: t.get(k) for k in ch}})

    def _pend(self, kind, payload):
        pid = "PA-" + uuid.uuid4().hex[:8]
        self.pending[pid] = {"kind": kind, "payload": payload, "expires": datetime.now() + timedelta(minutes=15), "status": "awaiting_user"}
        return {"pending_action_id": pid, "requires_user_confirmation": True, "preview": payload,
                "instruction": "Show this preview and ask the user to press Confirm. Do not say it is saved.", "facts": []}

    # NOT exposed to the model. Called by the UI's Confirm button with the signed-in user.
    def confirm_action(self, pending_id, user_id):
        pa = self.pending.get(pending_id)
        if not pa or pa["status"] != "awaiting_user":
            return {"ok": False, "error": "no such pending action"}
        if datetime.now() > pa["expires"]:
            pa["status"] = "expired"
            return {"ok": False, "error": "expired; ask again"}
        if pa["kind"] == "create_task":
            task = {"task_id": f"T-{len(self.store.tasks) + 1:04d}", "status": "open", "created_by": user_id,
                    "created_at": datetime.now().isoformat(timespec="seconds"), "source": "chatbot", **pa["payload"]}
            self.store.tasks.append(task)
            result = task
        else:
            t = next(t for t in self.store.tasks if t["task_id"] == pa["payload"]["task_id"])
            t.update(pa["payload"]["changes"])
            result = t
        pa["status"] = "confirmed"
        self.store.touch()
        self.audit.append({"at": datetime.now().isoformat(timespec="seconds"), "by": user_id, "action": "confirm",
                           "pending_action_id": pending_id, "result": result})
        return {"ok": True, "result": result}

    def reject_action(self, pending_id, user_id):
        if pending_id in self.pending:
            self.pending[pending_id]["status"] = "rejected"
        self.audit.append({"at": datetime.now().isoformat(timespec="seconds"), "by": user_id, "action": "reject", "pending_action_id": pending_id})
        return {"ok": True}


TASK_COLS = ["task_id", "title", "status", "owner_id", "owner_name", "due_date", "campaign_id", "rationale", "success_metric", "created_by", "created_at", "source"]


def _metric_caveats(m):
    return {"reported_reach_sum": ["L1"], "impressions": ["L8"], "clicks": ["L8"], "landing_page_sessions": ["L8"],
            "registration_starts": ["L8"], "cost_per_visitor": ["L3", "L5"], "cost_per_registration": ["L3"],
            "spend_inr": ["L6"]}.get(m, [])
