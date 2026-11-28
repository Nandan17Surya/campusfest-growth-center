"""Glue between storage, the tested metric/tool layer (core/) and the LLM.

Data flow (ingest -> insight -> action):
  dataset xlsx (original from the assignment, or an uploaded changed copy)
    + the app's edit log (campaign fields, spend rows, target versions)
    -> Store (core/growth_data.py: dedupe, conflict report, as-of snapshots)
    -> Toolbox (core/tools.py: 19 tools, every number is a Fact with an id)
    -> dashboard JSON and the copilot's tool calls
  The copilot can only *draft* writes; the UI's Confirm button commits them.
"""
from __future__ import annotations
import base64, copy, hashlib, io, json, os, re, sys, threading, time, uuid
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "core"))

import pandas as pd                                     # noqa: E402
from growth_data import Store, SHEETS, LIMITATIONS      # noqa: E402
from tools import Toolbox, TOOL_SCHEMAS, READ_TOOLS     # noqa: E402
from plan import PLAN                                   # noqa: E402
import guard                                            # noqa: E402
import llm                                              # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))
ORIGINAL_SHA = "d63f3e013e9a823e28ab0a0587703b2ed4344e443ade185606c2ce3427203469"
ORIGINAL_NAME = "Attendee Dataset.xlsx (original, from the assignment)"
DRIVE_ID = "1o7JKPu3AWkhlblF4i4qf7BEH5YTgW0O0"
MODEL = llm.model_name()          # google/<GEMINI_MODEL> when a Google key is set, else the AI Gateway model
MAX_STEPS = 10
STATUSES = ["active", "paused", "stopped"]

REQUIRED_COLUMNS = {
    "Event": ["event_name", "history_start", "history_end", "event_starts_at", "event_ends_at"],
    "Targets": ["effective_at", "identified_external_people_goal", "registration_goal", "unique_external_visitors_goal", "marketing_budget_inr", "target_version"],
    "Campaigns": ["campaign_id", "campaign_name", "channel", "owner_id", "owner_name"],
    "Daily Marketing": ["activity_id", "campaign_id", "activity_date", "marketing_spend_inr"],
    "People": ["person_id", "person_type", "first_seen_at", "first_campaign_id"],
    "Interest and Engagement": ["interaction_id", "person_id", "occurred_at", "event_type"],
    "Registrations": ["registration_id", "person_id", "campaign_id", "registered_at"],
    "Registration History": ["history_id", "registration_id", "effective_at", "status"],
    "Check-ins": ["event_id", "person_id", "occurred_at", "result", "verification"],
}

_lock = threading.Lock()
_raw_cache: dict[str, dict] = {}
_store_cache: dict[tuple, Store] = {}


# ===================================================================== datasets
def parse_xlsx(data: bytes) -> dict:
    """Parse and validate an attendee workbook. Raises ValueError with every problem found."""
    try:
        x = pd.ExcelFile(io.BytesIO(data))
    except Exception as e:
        raise ValueError(f"not a readable .xlsx file ({e.__class__.__name__})")
    missing = [s for s in SHEETS if s not in x.sheet_names]
    if missing:
        raise ValueError(f"missing sheets: {', '.join(missing)}")
    raw = {s: x.parse(s) for s in SHEETS}
    problems = [f"{s}: missing column {c}" for s, cols in REQUIRED_COLUMNS.items() for c in cols if c not in raw[s].columns]
    if problems:
        raise ValueError("; ".join(problems))
    if len(raw["Event"]) < 1 or len(raw["Targets"]) < 1 or len(raw["Campaigns"]) < 1:
        raise ValueError("Event, Targets and Campaigns need at least one row")
    return raw


def fetch_original() -> bytes:
    seed = os.getenv("GC_SEED_XLSX")
    if seed and os.path.exists(seed):
        return open(seed, "rb").read()
    import httpx
    url = f"https://drive.google.com/uc?export=download&id={DRIVE_ID}"
    r = httpx.get(url, follow_redirects=True, timeout=60)
    r.raise_for_status()
    return r.content


_seed_lock = threading.Lock()


