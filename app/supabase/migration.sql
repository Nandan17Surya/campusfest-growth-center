-- CampusFest Growth Center: Supabase schema.
-- Tables live in a private schema (gc) that the REST API does not expose.
-- The app server reaches them only through the gc_* functions below
-- (security definer, fixed search_path). The key the server uses is kept in a
-- server-side environment variable and never sent to the browser.

create schema if not exists gc;
revoke all on schema gc from public, anon, authenticated;

create table if not exists gc.meta (k text primary key, v bigint not null);
insert into gc.meta values ('version', 0) on conflict do nothing;

create table if not exists gc.datasets (
  sha text primary key, name text not null, by text, at timestamptz default now(),
  b64 text not null, active boolean not null default false);

create table if not exists gc.edits (
  id bigserial primary key, dataset_sha text not null references gc.datasets(sha),
  kind text not null check (kind in ('campaign_update','campaign_add','spend_add','target_add')),
  payload jsonb not null, by text, at timestamptz default now(), active boolean not null default true);

create sequence if not exists gc.task_seq;
create table if not exists gc.tasks (task_id text primary key, body jsonb not null, at timestamptz default now());

create table if not exists gc.pending (
  id text primary key, kind text not null check (kind in ('create_task','update_task')), payload jsonb not null,
  conversation_id text, status text not null default 'awaiting_user', expires timestamptz not null,
  by text, at timestamptz default now());

create table if not exists gc.audit (id bigserial primary key, at timestamptz default now(), by text, action text, detail jsonb);
create table if not exists gc.conversations (id text primary key, messages jsonb not null, facts jsonb not null, at timestamptz default now());
create table if not exists gc.counters (k text primary key, n bigint not null);

alter table gc.meta enable row level security;
alter table gc.datasets enable row level security;
alter table gc.edits enable row level security;
alter table gc.tasks enable row level security;
alter table gc.pending enable row level security;
alter table gc.audit enable row level security;
alter table gc.conversations enable row level security;
alter table gc.counters enable row level security;

-- helpers -------------------------------------------------------------------
create or replace function gc._bump() returns void language sql security definer set search_path = gc, pg_temp as
$$ update gc.meta set v = v + 1 where k = 'version' $$;

create or replace function gc._log(p_by text, p_action text, p_detail jsonb) returns void language sql security definer set search_path = gc, pg_temp as
$$ insert into gc.audit(by, action, detail) values (p_by, p_action, p_detail) $$;

-- state ---------------------------------------------------------------------
create or replace function public.gc_state() returns jsonb language plpgsql security definer set search_path = gc, pg_temp as $$
declare v_sha text;
begin
  select sha into v_sha from gc.datasets where active limit 1;
  return jsonb_build_object(
    'version', (select v from gc.meta where k = 'version'),
    'dataset', (select jsonb_build_object('sha', sha, 'name', name, 'by', by, 'at', at) from gc.datasets where sha = v_sha),
    'datasets', coalesce((select jsonb_agg(jsonb_build_object('sha', sha, 'name', name, 'by', by, 'at', at, 'active', active) order by at) from gc.datasets), '[]'::jsonb),
    'edits', coalesce((select jsonb_agg(jsonb_build_object('id', id, 'kind', kind, 'payload', payload, 'by', by, 'at', at, 'active', active) order by id)
                       from gc.edits where dataset_sha = v_sha), '[]'::jsonb),
    'tasks', coalesce((select jsonb_agg(body order by task_id) from gc.tasks), '[]'::jsonb));
end $$;

-- datasets ------------------------------------------------------------------
create or replace function public.gc_dataset_b64(p_sha text) returns text language sql security definer set search_path = gc, pg_temp as
$$ select b64 from gc.datasets where sha = p_sha $$;

