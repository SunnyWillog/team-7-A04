# 2. 메모리 (Memory) — 단기·장기 구조

## 단기 메모리 (Short-term — 세션 내)

| 종류 | 구현 | 보유 시간 |
|---|---|---|
| **에이전트 함수 인자** | Python 함수 호출 (parse_intent → generate_queries → collect → normalize → classify → ...) | 호출 체인 동안만 |
| **Streamlit Session State** | `st.session_state` (필터 선택·검색어·체크박스 등) | 사용자 세션 동안 |
| **Claude Code 컨텍스트** | subprocess stdin (프롬프트만 전달) | 호출 1회당 (영구 X) |

## 장기 메모리 (Long-term — DB 영구)

### Supabase PostgreSQL (15 테이블)

| 테이블 | 역할 | 메모리 관점 |
|---|---|---|
| **organizations** | 회사 정보 (산업·상품군·이해관계자·HS코드 등) | 정적 속성 |
| **persons** | 담당자 (이름·이메일·직책·전화·뉴스레터 구독) | 정적 속성 |
| **leads** | 리드 본체 (출처·단계·점수·metadata) | 동적 상태 |
| **lead_score_history** | 점수 변화 이력 | 시계열 메모리 |
| **email_events** | 오픈·클릭·답장·바운스 이벤트 | 행동 시그널 |
| **email_sent_log** | 발송 기록 (드래프트·승인·발송·차단) | 발송 워크플로우 |
| **guardian_logs** | 검증 이력 (검증 에이전트 5종 + 분류·라우팅) | 검증 추적 |
| **content_library** | 18 콘텐츠 (case_study·trend·new_feature·company) | **RAG 메모리** |
| **email_templates** | 6 템플릿 (콜드·너처링·미팅·CX 한국어·영어) | 프롬프트 메모리 |
| **email_template_revisions** | 템플릿 버전 이력 | 버전 메모리 |
| **lead_labels** | Pipedrive 호환 라벨 | 분류 메모리 |
| **teams** | 영업 팀 (바이오·펄스·법인·연구·디바이스 등) | 라우팅 메모리 |
| **routing_rules** | 산업·국가 → 팀 매핑 | 라우팅 룰 |
| **unsubscribes** | 수신거부 명단 | 가디언 메모리 |
| **hunter_usage_log** | 월별 Hunter credit 사용량 | 외부 API 메모리 |

### JSONB metadata 활용 (구조 유연성)

- `leads.metadata`:
  - `classification` (이해관계자·상품군·서비스·니즈)
  - `nurturing` (step·last_sent_at·terminated·reason)
  - `memo`, `need_detail`, `next_action`
  - `in_pipeline`, `probability`, `deal_value`, `expected_close_month`
  - `customer_trait`, `interest_product`, `purpose`
  - `source_sheet`, `has_meeting_notes`, `meeting_notes_url`
- `persons.metadata`:
  - `newsletter` (subscribed·subscribed_at)
- `organizations.metadata`:
  - `source_sheet`, `memo`

## RAG 메모리 — content_library 18건

| 타입 | 건수 | 예시 |
|---|---|---|
| **case_study** | 7 | 셀트리온 폐기 0건 · CJ대한통운 65% 단축 · Cellwa 한-베트남 등 |
| **trend** | 6 | 위고비 한국 도입 · 홍해 사태 · KFDA GDP 강화 · 화주·포워더·선사 구조 등 |
| **new_feature** | 3 | V5C V2 진동 모니터링 · T70 통합 게이트웨이 · API v3 |
| **company** | 2 | 윌로그 사업 영역 · 100+ 고객사 |

→ `email_composer.get_relevant_content()`가 산업·언어 매칭으로 자동 선택, 메일 본문에 인용.

## 학습 루프

```
이벤트 발생 (open·click·reply)
    ↓
email_events 기록 (행동 메모리)
    ↓
lead_scorer 재계산 (recency 적용)
    ↓
lead_score_history 기록 (변화 이력)
    ↓
점수 임계치 초과 시 → 단계 자동 전환
    ↓
nurturer가 단계 변경 인지 → 시퀀스 종료/진행
```

## 메모리 활용 예시

| 활용 | 메모리 |
|---|---|
| 메일 본문에 셀트리온 사례 자동 인용 | content_library RAG |
| 점수 변화 이력 표 | lead_score_history |
| 너처링 시퀀스 진행도 | leads.metadata.nurturing |
| 검증 에이전트 누적 카운트 | guardian_logs |
| 월별 Hunter credit 잔여 | hunter_usage_log |

## 검증 에이전트 (Guardian) — guardian_logs 기록 내용

### 메일 검증 5종 (target_type = "email")

| 검증 종류 | 의미 |
|---|---|
| **hallucination** | content_library에 없는 사실 인용 X (오류·할루시네이션 방지) |
| **spam** | 스팸 키워드·과도한 대문자·링크 과다 (오류) |
| **legal** | 외부 컨택 법적 위험 (GDPR·KISA 등) |
| **unsubscribe** | 수신거부 명단 차단 (수신자 권리·법적) |
| **domain_safety** | willogtest- 도메인 확인 (보안·외부 발송 차단) |

### 분류·라우팅 검증 (target_type = "classification" / "routing")

| 검증 종류 | target_type | 의미 |
|---|---|---|
| **classification_confidence** | classification | Classifier 신뢰도 검증. conf<0.5=blocked, 0.5-0.8=needs_review, ≥0.8=passed |
| **routing_consistency** | routing | 단계-팀 일관성. lead·MQL인데 영업 팀 배정 = 원칙 위반 차단 |

→ guardian_logs 1행 = (target_type · target_id · check_type · result · confidence · reasoning · created_at).

## 외부 메모리 (보류)

| 도구 | 메모리 역할 | 상태 |
|---|---|---|
| **pgvector** (Supabase 내장) | 임베딩·벡터 검색 | 향후 — 콘텐츠 RAG 고도화 |
| **n8n** | 워크플로우 상태 | 보류 |
| **Slack** | 알림·명령 컨텍스트 | 보류 |
