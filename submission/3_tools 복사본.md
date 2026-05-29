# 3. 툴 (Tools) — 외부 시스템 연동

## 사용 중 (Active)

| 도구 | 용도 | 호출 위치 | 사용량 |
|---|---|---|---|
| **Tavily API** | 자연어 웹 검색 (Quest Generator 출력) | `lead_collector.tavily_search()` | 무료 1,000 search/월 |
| **Hunter API** | 도메인 → 이메일 추출 (Domain Search) | `lead_collector.hunter_emails()` | 무료 25 credit/월 |
| **Supabase** | DB (PostgreSQL) + Edge Functions | `src/agents/*` 전반 | 무료 티어 |
| **Claude Code CLI** | LLM 호출 (subprocess Headless) | `src/agents/claude_helper.py` | Team 플랜 |
| **Streamlit** | 대시보드 UI | `src/dashboard/app.py` | 로컬 실행 |

## 호출 예시

### Tavily
```python
from tavily import TavilyClient
tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
response = tavily.search(
    query="Korea bio cold chain companies",
    max_results=5,
    search_depth="basic",
)
```

### Hunter Domain Search
```python
import requests
r = requests.get(
    "https://api.hunter.io/v2/domain-search",
    params={"domain": "celltrion.com", "api_key": HUNTER_KEY, "limit": 2},
)
# 응답: {"data": {"emails": [{"value": "...", "first_name": "...", ...}]}}
```

### Claude Code Headless
```python
result = subprocess.run(
    ["claude", "-p"],
    input=prompt,  # 프롬프트는 stdin (긴 텍스트 escape 회피)
    capture_output=True,
    text=True,
    timeout=120,
    env=env,  # ANTHROPIC_API_KEY pop (Team 플랜 사용)
)
```

### Supabase
```python
from supabase import create_client
sb = create_client(URL, SERVICE_ROLE_KEY)

# Insert
sb.table("leads").insert({...}).execute()

# Select with join
sb.table("leads").select(
    "*, persons(*), organizations(*)"
).eq("id", lead_id).execute()

# Update + filter
sb.table("leads").update({"score": 90}).eq("id", lead_id).execute()
```

## 보류 (Deferred)

| 도구 | 용도 | 이유·향후 통합 방법 |
|---|---|---|
| **SendGrid / Mailgun** | 메일 발송 + **트래킹** (오픈·클릭·바운스·답장 자동 수집) | 회사 정책 + 외부 발송 위험. **향후 webhook 등록만 하면 `email_events` 자동 채움** (현재는 모킹) |
| **Gmail SMTP** | 단순 발송 (트래킹 X) | 테스트로 고려. 실제 운영 시 = SendGrid가 표준 |
| **n8n** | 노코드 워크플로우 (정기 수집 cron, 시퀀스 자동 트리거) | 시간 부족. 향후 — 너처링 시퀀스 Day별 자동 실행, 정기 수집 |
| **Slack API** | 알림·자연어 명령·승인 워크플로우 | 합의 시 추가, 보류상태 |
| **Google Sheets API** | 시드 자료 자동 동기화 | 향후 (현재는 xlsx 직접 import) |
| **Calendly / Cal.com** | 미팅 캘린더 임베드 (CTA 버튼 → 일정 예약) | 보류 — 가입 후 링크 1줄 교체로 즉시 연동 가능 (Calendly 무료 1 이벤트 / Cal.com 오픈소스 무제한) |
| **pgvector + 임베딩 API** (Voyage·OpenAI) | 콘텐츠 RAG 정확도 (벡터 유사도 검색) | 보류 — 현재 산업·언어 SQL 매칭만. 2-3시간 작업 (임베딩 생성·pgvector 저장·검색) |
| **Pipedrive API** | 실제 CRM 연동 | 유료 ($14 trial) — Mock 패턴으로 대체 (Supabase 호환 스키마) |
| **pgvector / Voyage AI** | 임베딩·벡터 검색 (콘텐츠 RAG 고도화) | Supabase 내장 가능. 현재는 단순 필터 매칭 |

### SendGrid 통합 가이드 (향후, 5분 작업)

```python
# 1. SendGrid 무료 가입 (100/day 무료, 카드 X)
# 2. API 키 → .env에 SENDGRID_API_KEY=...
# 3. 발송 코드 1줄 추가 (compose 후 실제 발송 시)
import sendgrid
sg = sendgrid.SendGridAPIClient(api_key=os.getenv("SENDGRID_API_KEY"))
response = sg.client.mail.send.post(request_body={
    "personalizations": [{"to": [{"email": to_email}]}],
    "from": {"email": "sales@willog.io"},
    "subject": subject,
    "content": [{"type": "text/plain", "value": body}],
    "tracking_settings": {"click_tracking": {"enable": True}, "open_tracking": {"enable": True}}
})

# 4. SendGrid 대시보드 → Webhook URL 등록 (우리 서버 endpoint)
# 5. Webhook 이벤트 (open·click·bounce·dropped·spam_report) → email_events 자동 insert
```