def ensure_dataset(backend, state):
    if state.get("dataset"):
        return state
    with _seed_lock:                     # two first requests in one instance must not seed twice
        state = backend.get_state()
        if state.get("dataset"):
            return state
        return _seed(backend)


def _seed(backend):
    data = fetch_original()
    sha = hashlib.sha256(data).hexdigest()
    if sha != ORIGINAL_SHA:
        raise RuntimeError("the original dataset download did not match the expected checksum; refusing to seed")
    backend.put_dataset(sha, ORIGINAL_NAME, base64.b64encode(data).decode(), "system", activate=True)
    with _lock:
        _raw_cache[sha] = parse_xlsx(data)
    return backend.get_state()


def raw_for(backend, sha):
    with _lock:
        if sha in _raw_cache:
            return _raw_cache[sha]
    b64 = backend.get_dataset_b64(sha)
    raw = parse_xlsx(base64.b64decode(b64))
    with _lock:
        _raw_cache[sha] = raw
    return raw


# ===================================================================== edits -> tables
def _ts(v):
    return pd.Timestamp(v) if v not in (None, "") else pd.NaT


def roster(raw) -> dict:
    out = {}
    for s in ("Campaigns", "Daily Marketing"):
        df = raw[s]
        if "owner_id" in df and "owner_name" in df:
            out.update(dict(df[["owner_id", "owner_name"]].dropna().drop_duplicates("owner_id").values))
    return dict(sorted(out.items()))


def apply_edits(raw: dict, edits: list[dict]):
    """Return (tables, notes). Edits are applied in order; undone edits are skipped."""
    t = {k: v for k, v in raw.items()}
    camp = t["Campaigns"].copy()
    if "status" not in camp:
        camp["status"] = "active"
    if "budget_2026_inr" not in camp:
        camp["budget_2026_inr"] = camp.campaign_id.map(PLAN["budget"]).astype("float")
    dm_new, tg_new, notes = [], [], []
    owners = roster(raw)
    ev = raw["Event"].iloc[0]
    for e in edits:
        if not e.get("active", 1):
            continue
        p, k = e["payload"], e["kind"]
        try:
            if k == "campaign_update":
                cid = p["campaign_id"]
                if cid not in set(camp.campaign_id):
                    raise ValueError(f"unknown campaign {cid}")
                for f, v in p["fields"].items():
                    if f == "owner_id":
                        camp.loc[camp.campaign_id == cid, ["owner_id", "owner_name"]] = [v, owners.get(v, v)]
                    elif f in ("planned_start_at", "planned_end_at"):
                        camp.loc[camp.campaign_id == cid, f] = _ts(v)
                    elif f == "budget_2026_inr":
                        camp.loc[camp.campaign_id == cid, f] = float(v) if v not in (None, "") else float("nan")
                    elif f in ("status", "campaign_name", "channel", "target_audience", "objective"):
                        camp.loc[camp.campaign_id == cid, f] = v
            elif k == "campaign_add":
                if p["campaign_id"] in set(camp.campaign_id):
                    raise ValueError(f"campaign {p['campaign_id']} already exists")
                row = {c: None for c in camp.columns}
                row.update(p)
                row["owner_name"] = owners.get(p.get("owner_id"), p.get("owner_id"))
                row["created_at"] = _ts(e.get("at", "")[:19]) if e.get("at") else pd.NaT
                for f in ("planned_start_at", "planned_end_at"):
                    row[f] = _ts(p.get(f))
                row.setdefault("status", "active")
                row["budget_2026_inr"] = float(p["budget_2026_inr"]) if p.get("budget_2026_inr") not in (None, "") else float("nan")
                camp = pd.concat([camp, pd.DataFrame([row])], ignore_index=True)
            elif k == "spend_add":
                cid = p["campaign_id"]
                c = camp[camp.campaign_id == cid]
                if c.empty:
                    raise ValueError(f"unknown campaign {cid}")
                d = pd.Timestamp(p["activity_date"]).normalize()
                if not (pd.Timestamp(ev.history_start) <= d <= pd.Timestamp(ev.history_end)):
                    raise ValueError(f"date {d.date()} is outside the data window {pd.Timestamp(ev.history_start).date()}..{pd.Timestamp(ev.history_end).date()}")
                dm_new.append({"campaign_name": c.campaign_name.iloc[0], "owner_name": c.owner_name.iloc[0], "activity_date": d,
                               "impressions": int(p.get("impressions") or 0), "clicks": int(p.get("clicks") or 0),
                               "reported_reach": int(p.get("reported_reach") or 0), "landing_page_sessions": int(p.get("landing_page_sessions") or 0),
                               "registration_starts": int(p.get("registration_starts") or 0),
                               "marketing_spend_inr": float(p.get("marketing_spend_inr") or 0), "platform": p.get("platform") or "manual entry (Growth Center)",
                               "activity_id": f"AD-APP-{e['id']}", "campaign_id": cid, "owner_id": c.owner_id.iloc[0]})
            elif k == "target_add":
                tg_new.append({"effective_at": pd.Timestamp(p["effective_at"]),
                               "identified_external_people_goal": int(p["identified_external_people_goal"]),
                               "registration_goal": int(p["registration_goal"]),
                               "unique_external_visitors_goal": int(p["unique_external_visitors_goal"]),
                               "marketing_budget_inr": int(p["marketing_budget_inr"]),
                               "target_version": p.get("target_version") or f"Growth Center edit #{e['id']}"})
            notes.append({"edit_id": e["id"], "kind": k, "by": e.get("by"), "at": e.get("at"), "summary": summarize_edit(k, p)})
        except (ValueError, KeyError, TypeError) as err:
            notes.append({"edit_id": e["id"], "kind": k, "error": f"not applied: {err}"})
    t["Campaigns"] = camp
    if dm_new:
        t["Daily Marketing"] = pd.concat([t["Daily Marketing"], pd.DataFrame(dm_new)], ignore_index=True)
    if tg_new:
        t["Targets"] = pd.concat([t["Targets"], pd.DataFrame(tg_new)], ignore_index=True)
    return t, notes


