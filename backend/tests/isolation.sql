begin;
set local role authenticated;
select set_config('request.jwt.claim.sub','11111111-1111-4111-8111-111111111111',true);
insert into public.office_projects(topic) values('Owner A');
update public.office_projects set topic='Owner A revised' where topic='Owner A';
do $$begin
 if (select count(*) from public.office_projects)<>1 then raise exception 'A project count';end if;
 if (select count(*) from public.office_revisions)<>2 then raise exception 'Revision count';end if;
 begin update public.office_projects set owner_id='22222222-2222-4222-8222-222222222222';raise exception 'owner change allowed';exception when insufficient_privilege then null;end;
 begin insert into public.office_jobs(project_id,owner_id,status,input_revision,mode) select id,owner_id,'succeeded',revision,'llm' from public.office_projects;raise exception 'job forge allowed';exception when insufficient_privilege then null;end;
 begin delete from public.office_revisions;raise exception 'revision delete allowed';exception when insufficient_privilege then null;end;
end$$;
select set_config('request.jwt.claim.sub','22222222-2222-4222-8222-222222222222',true);
do $$begin
 if exists(select 1 from public.office_projects) or exists(select 1 from public.office_revisions) then raise exception 'B sees A';end if;
 update public.office_projects set topic='tamper';if found then raise exception 'B edited A';end if;
 delete from public.office_projects;if found then raise exception 'B deleted A';end if;
end$$;
insert into public.office_projects(topic) values('Owner B');
do $$begin if (select count(*) from public.office_projects)<>1 then raise exception 'B project count';end if;end$$;
set local role anon;
do $$begin begin perform * from public.office_projects;raise exception 'anon access allowed';exception when insufficient_privilege then null;end;end$$;
rollback;