→ SendGrid webhook 받을 준비는 완료 (email_events 테이블·스코어링·너처링 종료 룰 모두 연동).

## 이메일 템플릿 시스템 (Active)

| 테이블 | 역할 |
|---|---|
| `email_templates` | 마스터 (이름·타입·target_segment·언어·current_revision) |
| `email_template_revisions` | 버전 이력 (revision_no·subject·body·생성 시각) |
| `email_sent_log` | 발송 기록 (template_id·revision_no·to_email·subject·body·status·sent_at) |

### 템플릿 타입 6종 (시드 완료)
1. cold_pharma_ko (콜드 한국 바이오)
2. cold_logistics_en (콜드 글로벌 물류)
3. nurturing_food_ko (너처링 식품)
4. nurturing_general_ko (너처링 범용)
5. meeting_proposal_ko (미팅 제안)
6. cx_response_ko (CX 응대)

### 리비전 관리

```
template v1 (초안) → v2 (시즌별 업데이트) → v3 (현재 active)
       ↓                  ↓                       ↓
       email_sent_log 각 발송에 template_id + revision_no 기록
       ↓
       발송 후 어떤 버전이 효과 좋았는지 분석 가능
```

### 발송 워크플로우 (이미 구현됨)

```
1. email_composer.compose_email(lead_id, template_type)
   → 템플릿 선택 + RAG 콘텐츠 인용 + Claude로 본문 생성
   → email_sent_log status='draft' insert

2. 가디언 5종 검증 (아래 표 참조)
   → status='needs_review' / 'approved' / 'blocked'

3. 콜드·너처링 = 마케팅 승인 / 미팅 제안 = 영업 승인 → status='approved'

4. 발송 (모킹) → status='sent', sent_at = now()
   → 실제 SMTP X (외부 발송 차단)
   → 향후 SendGrid 호출 1줄로 실제 발송 가능
```

### 가디언 (Guardian) 검증 5종

| 검증 종류 | 의미 |
|---|---|
| **hallucination** | content_library에 없는 사실 인용 X (오류·할루시네이션 방지) |
| **spam** | 스팸 키워드·과도한 대문자·링크 과다 (오류) |
| **legal** | 외부 컨택 법적 위험 (GDPR·KISA 등) |
| **unsubscribe** | 수신거부 명단 차단 (수신자 권리·법적) |
| **domain_safety** | willogtest- 도메인 확인 (보안·외부 발송 차단) |

→ 모든 발송 이력 `email_sent_log` 에 누적. 대시보드 📤 발송 큐에서 추적 가능.

## 안전망 (Tools 활용) - 실제로 이메일이 발송되면 안되므로

```
모든 도메인·이메일 → willogtest- 프리픽스 자동 변환 (Normalizer)
    ↓
가디언 domain_safety 체크 (가디언 에이전트)
    ↓
willogtest- 아니면 발송 차단 (대시보드 발송 버튼 룰)
    ↓
실제 SMTP 호출 코드 = 어디에도 없음 (원칙)
```

→ **외부 발송 위험 0** 보장.

## 개발 도구

| 스크립트 | 용도 |
|---|---|
| `src/scripts/seed_demo_data.py` | 시드 데이터 |
| `src/scripts/seed_content_library.py` | RAG 콘텐츠 18건 |
| `src/scripts/seed_full_leads.py` | xlsx 자료 → 리드 일괄 시드 |
| `src/scripts/update_lead_full.py` | 자료 기반 leads metadata 보강 |
| `src/scripts/live_event.py` | **라이브 이벤트 추가** (open·click·reply·bounce) |
| `src/scripts/fix_pipeline_stage.py` | 영업 파이프라인 진입 회사 stage 보정 |

## 11 에이전트 호출 그래프 (Tools 관점)

```
사용자 자연어 입력
    ↓
[Intent Parser] ← Claude Haiku
    ↓
[Query Generator] ← Claude Sonnet
    ↓
[Collector] ← Tavily + Claude Sonnet
    ↓
[Normalizer] ← 룰 + Supabase
    ↓
[Hunter (옵션)] ← Hunter API
    ↓
[Supabase] DB 저장
    ↓
[Classifier] ← 룰 + Claude Haiku
    ↓
[Scorer + Lifecycle] ← 룰 (Python)
    ↓
[Router] ← 룰 + Teams DB
    ↓
[Composer] ← Claude Sonnet + content_library RAG
    ↓
[Guardian] ← Claude Opus + 룰
    ↓
[Email Sent Log] DB (외부 SMTP X)
```
