"""Ingest + deterministic metric layer for the CampusFest attendee growth copilot.

Everything the chatbot says with a number must come from a function in this file
(or tools.py). The LLM never does arithmetic on raw rows.

Layering (mirrors RISA's ingest -> insight -> action):
  Store.load()      ingest: read source tables, drop exact repeated IDs, log what was dropped
  Store.snapshot()  as-of view: only records visible at end of the selected IST day
  Snapshot.*        metric layer: named metrics with fixed definitions
"""
from __future__ import annotations
import hashlib, json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import pandas as pd

SHEETS = {  # sheet -> stable id used for dedupe
    "Event": None, "Targets": None, "Campaigns": "campaign_id",
    "Daily Marketing": "activity_id", "People": "person_id",
    "Interest and Engagement": "interaction_id", "Registrations": "registration_id",
    "Registration History": "history_id", "Check-ins": "event_id",
}
UNATTRIBUTED = "UNATTRIBUTED"

# ---------------------------------------------------------------- definitions
# One place for every metric definition. The chatbot quotes these verbatim.
METRICS = {
    "identified_people": ("count", "observed",
        "Distinct external person_id with first_seen_at on or before the as-of day. Attributed to first_campaign_id; walk-ins have none."),
    "registered_people": ("count", "observed",
        "Distinct external person_id with a registration created on or before the as-of day. Attributed to the registration's campaign_id."),
    "confirmed": ("count", "observed",
        "External registrations whose latest status version effective on or before the as-of day is 'confirmed'."),
    "cancelled": ("count", "observed", "Same as confirmed, status 'cancelled'."),
    "waitlisted": ("count", "observed", "Same as confirmed, status 'waitlisted'."),
    "interested": ("count", "observed", "Same as confirmed, status 'interested' (registered but never confirmed)."),
    "verified_visitors": ("count", "observed",
        "Distinct external person_id with at least one check-in where result='admitted' AND verification='verified', on or before the as-of day. Walk-ins count (unattributed)."),
    "registered_visitors": ("count", "observed", "Verified visitors who also have a registration."),
    "walk_in_visitors": ("count", "observed", "Verified visitors with no registration."),
    "confirmed_no_shows": ("count", "derived",
        "Registrations confirmed at the as-of day whose person has no verified admission. Only meaningful after the event."),
    "both_day_visitors": ("count", "observed", "Verified visitors admitted on both 12 and 13 April."),
    "spend_inr": ("inr", "observed",
        "Sum of net posted marketing_spend_inr (debits minus vendor credits) with activity_date on or before the as-of day."),
    "impressions": ("count", "observed", "Sum of anonymous daily impression events. Not people."),
    "clicks": ("count", "observed", "Sum of anonymous daily click events. Not people."),
    "reported_reach_sum": ("count", "observed",
        "Sum of daily platform reach. NOT unique people (cross-day overlap unknown)."),
    "landing_page_sessions": ("count", "observed", "Sum of anonymous landing-page sessions."),
    "registration_starts": ("count", "observed", "Sum of anonymous form-start events. Not unique people."),
    "registration_rate": ("pct", "derived", "registered_people / identified_people (same campaign). For the total, walk-ins are excluded from the denominator because they were never in the pre-event funnel."),
    "campaign_identified_people": ("count", "observed", "Identified external people with a first campaign (excludes walk-ins)."),
    "show_rate": ("pct", "derived", "registered_visitors / registered_people."),
    "confirmed_show_rate": ("pct", "derived",
        "Share of registrations confirmed at the as-of day whose person has a verified admission."),
    "cost_per_registration": ("inr", "derived", "spend_inr / registered_people."),
    "cost_per_visitor": ("inr", "derived", "spend_inr / verified_visitors (attributed visitors only)."),
    "ctr": ("pct", "derived", "clicks / impressions (anonymous events)."),
}

