-- 영웅본색 Supabase 스키마. Supabase 대시보드 → SQL Editor 에 붙여 넣고 한 번 실행.
-- 모든 접근은 서버(Vercel API · GitHub Actions 배치)가 service_role 키로 한다.
-- 브라우저는 Supabase에 직접 붙지 않으므로 RLS를 켜고 정책을 두지 않는다 (anon 키로는 아무것도 못 읽음).

create extension if not exists pgcrypto;

-- 종목 마스터: 원장 종목명 → 종목코드, 코스피200 여부
create table if not exists public.stocks (
  code        text primary key,
  name        text not null,
  market      text,
  kospi200    boolean not null default false,
  updated_at  timestamptz not null default now()
);
create index if not exists stocks_kospi200_idx on public.stocks (kospi200) where kospi200;

-- 매일 배치 결과: 코스피200 '전날까지 20거래일' 선, 캐릭터 포트폴리오, 20거래일 순위
create table if not exists public.snapshots (
  asof        date primary key,
  payload     jsonb not null,
  created_at  timestamptz not null default now()
);

-- 계좌 분석 결과. 시연 계좌는 sample_key(namu/shinhan/hana)로 하루 한 번 덮어쓴다.
-- 업로드한 원장 파일 자체는 저장하지 않고 결과만 저장한다.
create table if not exists public.analyses (
  id          uuid primary key default gen_random_uuid(),
  sample_key  text unique,
  broker      text,
  label       text,
  asof        date,
  result      jsonb not null,
  created_at  timestamptz not null default now()
);

-- 서버 키(service_role)가 표를 읽고 쓸 권한. 최근 Supabase는 SQL로 만든 표에 자동으로 주지 않는다 (없으면 42501 permission denied)
grant usage on schema public to service_role;
grant select, insert, update, delete on table public.stocks, public.snapshots, public.analyses to service_role;

alter table public.stocks    enable row level security;
alter table public.snapshots enable row level security;
alter table public.analyses  enable row level security;

-- Storage 버킷 (비공개): prices/adj/{code}.csv, prices/raw/{code}.csv, ledgers/{key}.xlsx
insert into storage.buckets (id, name, public)
values ('prices', 'prices', false), ('ledgers', 'ledgers', false)
on conflict (id) do nothing;
