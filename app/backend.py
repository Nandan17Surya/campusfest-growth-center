"""Persistence for the Growth Center.

Two backends with the same interface:
  SQLiteBackend    local development and tests (a file on disk)
  SupabaseBackend  production: Supabase Postgres, reached only through the
                   security-definer RPC functions in supabase/migration.sql.
                   The key lives in a server-side env var and never reaches the browser.

What is stored:
  datasets       uploaded xlsx files (base64) and which one is active
  edits          append-only log of data changes made in the app (campaign fields,
                 spend rows, target versions); each edit can be undone (active=false)
  tasks          the task manager
  pending        drafts the copilot proposed; only the UI's Confirm turns one into a write
  audit          every write, confirm and reject, with who did it
  conversations  chat history plus the facts the copilot has seen (for the grounding guard)
"""
from __future__ import annotations
import json, os, sqlite3, threading, uuid
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SQLiteBackend:
    def __init__(self, path: str):
        self.path = path
        self.lock = threading.Lock()
        with self._con() as c:
            c.executescript("""
            create table if not exists meta(k text primary key, v text);
            insert or ignore into meta values('version','0');
            create table if not exists datasets(sha text primary key, name text, by text, at text, b64 text, active int default 0);
            create table if not exists edits(id integer primary key autoincrement, dataset_sha text, kind text, payload text, by text, at text, active int default 1);
            create table if not exists tasks(task_id text primary key, body text, at text);
            create table if not exists task_seq(n integer primary key autoincrement, x int);
            create table if not exists pending(id text primary key, kind text, payload text, conversation_id text, status text, expires text, by text, at text);
            create table if not exists audit(id integer primary key autoincrement, at text, by text, action text, detail text);
            create table if not exists conversations(id text primary key, messages text, facts text, at text);
            create table if not exists counters(k text primary key, n int);
            """)

    def _con(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        return c

    def _bump(self, c):
        c.execute("update meta set v = cast(v as integer) + 1 where k='version'")

    def _log(self, c, by, action, detail):
        c.execute("insert into audit(at,by,action,detail) values(?,?,?,?)", (now_iso(), by, action, json.dumps(detail, default=str)))

    # ---------------------------------------------------------------- state
    def get_state(self) -> dict:
        with self._con() as c:
            v = int(c.execute("select v from meta where k='version'").fetchone()[0])
            ds = c.execute("select sha,name,by,at from datasets where active=1").fetchone()
            sha = ds["sha"] if ds else None
            edits = [dict(r) | {"payload": json.loads(r["payload"])} for r in
                     c.execute("select id,kind,payload,by,at,active from edits where dataset_sha=? order by id", (sha,))]
            tasks = [json.loads(r["body"]) for r in c.execute("select body from tasks order by task_id")]
            datasets = [dict(r) for r in c.execute("select sha,name,by,at,active from datasets order by at")]
        return {"version": v, "dataset": dict(ds) if ds else None, "datasets": datasets, "edits": edits, "tasks": tasks}

    # ---------------------------------------------------------------- datasets
    def get_dataset_b64(self, sha):
        with self._con() as c:
            r = c.execute("select b64 from datasets where sha=?", (sha,)).fetchone()
        return r["b64"] if r else None

    def put_dataset(self, sha, name, b64, by, activate=True):
        with self.lock, self._con() as c:
            c.execute("insert or ignore into datasets(sha,name,by,at,b64) values(?,?,?,?,?)", (sha, name, by, now_iso(), b64))
            if activate:
                c.execute("update datasets set active = (sha = ?)", (sha,))
            self._bump(c)
            self._log(c, by, "dataset_upload" if activate else "dataset_store", {"sha": sha, "name": name})

    def activate_dataset(self, sha, by):
        with self.lock, self._con() as c:
            if not c.execute("select 1 from datasets where sha=?", (sha,)).fetchone():
                return False
            c.execute("update datasets set active = (sha = ?)", (sha,))
            self._bump(c)
            self._log(c, by, "dataset_activate", {"sha": sha})
        return True

    # ---------------------------------------------------------------- edits
    def add_edit(self, dataset_sha, kind, payload, by):
        with self.lock, self._con() as c:
            cur = c.execute("insert into edits(dataset_sha,kind,payload,by,at) values(?,?,?,?,?)",
                            (dataset_sha, kind, json.dumps(payload, default=str), by, now_iso()))
            self._bump(c)
            self._log(c, by, "edit:" + kind, payload)
            return cur.lastrowid

    def set_edit_active(self, edit_id, active, by):
        with self.lock, self._con() as c:
            c.execute("update edits set active=? where id=?", (1 if active else 0, edit_id))
            self._bump(c)
            self._log(c, by, "edit_redo" if active else "edit_undo", {"edit_id": edit_id})

    # ---------------------------------------------------------------- tasks
    def create_task(self, task, by, action="task_create"):
        with self.lock, self._con() as c:
            n = c.execute("insert into task_seq(x) values(0)").lastrowid
            task = {**task, "task_id": f"T-{n:04d}", "created_by": by, "created_at": now_iso()}
            task.setdefault("status", "open")
            c.execute("insert into tasks values(?,?,?)", (task["task_id"], json.dumps(task, default=str), now_iso()))
            self._bump(c)
            self._log(c, by, action, task)
        return task

    def update_task(self, task_id, changes, by, action="task_update"):
        with self.lock, self._con() as c:
            r = c.execute("select body from tasks where task_id=?", (task_id,)).fetchone()
            if not r:
                return None
            t = json.loads(r["body"])
            before = {k: t.get(k) for k in changes}
            t.update(changes)
            t["updated_at"], t["updated_by"] = now_iso(), by
            c.execute("update tasks set body=?, at=? where task_id=?", (json.dumps(t, default=str), now_iso(), task_id))
            self._bump(c)
            self._log(c, by, action, {"task_id": task_id, "before": before, "after": changes})
        return t

    # ---------------------------------------------------------------- pending actions (confirm-before-write)
    def create_pending(self, kind, payload, conversation_id, ttl_min=15):
        pid = "PA-" + uuid.uuid4().hex[:8]
        exp = (datetime.now(timezone.utc) + timedelta(minutes=ttl_min)).isoformat(timespec="seconds")
        with self.lock, self._con() as c:
            c.execute("insert into pending values(?,?,?,?,?,?,?,?)",
                      (pid, kind, json.dumps(payload, default=str), conversation_id, "awaiting_user", exp, "assistant", now_iso()))
            self._log(c, "assistant", "propose:" + kind, {"pending_action_id": pid, **payload})
        return pid

    def get_pending(self, pid):
        with self._con() as c:
            r = c.execute("select * from pending where id=?", (pid,)).fetchone()
        return dict(r) | {"payload": json.loads(r["payload"])} if r else None

    def claim_pending(self, pid, by):
        """Atomically move awaiting_user -> confirmed. Returns the row, or an error string."""
        with self.lock, self._con() as c:
            r = c.execute("select * from pending where id=?", (pid,)).fetchone()
            if not r or r["status"] != "awaiting_user":
                return None, "no such pending action (already confirmed, rejected or unknown)"
            if datetime.fromisoformat(r["expires"]) < datetime.now(timezone.utc):
                c.execute("update pending set status='expired' where id=?", (pid,))
                return None, "this draft expired after 15 minutes; ask the copilot again"
            c.execute("update pending set status='confirmed', by=? where id=?", (by, pid))
            self._log(c, by, "confirm", {"pending_action_id": pid})
        return dict(r) | {"payload": json.loads(r["payload"])}, None

    def reject_pending(self, pid, by):
        with self.lock, self._con() as c:
            c.execute("update pending set status='rejected', by=? where id=? and status='awaiting_user'", (by, pid))
            self._log(c, by, "reject", {"pending_action_id": pid})

    # ---------------------------------------------------------------- audit / chat
    def log(self, by, action, detail):
        with self.lock, self._con() as c:
            self._log(c, by, action, detail)

    def recent_audit(self, n=50):
        with self._con() as c:
            return [dict(r) | {"detail": json.loads(r["detail"])} for r in
                    c.execute("select * from audit order by id desc limit ?", (n,))]

    def get_conversation(self, cid):
        with self._con() as c:
            r = c.execute("select * from conversations where id=?", (cid,)).fetchone()
        return {"messages": json.loads(r["messages"]), "facts": json.loads(r["facts"])} if r else None

    def save_conversation(self, cid, messages, facts):
        with self.lock, self._con() as c:
            c.execute("insert or replace into conversations values(?,?,?,?)",
                      (cid, json.dumps(messages, default=str), json.dumps(facts, default=str), now_iso()))

    def bump_counter(self, key) -> int:
        with self.lock, self._con() as c:
            c.execute("insert into counters values(?,1) on conflict(k) do update set n=n+1", (key,))
            return c.execute("select n from counters where k=?", (key,)).fetchone()[0]


class SupabaseBackend:
    """Same interface, over Supabase's REST endpoint. Every call is an RPC to a
    security-definer function; the tables themselves have RLS on and no policies."""

    def __init__(self, url: str, key: str):
        import httpx
        self.url = url.rstrip("/") + "/rest/v1/rpc/"
        self.http = httpx.Client(timeout=30, headers={"apikey": key, "Authorization": f"Bearer {key}",
                                                       "Content-Type": "application/json"})

    def _rpc(self, fn, **args):
        r = self.http.post(self.url + fn, content=json.dumps(args, default=str))
        if r.status_code >= 300:
            raise RuntimeError(f"supabase rpc {fn} failed: {r.status_code} {r.text[:300]}")
        return r.json() if r.content else None

    def get_state(self):
        return self._rpc("gc_state")

    def get_dataset_b64(self, sha):
        return self._rpc("gc_dataset_b64", p_sha=sha)

    def put_dataset(self, sha, name, b64, by, activate=True):
        self._rpc("gc_put_dataset", p_sha=sha, p_name=name, p_b64=b64, p_by=by, p_activate=activate)

    def activate_dataset(self, sha, by):
        return self._rpc("gc_activate_dataset", p_sha=sha, p_by=by)

    def add_edit(self, dataset_sha, kind, payload, by):
        return self._rpc("gc_add_edit", p_dataset_sha=dataset_sha, p_kind=kind, p_payload=payload, p_by=by)

    def set_edit_active(self, edit_id, active, by):
        self._rpc("gc_set_edit_active", p_id=edit_id, p_active=active, p_by=by)

    def create_task(self, task, by, action="task_create"):
        return self._rpc("gc_create_task", p_task=task, p_by=by, p_action=action)

    def update_task(self, task_id, changes, by, action="task_update"):
        return self._rpc("gc_update_task", p_task_id=task_id, p_changes=changes, p_by=by, p_action=action)

    def create_pending(self, kind, payload, conversation_id, ttl_min=15):
        return self._rpc("gc_create_pending", p_kind=kind, p_payload=payload, p_conversation_id=conversation_id, p_ttl_min=ttl_min)

    def get_pending(self, pid):
        return self._rpc("gc_get_pending", p_id=pid)

    def claim_pending(self, pid, by):
        r = self._rpc("gc_claim_pending", p_id=pid, p_by=by)
        return (r.get("row"), r.get("error")) if r else (None, "no response")

    def reject_pending(self, pid, by):
        self._rpc("gc_reject_pending", p_id=pid, p_by=by)

    def log(self, by, action, detail):
        self._rpc("gc_log", p_by=by, p_action=action, p_detail=detail)

    def recent_audit(self, n=50):
        return self._rpc("gc_recent_audit", p_n=n)

    def get_conversation(self, cid):
        return self._rpc("gc_get_conversation", p_id=cid)

    def save_conversation(self, cid, messages, facts):
        self._rpc("gc_save_conversation", p_id=cid, p_messages=messages, p_facts=facts)

    def bump_counter(self, key):
        return self._rpc("gc_bump_counter", p_key=key)


def make_backend():
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if url and key:
        return SupabaseBackend(url, key)
    path = os.getenv("GC_SQLITE", "/tmp/growth_center.sqlite3")
    return SQLiteBackend(path)