LIMITATIONS = {  # what the data cannot support; the bot must cite these instead of guessing
    "L1": "Summed reported reach is not unique people; cross-day overlap is not supplied.",
    "L2": "Email opens/clicks and reach do not prove incremental attendance (source guidance).",
    "L3": "Campaign attribution is a recorded source relationship (registration campaign / first campaign), not causal impact. No holdout or control group exists.",
    "L4": "No demographics, college names, city, age, ticket price, revenue or survey data.",
    "L5": "Walk-ins and unattributed people have no campaign, which is not proof of zero acquisition cost.",
    "L6": "Spend excludes tax and draft quotes; credits are netted on their posting date (some post after the event).",
    "L7": "Only one festival year (2025). No prior-year baseline, so seasonality and year-on-year trends cannot be measured.",
    "L8": "Anonymous funnel counts (impressions, clicks, sessions, starts) cannot be joined to identified people.",
    "L9": "Sponsorship data is not part of this track (Challenge A).",
    "L11": "If the ingest report shows conflicting IDs (same ID, different content), the later row was kept; numbers touching those IDs are less certain.",
    "L12": "Several 2026 plan KPIs are not in the data yet (club-pass colleges and squad size, referral invites, WhatsApp replies, ambassador ids, shuttle bookings). Rules on them cannot be evaluated until the app tracks those fields.",
    "L10": "No marginal-return curve: what-if reallocations assume average cost per visitor holds, which is an assumption.",
}


def _h(*parts) -> str:
    return hashlib.sha1(json.dumps(parts, default=str, sort_keys=True).encode()).hexdigest()[:8]


@dataclass
class Fact:
    """A citable number. Every number shown to the user must map to one of these."""
    metric: str
    value: float | int | None
    as_of: str
    filters: dict = field(default_factory=dict)
    unit: str = "count"
    evidence: str = "observed"          # observed | derived | estimate
    definition: str = ""
    sources: list = field(default_factory=list)
    assumptions: list = field(default_factory=list)
    id: str = ""

    def __post_init__(self):
        if self.metric in METRICS and not self.definition:
            self.unit, self.evidence, self.definition = METRICS[self.metric]
        if isinstance(self.value, float) and self.unit != "pct":
            self.value = round(self.value, 2)
        if isinstance(self.value, float) and self.unit == "pct":
            self.value = round(self.value, 4)
        self.id = "F-" + _h(self.metric, self.value, self.as_of, self.filters)

    def to_dict(self):
        return self.__dict__.copy()


class Store:
    """Source tables after ingest. In the app this is Supabase; here it is the xlsx."""

    def __init__(self, tables: dict[str, pd.DataFrame], ingest_report: dict):
        self.t = tables
        self.ingest_report = ingest_report
        self.tasks: list[dict] = []
        self.version = 0  # bumps on every data change so cached answers can't go stale

    @classmethod
    def load(cls, xlsx_path: str) -> "Store":
        x = pd.ExcelFile(xlsx_path)
        return cls.from_tables({s: x.parse(s) for s in SHEETS})

    @classmethod
    def from_tables(cls, raw: dict) -> "Store":
        t, rep = {}, {}
        for s, key in SHEETS.items():
            df = raw[s].reset_index(drop=True)
            n = len(df)
            exact = conflicts = 0
            conflict_ids = []
            if key:
                # 1) exact repeats of a source ID (import retries) count once, as the source guidance says
                ded = df.drop_duplicates(keep="first")
                exact = n - len(ded)
                # 2) same ID with DIFFERENT content is a conflict, not a retry: keep the later row
                #    (upsert semantics, like an edit in the app) and report it so the copilot can say so
                dup = ded[key].duplicated(keep=False)
                conflict_ids = sorted(ded.loc[dup, key].astype(str).unique().tolist())
                df = ded.drop_duplicates(subset=[key], keep="last")
                conflicts = len(ded) - len(df)
            t[s] = df.sort_index(kind="stable").reset_index(drop=True)   # source order preserved for tie-breaks
            rep[s] = {"rows_in": n, "rows_kept": len(df), "duplicate_ids_dropped": exact + conflicts,
                      "exact_repeats_dropped": exact, "conflicting_ids": conflicts, "conflicting_id_sample": conflict_ids[:10]}
        return cls(t, rep)

    def touch(self):
        self.version += 1

    @property
    def event(self):
        return self.t["Event"].iloc[0]

    def default_as_of(self) -> date:
        return pd.Timestamp(self.event.history_end).date()

    def snapshot(self, as_of: str | date | None = None) -> "Snapshot":
        if as_of is None:
            d = self.default_as_of()
        else:
            d = pd.Timestamp(as_of).date()
        return Snapshot(self, d)


