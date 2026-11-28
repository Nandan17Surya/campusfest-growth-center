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
