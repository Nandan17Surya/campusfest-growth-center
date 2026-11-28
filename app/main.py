"""CampusFest Growth Center: FastAPI app (Vercel Python function + static UI in public/)."""
from __future__ import annotations
import base64, hashlib, json, os, re, uuid
from datetime import datetime
import pandas as pd
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, FileResponse, Response

import engine
import extensions  # noqa: F401  (adds the calculate tool)
from backend import make_backend, SupabaseBackend, IST

app = FastAPI(title="CampusFest Growth Center", docs_url="/api/docs", openapi_url="/api/openapi.json")
backend = make_backend()
PUBLIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public")
DAILY_CHAT_LIMIT = int(os.getenv("CHAT_DAILY_LIMIT", "400"))


def who(req: Request) -> str:
    u = re.sub(r"[^\w .@-]", "", req.headers.get("x-user", "") or "")[:40].strip()
    return u or "guest"


def ctx() -> engine.Context:
    return engine.Context(backend)


@app.exception_handler(ValueError)
async def _val(_, e):
    return JSONResponse({"error": str(e)}, status_code=400)


@app.exception_handler(RuntimeError)
async def _rt(_, e):
    return JSONResponse({"error": str(e)}, status_code=502)


# ------------------------------------------------------------------ state
@app.get("/api/health")
def health():
    return {"ok": True, "storage": "supabase" if isinstance(backend, SupabaseBackend) else "sqlite (local, not persistent on Vercel)",
            "model": engine.MODEL, "llm_provider": engine.llm.provider()}


@app.get("/api/state")
def state():
    c = ctx()
    st = c.store
    T = st.t["Targets"].sort_values("effective_at")
    return json.loads(json.dumps({
        "version": c.state["version"], "dataset": c.state["dataset"], "datasets": c.state["datasets"],
        "is_original": c.sha == engine.ORIGINAL_SHA, "original_sha": engine.ORIGINAL_SHA,
        "campaigns": engine.campaign_rows(c), "team": st.owner_roster | dict(zip(st.t["Campaigns"].owner_id, st.t["Campaigns"].owner_name)),
        "targets": T.astype(object).where(T.notna(), None).to_dict("records"),
        "edits": [{**e, "summary": engine.summarize_edit(e["kind"], e["payload"])} for e in c.state["edits"]],
        "edit_notes": st.edit_notes, "ingest_report": st.ingest_report,
        "history_start": str(pd.Timestamp(st.event.history_start).date()), "history_end": str(st.default_as_of()),
        "event_starts_at": str(st.event.event_starts_at), "today": str(datetime.now(IST).date()),
        "storage": health()["storage"], "model": engine.MODEL, "statuses": engine.STATUSES,
        "ideas": [{k: i.get(k) for k in ("id", "name", "owner_name", "extra_attendees", "inr_per_extra", "when", "campaign_id")} for i in c.plan["ideas"]],
        "plan_budget_extra":{k: v for k, v in c.plan["budget"].items() if k in ("SHUTTLE", "NOSHOW")},
    }, default=str))


@app.get("/api/dashboard")
def dashboard(as_of: str | None = None):
    return engine.dashboard(ctx(), as_of or None)


# ------------------------------------------------------------------ campaign manager (edits update analytics)
def _owner_ok(c, oid):
    if oid not in (c.store.owner_roster | dict(zip(c.store.t["Campaigns"].owner_id, c.store.t["Campaigns"].owner_name))):
        raise ValueError(f"unknown owner {oid}")


@app.patch("/api/campaigns/{cid}")
async def edit_campaign(cid: str, req: Request):
    body = await req.json()
    c = ctx()
    if cid not in set(c.store.t["Campaigns"].campaign_id):
        raise HTTPException(404, f"unknown campaign {cid}")
    allowed = {"owner_id", "status", "planned_start_at", "planned_end_at", "budget_2026_inr", "campaign_name", "objective", "target_audience"}
    fields = {k: v for k, v in body.items() if k in allowed}
    if not fields:
        raise ValueError("nothing to change")
    if "owner_id" in fields:
        _owner_ok(c, fields["owner_id"])
    if "status" in fields and fields["status"] not in engine.STATUSES:
        raise ValueError("status must be active, paused or stopped")
    if "budget_2026_inr" in fields and fields["budget_2026_inr"] not in (None, ""):
        if float(fields["budget_2026_inr"]) < 0:
            raise ValueError("budget can't be negative")
    eid = backend.add_edit(c.sha, "campaign_update", {"campaign_id": cid, "fields": fields}, who(req))
    return {"ok": True, "edit_id": eid}