create or replace function public.gc_put_dataset(p_sha text, p_name text, p_b64 text, p_by text, p_activate boolean) returns void
language plpgsql security definer set search_path = gc, pg_temp as $$
begin
  if p_sha !~ '^[0-9a-f]{64}$' then raise exception 'bad sha'; end if;
  insert into gc.datasets(sha, name, by, b64) values (p_sha, left(p_name, 120), left(p_by, 40), p_b64) on conflict (sha) do nothing;
  -- Supabase's safeupdate guard rejects an UPDATE with no WHERE clause, so touch only the rows that change
  if p_activate then update gc.datasets set active = (sha = p_sha) where active is distinct from (sha = p_sha); end if;
  perform gc._bump();
  perform gc._log(p_by, case when p_activate then 'dataset_upload' else 'dataset_store' end, jsonb_build_object('sha', p_sha, 'name', p_name));
end $$;

create or replace function public.gc_activate_dataset(p_sha text, p_by text) returns boolean
language plpgsql security definer set search_path = gc, pg_temp as $$
begin
  if not exists (select 1 from gc.datasets where sha = p_sha) then return false; end if;
  update gc.datasets set active = (sha = p_sha) where active is distinct from (sha = p_sha);
  perform gc._bump();
  perform gc._log(p_by, 'dataset_activate', jsonb_build_object('sha', p_sha));
  return true;
end $$;

-- edits ---------------------------------------------------------------------
create or replace function public.gc_add_edit(p_dataset_sha text, p_kind text, p_payload jsonb, p_by text) returns bigint
language plpgsql security definer set search_path = gc, pg_temp as $$
declare v_id bigint;
begin
  insert into gc.edits(dataset_sha, kind, payload, by) values (p_dataset_sha, p_kind, p_payload, left(p_by, 40)) returning id into v_id;
  perform gc._bump();
  perform gc._log(p_by, 'edit:' || p_kind, p_payload);
  return v_id;
end $$;

create or replace function public.gc_set_edit_active(p_id bigint, p_active boolean, p_by text) returns void
language plpgsql security definer set search_path = gc, pg_temp as $$
begin
  update gc.edits set active = p_active where id = p_id;
  perform gc._bump();
  perform gc._log(p_by, case when p_active then 'edit_redo' else 'edit_undo' end, jsonb_build_object('edit_id', p_id));
end $$;

-- tasks ---------------------------------------------------------------------
create or replace function public.gc_create_task(p_task jsonb, p_by text, p_action text) returns jsonb
language plpgsql security definer set search_path = gc, pg_temp as $$
declare v_id text; v_task jsonb;
begin
  v_id := 'T-' || lpad(nextval('gc.task_seq')::text, 4, '0');
  v_task := jsonb_build_object('status', 'open') || p_task ||
            jsonb_build_object('task_id', v_id, 'created_by', left(p_by, 40), 'created_at', now());
  insert into gc.tasks(task_id, body) values (v_id, v_task);
  perform gc._bump();
  perform gc._log(p_by, p_action, v_task);
  return v_task;
end $$;

create or replace function public.gc_update_task(p_task_id text, p_changes jsonb, p_by text, p_action text) returns jsonb
language plpgsql security definer set search_path = gc, pg_temp as $$
declare v_old jsonb; v_new jsonb;
begin
  select body into v_old from gc.tasks where task_id = p_task_id for update;
  if v_old is null then return null; end if;
  v_new := v_old || p_changes || jsonb_build_object('updated_at', now(), 'updated_by', left(p_by, 40));
  update gc.tasks set body = v_new, at = now() where task_id = p_task_id;
  perform gc._bump();
  perform gc._log(p_by, p_action, jsonb_build_object('task_id', p_task_id, 'after', p_changes,
          'before', (select jsonb_object_agg(k, v_old -> k) from jsonb_object_keys(p_changes) k)));
  return v_new;
end $$;

