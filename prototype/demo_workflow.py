"""One complete insight -> action workflow, end to end, through the real tool layer.
The assistant's wording is SCRIPTED here (no model key in this prototype); every number
in it comes from the tool calls, and the grounding guard checks that.
Usage: python3 -I demo_workflow.py <Attendee_Dataset.xlsx>
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from growth_data import Store
from tools import Toolbox
import guard

st = Store.load(sys.argv[1]); tb = Toolbox(st, today="2025-04-20")
v = lambda out, m, **f: next(x for x in out["facts"] if x["metric"] == m and all(x["filters"].get(k) == val for k, val in f.items()))

def say(user, reply):
    g = guard.check(reply, tb.facts_seen, user)
    print(f"\nUSER: {user}\nASSISTANT: {reply}\n  guard: {'grounded' if g['grounded'] else 'UNGROUNDED ' + str(g['ungrounded_numbers'])}")

# Turn 1: diagnose
d = tb.call("diagnose", {})
cs = v(d, "confirmed_show_rate", key="C02"); allr = v(d, "confirmed_show_rate", key="total"); ns = v(d, "confirmed_no_shows", key="C02")
cpv = v(d, "cost_per_visitor", key="C02")
say("Where are we leaking attendees?",
    f"The biggest leak is confirmed people not showing up. Paid Social is the worst: {cs['value']*100:.1f}% of its confirmed registrants came "
    f"[{cs['id']}], against {allr['value']*100:.1f}% overall [{allr['id']}], so {ns['value']} confirmed people didn't arrive [{ns['id']}]. "
    f"It also costs ₹{cpv['value']:.0f} per visitor [{cpv['id']}]. Evidence: these are observed counts. Assumption: the cause is lower intent "
    f"in paid audiences; the data can't prove that (L3).")

# Turn 2: follow-up, with the within-channel check that keeps the bot honest
o = tb.call("engagement_signal", {"event_type": "engaged"})
w, wo, adj = v(o, "show_rate_with_event"), v(o, "show_rate_without_event"), v(o, "within_channel_difference_pts")
lad = tb.call("metric_ladder", {})
hs, ph = v(lad, "high_turnup_channel_share"), v(lad, "plan_high_turnup_channel_share")
say("Is there anything that predicts who shows up?",
    f"Engaged confirmed registrants came {w['value']*100:.1f}% [{w['id']}] vs {wo['value']*100:.1f}% [{wo['id']}], but within each channel the gap "
    f"is only {adj['value']} points [{adj['id']}], so most of it is channel mix. The better weekly signal is the share of sign-ups from high "
    f"turn-up channels: {hs['value']*100:.0f}% in 2025 [{hs['id']}] vs a {ph['value']*100:.0f}% plan [{ph['id']}]. Email opens show no difference (L2).")

# Turn 3: a hallucinated number gets caught
say("So what would reminders recover?", "Reminders would recover about 180 people.")
print("  -> app re-prompts the model: 'remove or source the number'; if still ungrounded, the reply shows an 'unverified' badge.")

# Turn 4: propose a task (not saved)
pa = tb.call("propose_task", {"title": "D-7 and D-1 reminders + seat-confirm link for Paid Social confirmed registrants",
                              "owner_id": "T04", "due_date": "2025-04-25", "campaign_id": "C02",
                              "rationale": "Confirmed show rate well below overall; see linked facts.",
                              "linked_fact_ids": [cs["id"], allr["id"], ns["id"]],
                              "success_metric": "Paid Social confirmed show rate >= 70% next cycle"})
print("\nUSER: Make that a task for Arjun.\nASSISTANT: Here's the draft. It isn't saved until you press Confirm.")
print("  pending:", json.dumps(pa["preview"], indent=None)[:300], "...")
print("  tasks saved so far:", len(st.tasks))

# Turn 5: the user clicks Confirm in the UI (server-side; the model can't do this)
r = tb.confirm_action(pa["pending_action_id"], "user:surya")
print("\n[UI] Confirm pressed by user:surya ->", r["ok"], r["result"]["task_id"], "| data_version now", st.version)
lt = tb.call("list_tasks", {"owner_id": "T04"})
print("  list_tasks(T04):", [t["task_id"] + " " + t["title"][:40] for t in lt["tasks"]])

# Turn 6: the data can't answer
desc = tb.call("describe_data", {})
say("Which colleges did the no-shows come from?",
    f"I can't answer that: the data has no college or demographic field ({'L4'}: {desc['limitations']['L4']}). "
    "I can split no-shows by campaign, by registration date or by engagement instead.")

print("\nAudit log entries:", len(tb.audit), "| last:", json.dumps(tb.audit[-1], default=str)[:200])