@app.post("/api/campaigns")
async def add_campaign(req: Request):
    b = await req.json()
    c = ctx()
    cid = (b.get("campaign_id") or "").strip().upper()
    if not re.fullmatch(r"C\d{2,3}", cid):
        raise ValueError("campaign_id must look like C08")
    if cid in set(c.store.t["Campaigns"].campaign_id):
        raise ValueError(f"{cid} already exists")
    if not b.get("campaign_name") or not b.get("channel"):
        raise ValueError("name and channel are required")
    _owner_ok(c, b.get("owner_id"))
    p = {k: b.get(k) for k in ("campaign_name", "channel", "owner_id", "target_audience", "objective", "planned_start_at", "planned_end_at", "budget_2026_inr")}
    p["campaign_id"] = cid
    eid = backend.add_edit(c.sha, "campaign_add", p, who(req))
    return {"ok": True, "edit_id": eid}


@app.post("/api/spend")
async def add_spend(req: Request):
    b = await req.json()
    c = ctx()
    if b.get("campaign_id") not in set(c.store.t["Campaigns"].campaign_id):
        raise ValueError("unknown campaign")
    d = pd.Timestamp(b.get("activity_date"))
    ev = c.store.event
    if not (pd.Timestamp(ev.history_start) <= d <= pd.Timestamp(ev.history_end)):
        raise ValueError(f"date must be inside the data window {pd.Timestamp(ev.history_start).date()} to {pd.Timestamp(ev.history_end).date()}")
    p = {k: b.get(k) for k in ("campaign_id", "activity_date", "marketing_spend_inr", "impressions", "clicks", "reported_reach", "landing_page_sessions", "registration_starts", "platform")}
    for k in ("marketing_spend_inr", "impressions", "clicks", "reported_reach", "landing_page_sessions", "registration_starts"):
        p[k] = float(p[k]) if p.get(k) not in (None, "") else 0
        if k != "marketing_spend_inr" and p[k] < 0:
            raise ValueError(f"{k} can't be negative")
    eid = backend.add_edit(c.sha, "spend_add", p, who(req))
    return {"ok": True, "edit_id": eid}


@app.post("/api/targets")
async def add_target(req: Request):
    b = await req.json()
    c = ctx()
    p = {"effective_at": str(pd.Timestamp(b["effective_at"])), "target_version": (b.get("target_version") or "")[:80] or None}
    for k in ("identified_external_people_goal", "registration_goal", "unique_external_visitors_goal", "marketing_budget_inr"):
        v = int(float(b[k]))
        if v <= 0:
            raise ValueError(f"{k} must be positive")
        p[k] = v
    eid = backend.add_edit(c.sha, "target_add", p, who(req))
    return {"ok": True, "edit_id": eid}


@app.post("/api/edits/{eid}/{op}")
def toggle_edit(eid: int, op: str, req: Request):
    if op not in ("undo", "redo"):
        raise HTTPException(404)
    backend.set_edit_active(eid, op == "redo", who(req))
    return {"ok": True}


# ------------------------------------------------------------------ datasets (changed data)
@app.post("/api/dataset")
async def upload_dataset(req: Request):
    data = await req.body()
    if len(data) > 8_000_000:
        raise ValueError("file too large (8 MB max)")
    if not data:
        raise ValueError("the file is empty")
    raw = engine.parse_xlsx(data)            # validates sheets/columns; raises ValueError with the problems
    from growth_data import Store
    try:
        st = Store.from_tables(raw)
        st.snapshot().totals()               # make sure the metric layer can run on it
    except Exception as e:                   # right shape, unreadable values (text in a number or date column, etc.)
        raise ValueError(f"the sheets and columns are right, but some values could not be read "
                         f"({e.__class__.__name__}: {str(e)[:200]}). Check that dates, numbers and ids are in the same format as the original.")
    sha = hashlib.sha256(data).hexdigest()
    name = re.sub(r"[^\w .()-]", "", req.headers.get("x-filename", "uploaded.xlsx"))[:80] or "uploaded.xlsx"
    backend.put_dataset(sha, name, base64.b64encode(data).decode(), who(req), activate=True)
    return {"ok": True, "sha": sha, "ingest_report": st.ingest_report}


