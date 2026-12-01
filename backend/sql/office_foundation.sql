begin;
create schema if not exists office_private;
revoke all on schema office_private from public, anon, authenticated;
create table public.office_projects(
 id uuid primary key default gen_random_uuid(),
 owner_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
 topic text not null default '' check(char_length(topic)<=180),
 kind text not null default 'journalism' check(kind in ('journalism','academic','brief')),
 sources jsonb not null default '[]'::jsonb check(jsonb_typeof(sources)='array' and jsonb_array_length(sources)<=12 and octet_length(sources::text)<=220000),
 draft text not null default '' check(octet_length(draft)<=220000),
 notes jsonb not null default '[]'::jsonb check(jsonb_typeof(notes)='array' and octet_length(notes::text)<=48000),
 checks jsonb not null default '[]'::jsonb check(jsonb_typeof(checks)='array' and octet_length(checks::text)<=48000),
 status text not null default 'draft' check(status in ('draft','awaiting_approval','manual_review','approved','rejected')),
 revision integer not null default 1 check(revision>0),
 created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create index office_projects_owner_updated on public.office_projects(owner_id,updated_at desc);
create table public.office_revisions(
 project_id uuid not null references public.office_projects(id) on delete cascade,
 revision integer not null,
 owner_id uuid not null references auth.users(id) on delete cascade,
 snapshot jsonb not null,
 created_at timestamptz not null default now(),
 primary key(project_id,revision)
);
create index office_revisions_owner on public.office_revisions(owner_id,project_id);
-- These worker-owned tables intentionally have no authenticated write grants.
create table public.office_jobs(
 id uuid primary key default gen_random_uuid(), project_id uuid not null references public.office_projects(id) on delete cascade,
 owner_id uuid not null references auth.users(id) on delete cascade,
 status text not null check(status in ('queued','running','succeeded','failed','cancelled','awaiting_approval')),
 input_revision integer not null check(input_revision>0), mode text not null check(mode in ('rule_based','llm')),
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create index office_jobs_owner_project on public.office_jobs(owner_id,project_id,created_at desc);
create table public.office_job_events(
 id uuid primary key default gen_random_uuid(), job_id uuid not null references public.office_jobs(id) on delete cascade,
 owner_id uuid not null references auth.users(id) on delete cascade,
 agent text not null check(agent in ('atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris')),
 status text not null check(status in ('queued','running','completed','failed','skipped')),
 message text not null default '' check(char_length(message)<=4000), created_at timestamptz not null default now()
);
create index office_events_owner_job on public.office_job_events(owner_id,job_id,created_at);
alter table public.office_projects enable row level security;
alter table public.office_revisions enable row level security;
alter table public.office_jobs enable row level security;
alter table public.office_job_events enable row level security;
revoke all on public.office_projects,public.office_revisions,public.office_jobs,public.office_job_events from public,anon,authenticated;
grant select,delete on public.office_projects to authenticated;
grant insert(topic,kind,sources,draft,notes,checks,status) on public.office_projects to authenticated;
grant update(topic,kind,sources,draft,notes,checks,status) on public.office_projects to authenticated;
grant select on public.office_revisions,public.office_jobs,public.office_job_events to authenticated;
grant all on public.office_projects,public.office_revisions,public.office_jobs,public.office_job_events to service_role;
create policy office_projects_read on public.office_projects for select to authenticated using ((select auth.uid())=owner_id);
create policy office_projects_create on public.office_projects for insert to authenticated with check ((select auth.uid())=owner_id);
create policy office_projects_update on public.office_projects for update to authenticated using ((select auth.uid())=owner_id) with check ((select auth.uid())=owner_id);
create policy office_projects_delete on public.office_projects for delete to authenticated using ((select auth.uid())=owner_id);
create policy office_revisions_read on public.office_revisions for select to authenticated using ((select auth.uid())=owner_id);
create policy office_jobs_read on public.office_jobs for select to authenticated using ((select auth.uid())=owner_id and exists(select 1 from public.office_projects p where p.id=project_id and p.owner_id=(select auth.uid())));
create policy office_events_read on public.office_job_events for select to authenticated using ((select auth.uid())=owner_id and exists(select 1 from public.office_jobs j where j.id=job_id and j.owner_id=(select auth.uid())));
create function office_private.project_version() returns trigger language plpgsql set search_path=pg_catalog as $$
begin
 if new.owner_id<>old.owner_id or new.id<>old.id then raise exception 'immutable owner/id'; end if;
 new.revision=old.revision+1;new.updated_at=now();return new;
end $$;
create trigger office_project_version before update on public.office_projects for each row execute function office_private.project_version();
create function office_private.record_revision() returns trigger language plpgsql security definer set search_path=pg_catalog as $$
begin
 if auth.uid() is not null and auth.uid()<>new.owner_id then raise exception 'not owner';end if;
 insert into public.office_revisions(project_id,revision,owner_id,snapshot)
 values(new.id,new.revision,new.owner_id,to_jsonb(new)-'owner_id');
 return new;
end $$;
revoke all on function office_private.project_version(),office_private.record_revision() from public,anon,authenticated;
create trigger office_project_snapshot after insert or update on public.office_projects for each row execute function office_private.record_revision();
commit;
