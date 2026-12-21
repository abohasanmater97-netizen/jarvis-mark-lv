begin;

create table public.user_profiles (
 user_id uuid primary key references auth.users(id) on delete cascade,
 settings jsonb not null,
 targets jsonb not null,
 language text not null check (language in ('en','ar')),
 calendar_overrides jsonb not null,
 current_streak integer not null default 0,
 best_streak integer not null default 0,
 lifetime_days integer not null default 0,
 freeze_month text not null,
 freeze_tokens smallint not null check (freeze_tokens in (0,1)),
 updated_at timestamptz not null default now()
);

create table public.daily_logs (
 user_id uuid not null references auth.users(id) on delete cascade,
 date date not null,
 water_ml integer not null check (water_ml >= 0),
 calories numeric not null check (calories >= 0),
 protein_g numeric not null check (protein_g >= 0),
 completed_blocks jsonb not null,
 workout_done boolean not null,
 morning_sleep_hours numeric check (morning_sleep_hours between 0 and 24),
 morning_energy_1_to_5 smallint check (morning_energy_1_to_5 between 1 and 5),
 study_minutes integer not null check (study_minutes >= 0),
 notes text not null default '',
 details jsonb not null,
 updated_at timestamptz not null default now(),
 primary key(user_id,date)
);

create table public.workout_sessions (
 user_id uuid not null references auth.users(id) on delete cascade,
 date date not null,
 split_day smallint not null check (split_day between 1 and 7),
 exercises_json jsonb not null,
 completed_at timestamptz,
 prs_hit_json jsonb not null default '[]',
 updated_at timestamptz not null default now(),
 primary key(user_id,date)
);

-- Preserve multiple dated check-ins in a month. Deletions propagate as empty tombstones.
create table public.progress_checkins (
 user_id uuid not null references auth.users(id) on delete cascade,
 date date not null,
 month_key text not null,
 weight_kg numeric,
 waist_cm numeric,
 notes text not null default '',
 photo_paths_json jsonb not null default '[]' check (photo_paths_json = '[]'::jsonb),
 deleted boolean not null default false,
 updated_at timestamptz not null default now(),
 primary key(user_id,date)
);

-- Protect newer writes even if another client writes between a pull and an upsert.
create function public.forma_guard_update() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
 if new.updated_at <= old.updated_at then return null; end if;
 return new;
end $$;
revoke execute on function public.forma_guard_update() from public, anon, authenticated;

do $$
declare tab text;
begin
 foreach tab in array array['user_profiles','daily_logs','workout_sessions','progress_checkins'] loop
  execute format('alter table public.%I enable row level security',tab);
  execute format('revoke all on public.%I from public, anon, authenticated',tab);
  execute format('grant select, insert, update on public.%I to authenticated',tab);
  execute format('create policy owner_only on public.%I for all to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id)',tab);
  execute format('create trigger forma_guard before update on public.%I for each row execute function public.forma_guard_update()',tab);
  if exists (select from pg_publication where pubname = 'supabase_realtime') then
   if not exists (select from pg_publication_tables where pubname='supabase_realtime' and schemaname='public' and tablename=tab) then
    execute format('alter publication supabase_realtime add table public.%I',tab);
   end if;
  end if;
 end loop;
end $$;
commit;