-- pending actions: the copilot drafts, only a person's Confirm commits -----
create or replace function public.gc_create_pending(p_kind text, p_payload jsonb, p_conversation_id text, p_ttl_min int) returns text
language plpgsql security definer set search_path = gc, pg_temp as $$
declare v_id text := 'PA-' || substr(md5(random()::text || clock_timestamp()::text), 1, 8);
begin
  insert into gc.pending(id, kind, payload, conversation_id, expires, by)
  values (v_id, p_kind, p_payload, p_conversation_id, now() + make_interval(mins => least(greatest(p_ttl_min, 1), 60)), 'assistant');
  perform gc._log('assistant', 'propose:' || p_kind, jsonb_build_object('pending_action_id', v_id) || p_payload);
  return v_id;
end $$;

create or replace function public.gc_get_pending(p_id text) returns jsonb language sql security definer set search_path = gc, pg_temp as
$$ select to_jsonb(p) from gc.pending p where id = p_id $$;

create or replace function public.gc_claim_pending(p_id text, p_by text) returns jsonb
language plpgsql security definer set search_path = gc, pg_temp as $$
declare r gc.pending;
begin
  select * into r from gc.pending where id = p_id for update;
  if r.id is null or r.status <> 'awaiting_user' then
    return jsonb_build_object('error', 'no such pending action (already confirmed, rejected or unknown)');
  end if;
  if r.expires < now() then
    update gc.pending set status = 'expired' where id = p_id;
    return jsonb_build_object('error', 'this draft expired after 15 minutes; ask the copilot again');
  end if;
  update gc.pending set status = 'confirmed', by = left(p_by, 40) where id = p_id;
  perform gc._log(p_by, 'confirm', jsonb_build_object('pending_action_id', p_id));
  return jsonb_build_object('row', to_jsonb(r));
end $$;

create or replace function public.gc_reject_pending(p_id text, p_by text) returns void
language plpgsql security definer set search_path = gc, pg_temp as $$
begin
  update gc.pending set status = 'rejected', by = left(p_by, 40) where id = p_id and status = 'awaiting_user';
  perform gc._log(p_by, 'reject', jsonb_build_object('pending_action_id', p_id));
end $$;

-- audit, chat, counters -------------------------------------------------------
create or replace function public.gc_log(p_by text, p_action text, p_detail jsonb) returns void
language sql security definer set search_path = gc, pg_temp as
$$ select gc._log(left(p_by, 40), left(p_action, 60), p_detail) $$;

create or replace function public.gc_recent_audit(p_n int) returns jsonb language sql security definer set search_path = gc, pg_temp as
$$ select coalesce(jsonb_agg(to_jsonb(a) order by a.id desc), '[]'::jsonb)
   from (select * from gc.audit order by id desc limit least(greatest(p_n, 1), 200)) a $$;

create or replace function public.gc_get_conversation(p_id text) returns jsonb language sql security definer set search_path = gc, pg_temp as
$$ select jsonb_build_object('messages', messages, 'facts', facts) from gc.conversations where id = p_id $$;

create or replace function public.gc_save_conversation(p_id text, p_messages jsonb, p_facts jsonb) returns void
language sql security definer set search_path = gc, pg_temp as
$$ insert into gc.conversations(id, messages, facts) values (p_id, p_messages, p_facts)
   on conflict (id) do update set messages = excluded.messages, facts = excluded.facts, at = now() $$;

create or replace function public.gc_bump_counter(p_key text) returns bigint language sql security definer set search_path = gc, pg_temp as
$$ insert into gc.counters values (p_key, 1) on conflict (k) do update set n = gc.counters.n + 1 returning n $$;

-- only the server's role may call these
do $$
declare f text;
begin
  for f in select p.oid::regprocedure::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'public' and p.proname like 'gc\_%' loop
    execute format('revoke all on function %s from public', f);
    execute format('grant execute on function %s to anon, authenticated, service_role', f);
  end loop;
  for f in select p.oid::regprocedure::text from pg_proc p join pg_namespace n on n.oid = p.pronamespace
           where n.nspname = 'gc' loop
    execute format('revoke all on function %s from public', f);
  end loop;
end $$;