def summarize_edit(kind, p):
    if kind == "campaign_update":
        return f"{p['campaign_id']}: " + ", ".join(f"{k} -> {v}" for k, v in p["fields"].items())
    if kind == "campaign_add":
        return f"new campaign {p['campaign_id']} {p.get('campaign_name', '')} ({p.get('channel', '')}), owner {p.get('owner_id')}"
    if kind == "spend_add":
        return f"spend row {p['campaign_id']} {p['activity_date']}: ₹{p.get('marketing_spend_inr', 0)}"
    if kind == "target_add":
        return (f"new target version from {p['effective_at']}: visitors {p['unique_external_visitors_goal']}, registrations {p['registration_goal']}, "
                f"identified {p['identified_external_people_goal']}, budget ₹{p['marketing_budget_inr']}")
    return kind


class Context:
    """Everything one request needs: a Store over (dataset + edits), the plan with edited budget lines, tasks."""

    def __init__(self, backend):
        self.backend = backend
        state = ensure_dataset(backend, backend.get_state())
        self.state = state
        self.sha = state["dataset"]["sha"]
        raw = raw_for(backend, self.sha)
        edits = state["edits"]
        key = (self.sha, tuple((e["id"], bool(e.get("active", 1))) for e in edits))
        with _lock:
            cached = _store_cache.get(key)
        if cached is None:
            tables, notes = apply_edits(raw, edits)
            cached = Store.from_tables(tables)
            cached.edit_notes = notes
            cached.owner_roster = roster(raw)
            with _lock:
                if len(_store_cache) > 6:
                    _store_cache.clear()
                _store_cache[key] = cached
        st = copy.copy(cached)              # tables shared (read-only); tasks/version are per request
        st.tasks = state["tasks"]
        st.version = state["version"]
        self.store = st
        self.plan = copy.deepcopy(PLAN)
        c = st.t["Campaigns"]
        for cid, b in zip(c.campaign_id, c.budget_2026_inr):
            if pd.notna(b):
                self.plan["budget"][cid] = int(b)
            else:
                self.plan["budget"].pop(cid, None)

    def toolbox(self, conversation_id=None, facts=None):
        tb = AppToolbox(self.store, today=str(datetime.now(IST).date()), plan=self.plan)
        tb.backend, tb.conversation_id = self.backend, conversation_id
        tb.facts_seen = dict(facts or {})
        tb.dataset = self.state["dataset"]
        return tb