@app.post("/api/dataset/activate/{sha}")
def activate(sha: str, req: Request):
    if not backend.activate_dataset(sha, who(req)):
        raise HTTPException(404, "unknown dataset")
    return {"ok": True}


@app.get("/api/dataset/original.xlsx")
def download_original():
    ctx()                                    # makes sure the original is stored (first run seeds it)
    b64 = backend.get_dataset_b64(engine.ORIGINAL_SHA)
    if not b64:
        raise HTTPException(404, "the original dataset is not stored yet")
    data = base64.b64decode(b64)
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="Attendee_Dataset_original.xlsx"'})


@app.get("/api/dataset/current.xlsx")
def download_current():
    c = ctx()
    data = base64.b64decode(backend.get_dataset_b64(c.sha))
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="growth_center_dataset.xlsx"'})


# ------------------------------------------------------------------ tasks
TASK_FIELDS = {"title", "owner_id", "due_date", "campaign_id", "status", "rationale", "success_metric", "priority"}
TASK_STATUSES = {"open", "in_progress", "done", "cancelled"}


def _task_check(c, t):
    if "title" in t and not (t["title"] or "").strip():
        raise ValueError("title is required")
    if t.get("owner_id"):
        _owner_ok(c, t["owner_id"])
    if t.get("campaign_id") and t["campaign_id"] not in set(c.store.t["Campaigns"].campaign_id):
        raise ValueError("unknown campaign")
    if t.get("status") and t["status"] not in TASK_STATUSES:
        raise ValueError("bad status")
    if t.get("due_date"):
        t["due_date"] = str(pd.Timestamp(t["due_date"]).date())
    if "title" in t:
        t["title"] = t["title"].strip()[:140]


@app.get("/api/tasks")
def tasks():
    return {"tasks": backend.get_state()["tasks"]}


@app.post("/api/tasks")
async def create_task(req: Request):
    b = await req.json()
    c = ctx()
    t = {k: v for k, v in b.items() if k in TASK_FIELDS | {"linked_fact_ids", "source"}}
    _task_check(c, t)
    if not t.get("title") or not t.get("owner_id"):
        raise ValueError("title and owner are required")
    t["owner_name"] = c.toolbox()._owners().get(t["owner_id"])
    t.setdefault("source", "manual")
    return {"ok": True, "task": backend.create_task(t, who(req))}


@app.patch("/api/tasks/{tid}")
async def update_task(tid: str, req: Request):
    b = await req.json()
    c = ctx()
    ch = {k: v for k, v in b.items() if k in TASK_FIELDS}
    _task_check(c, ch)
    if "owner_id" in ch:
        ch["owner_name"] = c.toolbox()._owners().get(ch["owner_id"])
    t = backend.update_task(tid, ch, who(req))
    if not t:
        raise HTTPException(404, "no such task")
    return {"ok": True, "task": t}


# ------------------------------------------------------------------ copilot
@app.post("/api/chat")
async def chat(req: Request):
    b = await req.json()
    msg = (b.get("message") or "").strip()
    if not msg:
        raise ValueError("empty message")
    if len(msg) > 2000:
        raise ValueError("message too long (2,000 characters max)")
    n = backend.bump_counter("chat:" + str(datetime.now(IST).date()))
    if n > DAILY_CHAT_LIMIT:
        return JSONResponse({"error": "The copilot's daily question limit for this demo is used up. The dashboard and tools still work."}, status_code=429)
    cid = b.get("conversation_id") or ("CV-" + uuid.uuid4().hex[:10])
    if not re.fullmatch(r"CV-[0-9a-f]{10}", cid):
        raise ValueError("bad conversation id")
    conv = backend.get_conversation(cid)
    if conv and sum(1 for m in conv["messages"] if m["role"] == "user" and isinstance(m["content"], str)) >= 40:
        raise ValueError("this conversation is long; start a new one")
    try:
        return engine.chat(ctx(), cid, msg, who(req), oidc_token=req.headers.get("x-vercel-oidc-token"))
    except Exception as e:
        name = e.__class__.__name__
        if name in ("APIStatusError", "APIConnectionError", "AuthenticationError", "PermissionDeniedError", "RateLimitError",
                    "BadRequestError", "InternalServerError", "APITimeoutError", "NotFoundError") or isinstance(e, RuntimeError):
            return JSONResponse({"error": f"The AI model could not be reached ({name}: {str(e)[:200]}). The dashboard, task manager and tool explorer still work.",
                                 "conversation_id": cid}, status_code=502)
        raise


