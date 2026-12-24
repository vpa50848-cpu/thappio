create table if not exists app_users(
  id bigserial primary key, username text unique not null, password_hash text not null,
  role text not null default 'user' check (role in ('admin','user')),
  active boolean not null default true, created_at timestamptz default now());
create table if not exists labels(
  id bigserial primary key, user_id bigint not null references app_users(id) on delete cascade,
  name text not null, design jsonb not null, updated_at timestamptz default now());
create index if not exists labels_user on labels(user_id, updated_at desc);
alter table labels add column if not exists deleted_at timestamptz;
create table if not exists templates(
  id bigserial primary key, name text not null, design jsonb not null);
alter table templates enable row level security;
-- blocks Supabase's public REST API; the Python backend connects as owner
alter table app_users enable row level security;
alter table labels enable row level security;