class AppToolbox(Toolbox):
    def _owners(self):
        out = dict(getattr(self.store, "owner_roster", {}))
        c = self.store.t["Campaigns"]
        out.update(dict(zip(c.owner_id, c.owner_name)))
        return out

    def _pend(self, kind, payload):
        pid = self.backend.create_pending(kind, payload, self.conversation_id)
        return {"pending_action_id": pid, "requires_user_confirmation": True, "preview": payload,
                "instruction": "The app now shows this draft with Confirm / Reject buttons. Tell the user to press Confirm; do not say it is saved.",
                "facts": []}

    def t_describe_data(self):
        out = super().t_describe_data()
        c = self.store.t["Campaigns"]
        out["campaigns"] = c[["campaign_id", "campaign_name", "channel", "owner_id", "owner_name", "status", "budget_2026_inr"]] \
            .astype(object).where(c[["campaign_id", "campaign_name", "channel", "owner_id", "owner_name", "status", "budget_2026_inr"]].notna(), None).to_dict("records")
        out["team"] = self._owners()
        out["dataset"] = {"name": self.dataset["name"], "sha256": self.dataset["sha"][:12],
                          "is_original": self.dataset["sha"] == ORIGINAL_SHA}
        out["app_changes"] = getattr(self.store, "edit_notes", [])
        out["today"] = str(self.today)
        out["note"] = ("app_changes lists edits made in the Growth Center on top of the dataset (they are already applied to every number). "
                       "campaign status and budget_2026_inr are app fields; status does not remove a campaign's history.")
        return out


# ===================================================================== dashboard
def _f(out, metric, **filters):
    for f in out.get("facts", []):
        if f["metric"] == metric and all(f.get("filters", {}).get(k) == v for k, v in filters.items()):
            return f
    return None


def dashboard(ctx: Context, as_of=None):
    tb = ctx.toolbox()
    call = lambda n, a=None: tb.call(n, {k: v for k, v in (a or {}).items() if v is not None}, user="dashboard")
    A = {"as_of": as_of}
    metrics = ["identified_people", "registered_people", "confirmed", "verified_visitors", "spend_inr",
               "registration_rate", "confirmed_show_rate", "cost_per_registration", "cost_per_visitor", "ctr"]
    out = {
        "target": call("compare_to_target", A),
        "funnel": call("get_funnel", A),
        "campaigns": call("get_metrics", {"metrics": metrics, "group_by": "campaign", **A}),
        "owners": call("get_metrics", {"metrics": ["registered_people", "verified_visitors", "spend_inr", "cost_per_visitor"], "group_by": "owner", **A}),
        "trend_regs": call("get_trend", {"metric": "registered_people", **A}),
        "trend_spend": call("get_trend", {"metric": "spend_inr", **A}),
        "diagnose": call("diagnose", A),
        "weekly_review": call("weekly_review", A),
        "ladder": call("metric_ladder", A),
        "sla": call("sla_status", A),
        "budget": call("budget_vs_plan", A),
        "projection": call("project_outcome", A),
    }
    ev = ctx.store.event
    out["meta"] = {"as_of": as_of or str(ctx.store.default_as_of()), "history_start": str(pd.Timestamp(ev.history_start).date()),
                   "history_end": str(pd.Timestamp(ev.history_end).date()), "event_starts_at": str(ev.event_starts_at),
                   "data_version": ctx.state["version"], "dataset": ctx.state["dataset"], "is_original": ctx.sha == ORIGINAL_SHA,
                   "ingest_report": ctx.store.ingest_report, "edit_notes": ctx.store.edit_notes}
    return json.loads(json.dumps(out, default=str))