class Snapshot:
    """All records visible at the end of `as_of` (Asia/Kolkata). No later outcome leaks in."""

    def __init__(self, store: Store, as_of: date):
        self.s, self.as_of = store, as_of
        self.cut = pd.Timestamp(as_of) + timedelta(days=1)  # exclusive upper bound, naive IST
        t = store.t
        camp = t["Campaigns"][["campaign_id", "campaign_name", "channel", "owner_id", "owner_name"]]
        self.campaigns = camp
        P = t["People"]
        self.people = P[(P.person_type == "external") & (P.first_seen_at < self.cut)].copy()
        self.people["campaign_id"] = self.people.first_campaign_id.fillna(UNATTRIBUTED)
        ext = set(P.loc[P.person_type == "external", "person_id"])
        R = t["Registrations"]
        self.regs = R[R.person_id.isin(ext) & (R.registered_at < self.cut)].copy()
        H = t["Registration History"]
        H = H[(H.effective_at < self.cut) & H.registration_id.isin(self.regs.registration_id)]
        # latest version per registration; if two versions share a timestamp, the later source row wins
        last = H.sort_values("effective_at", kind="stable").groupby("registration_id").tail(1)
        self.regs["status"] = self.regs.registration_id.map(last.set_index("registration_id").status)
        C = t["Check-ins"]
        C = C[C.person_id.isin(ext) & (C.occurred_at < self.cut)]
        self.admits = C[(C.result == "admitted") & (C.verification == "verified")].copy()
        self.admits["campaign_id"] = self.admits.campaign_id.fillna(UNATTRIBUTED)
        self.visitor_ids = set(self.admits.person_id)
        self.regs["visited"] = self.regs.person_id.isin(self.visitor_ids)
        dm = t["Daily Marketing"]
        self.daily = dm[dm.activity_date < self.cut]
        I = t["Interest and Engagement"]
        self.interactions = I[I.occurred_at < self.cut]
        T = t["Targets"]
        T = T[T.effective_at < self.cut].sort_values("effective_at")
        self.target = T.iloc[-1] if len(T) else None
        ev = store.event
        if self.cut <= pd.Timestamp(ev.event_starts_at):
            self.phase = "pre_event"
        elif self.cut <= pd.Timestamp(ev.event_ends_at):
            self.phase = "during_event"
        else:
            self.phase = "post_event"

    ATTENDANCE_METRICS = ("show_rate", "confirmed_show_rate", "confirmed_no_shows", "cost_per_visitor")

    def blank_attendance(self, g):
        """Before the gates open, attendance outcomes don't exist yet: return None, not 0."""
        if self.phase == "pre_event":
            for c in self.ATTENDANCE_METRICS:
                if c in g:
                    g[c] = None
        return g

    # ---------------------------------------------------------- helpers
    def fact(self, metric, value, filters=None, sources=None, **kw) -> Fact:
        if value is not None and not pd.isna(value):
            value = int(value) if METRICS.get(metric, ("count",))[0] == "count" else float(value)
        else:
            value = None
        return Fact(metric=metric, value=value, as_of=str(self.as_of),
                    filters=filters or {}, sources=sources or [], **kw)

    def _campaign_ids(self, campaign_ids):
        return set(campaign_ids) if campaign_ids else None

    # ---------------------------------------------------------- base counts by campaign
    def by_campaign(self) -> pd.DataFrame:
        """One row per campaign (+ UNATTRIBUTED) with every base metric. Pure counts/sums."""
        g = pd.DataFrame(index=list(self.campaigns.campaign_id) + [UNATTRIBUTED])
        g["identified_people"] = self.people.groupby("campaign_id").person_id.nunique()
        g["registered_people"] = self.regs.groupby("campaign_id").person_id.nunique()
        for st in ["confirmed", "cancelled", "waitlisted", "interested"]:
            g[st] = self.regs[self.regs.status == st].groupby("campaign_id").size()
        g["verified_visitors"] = self.admits.groupby("campaign_id").person_id.nunique()
        g["registered_visitors"] = self.regs[self.regs.visited].groupby("campaign_id").person_id.nunique()
        conf = self.regs[self.regs.status == "confirmed"]
        g["confirmed_no_shows"] = conf[~conf.visited].groupby("campaign_id").size()
        d = self.daily.groupby("campaign_id")
        g["spend_inr"] = d.marketing_spend_inr.sum()
        g["impressions"] = d.impressions.sum()
        g["clicks"] = d.clicks.sum()
        g["reported_reach_sum"] = d.reported_reach.sum()
        g["landing_page_sessions"] = d.landing_page_sessions.sum()
        g["registration_starts"] = d.registration_starts.sum()
        g = g.fillna(0)
        g = g.astype({c: "int64" for c in g.columns})
        return g

    @staticmethod
    def add_ratios(g: pd.DataFrame) -> pd.DataFrame:
        g = g.copy()
        div = lambda a, b: (a / b.where(b != 0)).astype(float)
        g["registration_rate"] = div(g.registered_people, g.identified_people)
        g["show_rate"] = div(g.registered_visitors, g.registered_people)
        g["confirmed_show_rate"] = div(g.confirmed - g.confirmed_no_shows, g.confirmed)
        g["cost_per_registration"] = div(g.spend_inr, g.registered_people)
        g["cost_per_visitor"] = div(g.spend_inr, g.verified_visitors)
        g["ctr"] = div(g.clicks, g.impressions)
        return g

    def table(self, group_by: str = "campaign", campaign_ids=None) -> pd.DataFrame:
        g = self.by_campaign()
        if campaign_ids:
            g = g.loc[[c for c in g.index if c in set(campaign_ids)]]
        if group_by == "campaign":
            out = g
        elif group_by in ("channel", "owner"):
            col = "channel" if group_by == "channel" else "owner_name"
            key = self.campaigns.set_index("campaign_id")[col].reindex(g.index).fillna(UNATTRIBUTED)
            out = g.groupby(key).sum()
        elif group_by == "total":
            out = g.sum().to_frame("TOTAL").T
            # distinct people can't be summed blindly if a person spans campaigns; recompute exactly
            out.loc["TOTAL", "identified_people"] = self.people.person_id.nunique()
            out.loc["TOTAL", "registered_people"] = self.regs.person_id.nunique()
            out.loc["TOTAL", "verified_visitors"] = len(self.visitor_ids) if not campaign_ids else out.loc["TOTAL", "verified_visitors"]
        else:
            raise ValueError(f"unknown group_by {group_by}")
        out = self.add_ratios(out).astype(object)
        if UNATTRIBUTED in out.index:  # no cost or pre-event funnel exists for walk-ins (L5): None, not 0
            for c in ("registration_rate", "cost_per_registration", "cost_per_visitor", "show_rate", "confirmed_show_rate"):
                out.loc[UNATTRIBUTED, c] = None
        return self.blank_attendance(out)

    def totals(self) -> dict:
        r = self.table("total").iloc[0].to_dict()
        r["walk_in_visitors"] = len(self.visitor_ids - set(self.regs.person_id))
        a = self.admits.assign(day=self.admits.occurred_at.dt.date)
        days = a.groupby("person_id").day.nunique()
        r["both_day_visitors"] = int((days > 1).sum())
        # walk-ins are identified only at the gate, so the registration rate uses people a campaign identified
        camp_ident = int((self.people.campaign_id != UNATTRIBUTED).sum())
        r["campaign_identified_people"] = camp_ident
        r["registration_rate"] = r["registered_people"] / camp_ident if camp_ident else None
        r = self.blank_attendance(r)
        r = {k: (int(v) if METRICS.get(k, ("count",))[0] == "count" and v is not None and not pd.isna(v) else v) for k, v in r.items()}
        return r

    def weekly(self, metric: str) -> pd.Series:
        """Week-starting-Monday series for registrations, visitors or spend."""
        if metric == "registered_people":
            s = self.regs.set_index("registered_at").person_id.resample("W-MON", label="left", closed="left").nunique()
        elif metric == "spend_inr":
            s = self.daily.set_index("activity_date").marketing_spend_inr.resample("W-MON", label="left", closed="left").sum()
        elif metric == "identified_people":
            s = self.people.set_index("first_seen_at").person_id.resample("W-MON", label="left", closed="left").nunique()
        else:
            raise ValueError(metric)
        s.index = s.index.date.astype(str)
        return s
