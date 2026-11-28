"""The 2026 plan from the strategy deck (deck_v4.html), as data the copilot can reason over.
Everything here is a PLAN or an ASSUMPTION, never an observed outcome; tools label it so.
If the deck changes, change this file only.
"""
PLAN = {
    "source": "strategy-deck deck v13 (slides 1-3)",
    "north_star": "verified attendees = registrations x show rate + walk-ins, held to a budget in ₹ per attendee",
    "targets": {
        "base":    {"verified_attendees": 2600, "budget_inr": 300000, "inr_per_attendee": 115, "model_value": 2658},
        "stretch": {"verified_attendees": 3200, "budget_inr": 370000, "inr_per_attendee": 116, "note": "needs ₹70k sponsor top-up"},
        "floor":   {"verified_attendees": 2360, "note": "if every assumption fails"},
    },
    # channel budgets in the base plan (₹2.61L incl. ₹20k reserve parked in College Partnerships) + ₹25k shuttle + ₹14k no-show program = ₹3.0L
    "budget": {"C01": 60000, "C02": 28000, "C03": 12000, "C04": 85000, "C05": 40000, "C06": 18000, "C07": 18000,
               "SHUTTLE": 25000, "NOSHOW": 14000},
    "reserve": {"inr": 20000, "parked_in": "C04", "rule": "released at week 6 to whichever idea is winning on ₹ per attendee"},
    "ideas": [
        {"id": "I1", "rank": 1, "name": "Inter-college Squad League", "campaign_id": "C04", "owner_id": "T03", "owner_name": "Meera Iyer",
         "description": "club squads of 8+, campus qualifier heats with finals at the fest, live leaderboard of verified check-ins per college",
         "extra_attendees": 426, "inr_per_extra": 127, "confidence": 0.70, "person_weeks": 4, "score": 75, "when": "weeks 1-6",
         "kpis": ["colleges_signed", "avg_squad_size", "heats_held", "checkins_by_college"],
         "rules": [
            {"band": "scale",  "kpi": "colleges_signed", "op": ">=", "value": 15, "by_week": 3, "action": "push toward the stretch"},
            {"band": "change", "kpi": "avg_squad_size",  "op": "<",  "value": 5,  "action": "lower the squad minimum to 5"},
            {"band": "stop",   "kpi": "colleges_signed", "op": "<",  "value": 5,  "by_week": 4, "action": "move the money to idea 2"}]},
        {"id": "I2", "rank": 2, "name": "\"Bring 3\" referrals", "campaign_id": "C05", "owner_id": "T06", "owner_name": "Dev Malhotra",
         "extra_attendees": 195, "inr_per_extra": 108, "confidence": 0.60, "person_weeks": 3, "score": 39, "when": "from week 3",
         "kpis": ["invites_per_registrant", "invite_to_registration_rate", "cost_per_registration"],
         "rules": [
            {"band": "scale",  "kpi": "invites_per_registrant", "op": ">=", "value": 1.5, "and": {"kpi": "invite_to_registration_rate", "op": ">=", "value": 0.25}, "action": "scale referrals"},
            {"band": "change", "kpi": "invites_per_registrant", "op": "<",  "value": 0.8, "action": "swap the perk"},
            {"band": "stop",   "kpi": "cost_per_registration",  "op": ">",  "value": 120, "after_spend_inr": 15000, "action": "stop and move money"}]},
        {"id": "I3", "rank": 3, "name": "No registrant left behind", "campaign_id": None, "owner_id": "T04", "owner_name": "Arjun Verma",
         "extra_attendees": 67, "inr_per_extra": 209, "confidence": 0.80, "person_weeks": 2, "score": 27, "when": "last 3 weeks",
         "kpis": ["engaged_share_confirmed", "reply_yes_rate", "opt_out_rate"], "test": "20% holdout to measure the lift",
         "rules": [
            {"band": "scale",  "kpi": "reply_yes_rate", "op": ">=", "value": 0.60, "by": "D-3", "action": "extend to all registrants"},
            {"band": "change", "kpi": "reply_yes_rate", "op": "<",  "value": 0.40, "action": "ambassadors call the unengaged"},
            {"band": "stop",   "kpi": "opt_out_rate",   "op": ">",  "value": 0.05, "action": "stop the nudges"}]},
        {"id": "I4", "rank": 4, "name": "Ambassadors paid per check-in", "campaign_id": "C01", "owner_id": "T03", "owner_name": "Meera Iyer",
         "extra_attendees": 126, "inr_per_extra": 143, "confidence": 0.60, "person_weeks": 3, "score": 25, "when": "weeks 1-3",
         "kpis": ["registrations_per_ambassador_week", "engaged_share_confirmed", "show_rate"],
         "assumption": "show rate 75% -> 78%",
         "rules": [
            {"band": "scale",  "kpi": "registrations_per_ambassador_week", "op": ">=", "value": 5, "and": {"kpi": "engaged_share_confirmed", "op": ">=", "value": 0.60}, "action": "recruit more ambassadors"},
            {"band": "change", "kpi": "ambassador_quartile", "op": "==", "value": "bottom", "action": "coach or swap"},
            {"band": "stop",   "kpi": "registrations_per_ambassador_week", "op": "<", "value": 2, "by_week": 4, "action": "drop the ambassador"}]},
        {"id": "I5", "rank": 5, "name": "Shuttle pilot", "campaign_id": None, "owner_id": "T05", "owner_name": "Nisha Rao",
         "extra_attendees": 60, "inr_per_extra": 417, "confidence": 0.50, "person_weeks": 3, "score": 10, "when": "book week 6",
         "kpis": ["seats_booked_share_d7", "new_rider_share"], "assumption": "~300 riders, 20% net new",
         "rules": [
            {"band": "scale",  "kpi": "seats_booked_share_d7", "op": ">=", "value": 0.70, "and": {"kpi": "new_rider_share", "op": ">=", "value": 0.20}, "action": "go to 4 buses"},
            {"band": "change", "kpi": "seats_booked_share_d7", "op": "between", "value": [0.40, 0.70], "action": "re-route to the busiest clusters"},
            {"band": "stop",   "kpi": "seats_booked_share_d7", "op": "<", "value": 0.40, "action": "cancel the buses, money to idea 2"}]},
    ],
    "venue": {"name": "BIEC", "standing_capacity": 15000, "capacity_source": "Cvent", "planned_layout_per_day": 2500},
    "show_rate_plan": {"2025": 0.69, "after_channel_mix": 0.77, "with_ideas_3_to_5": 0.82,
                       "definition": "registered visitors / registrations (2025 actual 68.75%)"},
    "shrink": {"C02": "₹93k -> ₹28k, retargeting only", "C03": "₹59k -> ₹12k test", "email_nurture": "opens don't predict attendance"},
    "weekly_review": {
        "day": "Monday", "week_1_starts": "2025-01-15",
        "checkpoints": {4: 500, 6: 1140, 8: 1570, 10: 2280},       # base-plan cumulative registrations
        "curve_2025": {4: 0.16, 6: 0.37, 8: 0.51, 10: 0.75},        # share of registrations in by then (2025)
        "bands": [
            {"band": "scale",  "min": 1.00, "action": "keep course; release the reserve to the best ₹ per attendee"},
            {"band": "change", "min": 0.90, "action": "move money from the lowest-scoring idea to idea 1 or 2; start reminders early"},
            {"band": "stop",   "min": 0.00, "action": "stop the shuttle and creators, put everything into ideas 1 and 2, re-forecast"}],
        "decider": "growth lead; each owner reports their KPI",
    },
    "slas": [
        {"id": "SLA0", "name": "no sign-up left unconfirmed", "target": 0, "op": "<=", "unit": "registrations never confirmed", "value_2025": 117},
        {"id": "SLA1", "name": "sign-ups confirmed within 72h", "target": 0.80, "op": ">="},
        {"id": "SLA2", "name": "unengaged confirmed nudged at D-7 and D-1", "target": 1.00, "op": ">="},
        {"id": "SLA3", "name": "cancelled spots refilled from the waitlist within 24h", "target": 24, "op": "<=", "unit": "hours"},
    ],
    # v13: the weekly headline is channel mix; engagement is a second check (its raw gap is mostly channel mix)
    "leading_kpi": {"name": "high turn-up channel share of sign-ups", "high_turnup_channels": ["C01", "C04", "C05", "C06", "C07"],
                    "low_turnup_channels": ["C02", "C03"], "definition": "registrations from every campaign except Paid Social and Creator Partners / all registrations",
                    "value_2025": 0.63, "plan": 0.88, "turnup_2025": {"high": 0.80, "low": 0.50}},
    "secondary_kpi": {"name": "engaged share of confirmed", "definition": "confirmed registrants who downloaded the brochure or asked a question",
                      "value_2025": 0.57, "note": "raw gap 82% vs 70%, but only about +1.6 pts within channel"},
    "ladder": ["confirmed share of sign-ups (2025: 89%; the unconfirmed rest: 0% came)", "high turn-up channel share",
               "engaged share of confirmed", "reminder YES rate (new tracking)", "turn-up by channel (50-86%)"],
}

# KPIs the plan needs that do not exist in the 2025 data (the app must add tracking fields)
UNTRACKED = {
    "colleges_signed": "club-pass sign-ups by college", "avg_squad_size": "club-pass squad size",
    "heats_held": "campus qualifier heats log", "checkins_by_college": "a college_id captured at registration (the Squad League leaderboard cannot be evaluated until then)",
    "invites_per_registrant": "referral invites sent", "invite_to_registration_rate": "referral invites sent",
    "reply_yes_rate": "WhatsApp reconfirm replies", "registrations_per_ambassador_week": "ambassador id on each registration",
    "ambassador_quartile": "ambassador id on each registration", "seats_booked_share_d7": "shuttle bookings", "new_rider_share": "shuttle bookings",
}