def campaign_rows(ctx: Context):
    c = ctx.store.t["Campaigns"].copy()
    cols = ["campaign_id", "campaign_name", "channel", "owner_id", "owner_name", "status", "budget_2026_inr",
            "planned_start_at", "planned_end_at", "target_audience", "objective"]
    c = c[[x for x in cols if x in c]]
    return json.loads(c.astype(object).where(c.notna(), None).to_json(orient="records", date_format="iso"))


# ===================================================================== copilot
SYSTEM = open(os.path.join(HERE, "system_prompt.md")).read()


def _blocks(content):
    out = []
    for b in content:
        d = b.model_dump() if hasattr(b, "model_dump") else dict(b)
        if d["type"] == "text":
            out.append({"type": "text", "text": d["text"]})
        elif d["type"] == "tool_use":
            b2 = {"type": "tool_use", "id": d["id"], "name": d["name"], "input": d["input"]}
            if d.get("_extra"):
                b2["_extra"] = d["_extra"]          # Gemini thought signature, sent back on the next call
            out.append(b2)
    return out


def _compact_old(messages, keep_turns=3):
    """Shrink tool results older than the last few user turns to their facts (ids + values)."""
    user_idx = [i for i, m in enumerate(messages) if m["role"] == "user" and isinstance(m["content"], str)]
    if len(user_idx) <= keep_turns:
        return messages
    cutoff = user_idx[-keep_turns]
    for m in messages[:cutoff]:
        if m["role"] == "user" and isinstance(m["content"], list):
            for b in m["content"]:
                if b.get("type") == "tool_result" and not b.get("_compact"):
                    try:
                        o = json.loads(b["content"])
                        small = {"facts": [{k: f.get(k) for k in ("id", "metric", "value", "unit", "filters")} for f in o.get("facts", [])][:80],
                                 "note": "older result, compacted; call the tool again for full detail"}
                        b["content"] = json.dumps(small, default=str)
                    except Exception:
                        b["content"] = b["content"][:2000]
                    b["_compact"] = True
    return messages