@app.get("/api/chat/{cid}")
def chat_history(cid: str):
    return {"conversation_id": cid, "turns": engine.history_for_ui(backend.get_conversation(cid))}


@app.post("/api/pending/{pid}/{op}")
def pending(pid: str, op: str, req: Request):
    """The ONLY path from a copilot draft to a saved change: a person pressing Confirm."""
    user = who(req)
    if op == "reject":
        backend.reject_pending(pid, user)
        return {"ok": True}
    if op != "confirm":
        raise HTTPException(404)
    row, err = backend.claim_pending(pid, user)
    if err:
        return JSONResponse({"ok": False, "error": err}, status_code=409)
    p = row["payload"]
    if row["kind"] == "create_task":
        t = {k: p.get(k) for k in ("title", "owner_id", "owner_name", "due_date", "campaign_id", "rationale", "linked_fact_ids", "success_metric")}
        t.update(source="copilot", pending_action_id=pid, status="open")
        return {"ok": True, "task": backend.create_task(t, user, action="task_create_confirmed")}
    t = backend.update_task(p["task_id"], p["changes"], user, action="task_update_confirmed")
    return {"ok": bool(t), "task": t}


# ------------------------------------------------------------------ tool explorer + audit
@app.get("/api/tools")
def tool_list():
    return {"tools": [s for s in engine.TOOL_SCHEMAS if s["name"] in engine.READ_TOOLS]}


@app.post("/api/tools/{name}")
async def run_tool(name: str, req: Request):
    if name not in engine.READ_TOOLS:
        raise HTTPException(403, "only read-only tools can be run here")
    args = await req.json() if (await req.body()) else {}
    out = ctx().toolbox().call(name, args, user=who(req))
    return json.loads(json.dumps(out, default=str))


@app.get("/api/audit")
def audit(n: int = 60):
    return {"audit": backend.recent_audit(min(max(n, 1), 200))}


# ------------------------------------------------------------------ test hooks (only when GC_TEST_TOKEN is set; used to run the test bank against the live app)
def _test_guard(token):
    want = os.getenv("GC_TEST_TOKEN")
    if not want or not token or len(token) < 24 or token != want:
        raise HTTPException(404)


@app.get("/api/_test/chat")
def test_chat(token: str, q: str, request: Request, cid: str | None = None):
    _test_guard(token)
    cid = cid or ("CV-" + uuid.uuid4().hex[:10])
    try:
        return engine.chat(ctx(), cid, q, "test-runner", oidc_token=request.headers.get("x-vercel-oidc-token"))
    except Exception as e:
        return JSONResponse({"error": f"{e.__class__.__name__}: {str(e)[:500]}", "conversation_id": cid}, status_code=502)


@app.get("/api/_test/models")
def test_models(token: str, ping: str | None = None, effort: str | None = None):
    _test_guard(token)
    import llm
    if ping:
        return {"pings": llm.ping_models(ping.split(","), effort=effort)}
    return {"provider": llm.provider(), "model": engine.MODEL, **(llm.list_gemini_models() if llm.provider() == "gemini" else {})}


@app.get("/api/_test/pending")
def test_pending(token: str, pid: str, op: str, request: Request):
    _test_guard(token)
    return pending(pid, op, request)


# ------------------------------------------------------------------ static (local dev; on Vercel public/ is served by the CDN)
@app.get("/")
def index():
    return FileResponse(os.path.join(PUBLIC, "index.html"))


@app.get("/{path:path}")
def static(path: str):
    f = os.path.normpath(os.path.join(PUBLIC, path))
    if f.startswith(PUBLIC) and os.path.isfile(f):
        return FileResponse(f)
    raise HTTPException(404)
