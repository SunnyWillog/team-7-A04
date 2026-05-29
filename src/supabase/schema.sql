-- ============================================================
-- A-04 콜드메일 & 리드 수집 에이전트 — DB 스키마 (15 테이블)
-- Supabase PostgreSQL
-- ============================================================

-- UUID 확장
create extension if not exists "uuid-ossp";

-- ============================================================
-- 1. organizations (회사)
-- ============================================================
create table if not exists organizations (
    id uuid primary key default uuid_generate_v4(),
    name text not null,
    name_kr text,
    name_en text,
    domain text,
    industry text,                        -- 산업 (제약·식품·물류 등)
    country text,                         -- KR·US·JP·SG·TW 등
    region text,                          -- 도시·지역
    hs_code text,                         -- HS CODE
    business_number text,                 -- 사업자등록번호 (한국)
    stakeholder_type text,                -- 화주·포워더·선사·인프라사
    product_group text,                   -- 바이오·소부장·식품 등
    service_inquiry_type text,            -- 국제운송·바이오·창고·차량·SI 등
    size_category text,                   -- 대기업·중견·SMB
    revenue numeric,
    employee_count integer,
    metadata jsonb default '{}',          -- 추가 정보
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists idx_org_name on organizations(name);
create index if not exists idx_org_domain on organizations(domain);
create index if not exists idx_org_country on organizations(country);

-- ============================================================
-- 2. persons (담당자)
-- ============================================================
create table if not exists persons (
    id uuid primary key default uuid_generate_v4(),
    organization_id uuid references organizations(id) on delete cascade,
    name text,
    name_kr text,
    name_en text,
    email text unique,
    title text,                           -- CEO·매니저·실무 등
    department text,
    language text default 'ko',           -- ko·en·ja·zh
    phone text,
    is_official_email boolean default false,  -- info@·sales@ 등 공식 이메일?
    linkedin_url text,
    metadata jsonb default '{}',
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists idx_person_email on persons(email);
create index if not exists idx_person_org on persons(organization_id);

-- ============================================================
-- 3. leads (리드)
-- ============================================================
create table if not exists leads (
    id uuid primary key default uuid_generate_v4(),
    person_id uuid references persons(id) on delete cascade,
    organization_id uuid references organizations(id) on delete cascade,
    source text not null,                 -- exhibition·webform·email·pipedrive·tavily·hunter·manual
    source_detail text,                   -- MAT·SCM·sales@·CX 등
    score integer default 0,
    stage text default 'potential',       -- potential·lead·MQL·SAL·SQL·opp·win·lost
    assigned_to uuid,                     -- users.id (DB 외부 사용자 매핑)
    assigned_team_id uuid,                -- teams.id
    assigned_at timestamptz,
    sla_deadline timestamptz,             -- SLA 마감 시각
    bant_budget boolean,
    bant_authority boolean,
    bant_need boolean,
    bant_timeline boolean,
    metadata jsonb default '{}',
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists idx_lead_stage on leads(stage);
create index if not exists idx_lead_score on leads(score desc);
create index if not exists idx_lead_assigned on leads(assigned_to);

-- ============================================================
-- 4. lead_labels (라벨 = Pipedrive 호환)
-- ============================================================
create table if not exists lead_labels (
    id uuid primary key default uuid_generate_v4(),
    lead_id uuid references leads(id) on delete cascade,
    label text not null,                  -- MQL·SAL·SQL·hot·nurturing·etc
    created_at timestamptz default now()
);

create index if not exists idx_label_lead on lead_labels(lead_id);

-- ============================================================
-- 5. lead_score_history (점수 변화 이력 — 학습 루프용)
-- ============================================================
create table if not exists lead_score_history (
    id uuid primary key default uuid_generate_v4(),
    lead_id uuid references leads(id) on delete cascade,
    delta integer not null,               -- +30·-10 등 변화량
    reason text,                          -- 'MAT 출처'·'메일 클릭' 등
    new_score integer,
    triggered_by text,                    -- 자동·수동·이벤트 트리거
    scored_at timestamptz default now()
);

create index if not exists idx_score_history_lead on lead_score_history(lead_id);

-- ============================================================
-- 6. email_events (메일 오픈·클릭·답장)
-- ============================================================
create table if not exists email_events (
    id uuid primary key default uuid_generate_v4(),
    lead_id uuid references leads(id) on delete cascade,
    event_type text not null,             -- open·click·reply·bounce·unsubscribe
    event_data jsonb default '{}',
    occurred_at timestamptz default now()
);

create index if not exists idx_event_lead on email_events(lead_id);
create index if not exists idx_event_type on email_events(event_type);

-- ============================================================
-- 7. guardian_logs (가디언 검증 이력)
-- ============================================================
create table if not exists guardian_logs (
    id uuid primary key default uuid_generate_v4(),
    target_type text not null,            -- email·lead·routing·content
    target_id uuid,
    check_type text not null,             -- hallucination·spam·unsubscribe·sla·legal
    result text not null,                 -- passed·blocked·needs_review
    confidence numeric,                   -- 0.0 ~ 1.0
    reasoning text,
    metadata jsonb default '{}',
    occurred_at timestamptz default now()
);

create index if not exists idx_guardian_target on guardian_logs(target_type, target_id);
create index if not exists idx_guardian_result on guardian_logs(result);

-- ============================================================
-- 8. teams (영업 조직 — 동적 구조)
-- ============================================================
create table if not exists teams (
    id uuid primary key default uuid_generate_v4(),
    name text not null,                   -- '바이오사업부 영업'·'SG 법인' 등
    parent_team_id uuid references teams(id),
    region text,                          -- KR·SG·JP·US·EU
    specialty text,                       -- 바이오·로지스틱스·SI·CX·DEV
    slack_channel_id text,                -- 팀 Slack 채널 (선택)
    metadata jsonb default '{}',
    is_active boolean default true,
    created_at timestamptz default now()
);

-- 기본 데이터 (조직 동적 구조 시드)
insert into teams (name, region, specialty) values
    ('바이오사업부 영업', 'KR', '바이오'),
    ('로지스틱스 국내영업', 'KR', '로지스틱스'),
    ('SG 법인', 'SG', '국제운송'),
    ('JP 법인', 'JP', '국제운송'),
    ('US 법인', 'US', '국제운송'),
    ('SI 전담', 'KR', 'SI'),
    ('사업개발', 'KR', '협업'),
    ('CX팀', 'KR', 'CX'),
    ('개발팀', 'KR', 'DEV')
on conflict do nothing;

-- ============================================================
-- 9. routing_rules (라우팅 룰)
-- ============================================================
create table if not exists routing_rules (
    id uuid primary key default uuid_generate_v4(),
    service_type text,                    -- 국제운송·바이오·창고·차량·SI·디바이스 등
    region text,                          -- KR·SG·JP·US 등
    industry text,
    stakeholder_type text,
    target_team_id uuid references teams(id),
    priority integer default 100,         -- 낮은 숫자가 우선
    is_active boolean default true,
    metadata jsonb default '{}',
    created_at timestamptz default now()
);

create index if not exists idx_routing_priority on routing_rules(priority);

-- ============================================================
-- 10. content_library (콘텐츠 동적 관리)
-- ============================================================
create table if not exists content_library (
    id uuid primary key default uuid_generate_v4(),
    type text not null,                   -- new_feature·trend·case_study·event·season
    title text not null,
    body text,
    industries text[],                    -- 적용 산업 ['바이오','식품','전체']
    languages text[] default array['ko','en'],
    valid_from timestamptz default now(),
    valid_until timestamptz,
    created_by text,
    updated_by text,
    metadata jsonb default '{}',
    is_active boolean default true,
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists idx_content_type on content_library(type);
create index if not exists idx_content_active on content_library(is_active);

-- ============================================================
-- 11. unsubscribes (수신거부)
-- ============================================================
create table if not exists unsubscribes (
    id uuid primary key default uuid_generate_v4(),
    email text not null unique,
    unsubscribed_at timestamptz default now(),
    reason text,
    source_email_id uuid,                 -- 어떤 메일에서 거부했나 (email_sent_log.id)
    metadata jsonb default '{}'
);

create index if not exists idx_unsub_email on unsubscribes(email);

-- ============================================================
-- 12. email_templates (이메일 템플릿 마스터)
-- ============================================================
create table if not exists email_templates (
    id serial primary key,                -- 사람 친화 번호 (#1·#2)
    name text not null,
    type text not null,                   -- cold·nurturing·meeting_proposal·cx_response
    target_segment jsonb default '{}',    -- {industry, stakeholder, country, language}
    language text default 'ko',
    current_revision integer default 1,
    status text default 'active',         -- active·draft·archived
    created_at timestamptz default now(),
    updated_at timestamptz default now()
);

create index if not exists idx_template_status on email_templates(status);

-- ============================================================
-- 13. email_template_revisions (템플릿 버전 이력)
-- ============================================================
create table if not exists email_template_revisions (
    id uuid primary key default uuid_generate_v4(),
    template_id integer references email_templates(id) on delete cascade,
    revision_no integer not null,
    subject text not null,
    body text not null,
    variables text[],                     -- {회사명}·{담당자}·{신규기능} 등
    changed_by text,
    changed_at timestamptz default now(),
    change_reason text,
    ai_suggested boolean default false,
    metadata jsonb default '{}',
    unique(template_id, revision_no)
);

create index if not exists idx_revision_template on email_template_revisions(template_id);

-- ============================================================
-- 14. email_sent_log (발송 이력)
-- ============================================================
create table if not exists email_sent_log (
    id uuid primary key default uuid_generate_v4(),
    lead_id uuid references leads(id) on delete cascade,
    template_id integer references email_templates(id),
    revision_no integer,
    to_email text not null,
    subject text not null,
    body text,
    sent_at timestamptz default now(),
    sender_id text,
    status text default 'sent',           -- sent·failed·opened·clicked·replied·bounced
    error_message text,
    metadata jsonb default '{}'
);

create index if not exists idx_sent_lead on email_sent_log(lead_id);
create index if not exists idx_sent_status on email_sent_log(status);

-- ============================================================
-- 15. hunter_usage_log (Hunter API 사용량 트래킹)
-- ============================================================
create table if not exists hunter_usage_log (
    id uuid primary key default uuid_generate_v4(),
    month text not null,                  -- '2026-05'
    credits_used integer default 0,
    credits_remaining integer,
    last_call_at timestamptz,
    metadata jsonb default '{}',
    unique(month)
);

-- 이번 달 초기 row
insert into hunter_usage_log (month, credits_used, credits_remaining)
values (to_char(now(), 'YYYY-MM'), 0, 50)
on conflict do nothing;

-- ============================================================
-- 시드 데이터 (시연용 기본 템플릿 6개)
-- ============================================================
insert into email_templates (name, type, language, target_segment) values
    ('한국 콜드 소개', 'cold', 'ko', '{"industry":"all","country":"KR"}'),
    ('영어 콜드 소개', 'cold', 'en', '{"industry":"all","country":"any"}'),
    ('한국 너처링 Day 7', 'nurturing', 'ko', '{"country":"KR"}'),
    ('영어 너처링 Day 7', 'nurturing', 'en', '{"country":"any"}'),
    ('미팅 제안', 'meeting_proposal', 'ko', '{"country":"any"}'),
    ('CX 인바운드 응대', 'cx_response', 'ko', '{"country":"KR"}')
on conflict do nothing;

-- ============================================================
-- updated_at 자동 갱신 트리거
-- ============================================================
create or replace function update_updated_at_column()
returns trigger as $$
begin
    new.updated_at = now();
    return new;
end;
$$ language plpgsql;

-- 트리거 적용 테이블
do $$
declare
    t text;
begin
    for t in select unnest(array['organizations','persons','leads','content_library','email_templates'])
    loop
        execute format('
            drop trigger if exists trigger_%I_updated_at on %I;
            create trigger trigger_%I_updated_at
                before update on %I
                for each row
                execute function update_updated_at_column();',
            t, t, t, t);
    end loop;
end $$;

-- ============================================================
-- 완료 — 15 테이블 + 시드 데이터 + 트리거
-- ============================================================