def _clean_for_api(messages):
    out = []
    for m in messages:
        if isinstance(m["content"], list):
            out.append({"role": m["role"], "content": [{k: v for k, v in b.items() if not k.startswith("_")} for b in m["content"]]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


def llm_client(oidc_token=None):
    if llm.provider() == "gemini":
        return llm.GeminiClient(llm.gemini_key())
    import anthropic
    key = os.getenv("AI_GATEWAY_API_KEY") or oidc_token or os.getenv("VERCEL_OIDC_TOKEN")
    if not key:
        raise RuntimeError("no AI Gateway credential: on Vercel the OIDC token arrives with each request; locally set AI_GATEWAY_API_KEY")
    return anthropic.Anthropic(api_key=key, base_url=os.getenv("AI_GATEWAY_BASE_URL", "https://ai-gateway.vercel.sh"), max_retries=1, timeout=120)


def chat(ctx: Context, conversation_id, user_text, user, oidc_token=None, client=None):
    backend = ctx.backend
    conv = backend.get_conversation(conversation_id) or {"messages": [], "facts": {}}
    tb = ctx.toolbox(conversation_id, conv["facts"])
    messages = conv["messages"] + [{"role": "user", "content": user_text, "_by": user, "_at": datetime.now(IST).isoformat(timespec="seconds")}]
    dataset = ctx.state["dataset"]
    dynamic = (f"Today is {datetime.now(IST).date()} (IST). The user is {user}. data_version={ctx.state['version']}. "
               f"Dataset: {dataset['name']}{' (ORIGINAL)' if dataset['sha'] == ORIGINAL_SHA else ' (CHANGED by a user upload)'}. "
               f"{len([n for n in ctx.store.edit_notes if 'error' not in n])} app edits are applied on top (describe_data lists them). "
               f"The data covers {pd.Timestamp(ctx.store.event.history_start).date()} to {ctx.store.default_as_of()}; 'latest' means as_of {ctx.store.default_as_of()}.")
    system = [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}, {"type": "text", "text": dynamic}]
    client = client or llm_client(oidc_token)
    trace, pendings, retried, text = [], [], False, ""
    t0 = time.time()
    for step in range(MAX_STEPS + 1):
        hist = _compact_old(messages)
        resp = client.messages.create(model=MODEL, max_tokens=2500, system=system, tools=TOOL_SCHEMAS,
                                      messages=hist if isinstance(client, llm.GeminiClient) else _clean_for_api(hist))
        blocks = _blocks(resp.content)
        messages.append({"role": "assistant", "content": blocks})
        uses = [b for b in blocks if b["type"] == "tool_use"]
        if resp.stop_reason == "tool_use" and uses and step < MAX_STEPS:
            results = []
            for u in uses:
                t1 = time.time()
                out = tb.call(u["name"], u["input"], user="assistant")
                trace.append({"tool": u["name"], "args": u["input"], "ms": int((time.time() - t1) * 1000),
                              "error": out.get("error"), "fact_ids": [f["id"] for f in out.get("facts", [])][:40]})
                if out.get("pending_action_id"):
                    pendings.append({"id": out["pending_action_id"], "kind": "create_task" if u["name"] == "propose_task" else "update_task",
                                     "preview": out["preview"]})
                s = json.dumps(out, default=str)
                if len(s) > 40000:
                    s = s[:40000] + '..."} [truncated: narrow the query]'
                results.append({"type": "tool_result", "tool_use_id": u["id"], "content": s, "is_error": bool(out.get("error"))})
            messages.append({"role": "user", "content": results})
            continue
        text = "\n".join(b["text"] for b in blocks if b["type"] == "text").strip()
        if uses:                         # step limit hit mid tool use: never store a dangling tool_use
            text = text or "I ran out of tool steps before finishing. Ask a narrower question and I'll continue."
            messages[-1]["content"] = [{"type": "text", "text": text}]
        g = guard.check(text, tb.facts_seen, user_text)
        if not g["grounded"] and not retried and step < MAX_STEPS:
            retried = True
            messages.append({"role": "user", "_internal": True, "content":
                             "[grounding check from the app, not the user] These numbers in your reply do not match any tool result in this "
                             f"conversation: {', '.join(g['ungrounded_numbers'][:10])}. Fetch them with a tool and cite the fact id, or remove them. "
                             "Then give your full answer again."})
            continue
        break
    g = guard.check(text, tb.facts_seen, user_text)
    cited = sorted(set(re.findall(r"F-[0-9a-f]{8}", text)))
    facts_out = {fid: tb.facts_seen[fid] for fid in cited if fid in tb.facts_seen}
    messages[-1]["_meta"] = {"grounding": g, "retried": retried, "trace": trace, "pending": pendings, "ms": int((time.time() - t0) * 1000)}
    # keep the stored fact map bounded
    facts = tb.facts_seen
    if len(facts) > 3000:
        facts = dict(list(facts.items())[-3000:])
    backend.save_conversation(conversation_id, messages, facts)
    backend.log(user, "chat", {"conversation_id": conversation_id, "question": user_text[:300], "tools": [t["tool"] for t in trace],
                               "grounded": g["grounded"], "pending": [p["id"] for p in pendings]})
    return {"conversation_id": conversation_id, "reply": text, "trace": trace, "pending": pendings, "grounding": g,
            "retried": retried, "facts": facts_out, "model": MODEL, "data_version": ctx.state["version"],
            "ms": int((time.time() - t0) * 1000)}


def history_for_ui(conv):
    """Turn a stored conversation into what the chat panel shows (no tool payloads, no internal turns)."""
    if not conv:
        return []
    out = []
    for m in conv["messages"]:
        if m["role"] == "user" and isinstance(m["content"], str) and not m.get("_internal"):
            out.append({"role": "user", "text": m["content"]})
        elif m["role"] == "assistant" and m.get("_meta") is not None:
            text = "\n".join(b["text"] for b in m["content"] if b["type"] == "text")
            cited = sorted(set(re.findall(r"F-[0-9a-f]{8}", text)))
            out.append({"role": "assistant", "text": text, **m["_meta"],
                        "facts": {f: conv["facts"].get(f) for f in cited if f in conv["facts"]}})
    return out
