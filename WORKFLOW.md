# A-04 워크플로우 — 업무 순서 + 점검 가이드

> 이 문서를 그대로 따라 실행하면 전체 시스템 검증 가능.
> 점검·테스트 시 본인이 직접 수행 (혹은 조원과 공유).

---

## 0. 사전 준비

```bash
cd /Users/willog/projects/willog-ai-hackathon
source venv/bin/activate

# Streamlit 실행 (대시보드)
streamlit run src/dashboard/app.py
# → http://localhost:8501

# 환경 변수 확인 (.env)
# SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
# TAVILY_API_KEY (선택)
# HUNTER_API_KEY (선택)
# ANTHROPIC_API_KEY = 더미여도 OK (Team 플랜으로 subprocess 호출)
```

---

## 1. 업무 순서 (마케팅·영업 입장 일상)

```
①  자료·외부 발굴·박람회 → 리드 수집
       ↓
②  Classifier가 4차원 자동 분류
       ↓
③  Scorer가 점수 매김 + Lifecycle이 단계 결정
       ↓
④  lead/MQL → 마케팅 너처링 시퀀스 자동 진행
   SAL+   → Router가 영업팀 배정
       ↓
⑤  Composer가 메일 본문 생성 (RAG 인용)
       ↓
⑥  검증 에이전트 5종 자동 검증
   (할루시네이션·수신거부·법적·스팸·도메인 안전)
       ↓
⑦  콜드·너처링 = 마케팅 승인
   미팅 제안 = 영업 승인 (SAL+)
   → 발송 (모킹)
       ↓
⑧  email_events 행동 시그널 누적 → Scorer 재계산 → 단계 자동 전환
```

→ 메인 대시보드 상단 **📖 업무 흐름 위젯**에서 단계별 실시간 카운트·메뉴 매핑 확인 가능.

### 검증 에이전트 (Guardian) 5종

| 검증 종류 | 의미 |
|---|---|
| **hallucination** | content_library에 없는 사실 인용 X (오류·할루시네이션 방지) |
| **spam** | 스팸 키워드·과도한 대문자·링크 과다 (오류) |
| **legal** | 외부 컨택 법적 위험 (GDPR·KISA 등) |
| **unsubscribe** | 수신거부 명단 차단 (수신자 권리·법적) |
| **domain_safety** | willogtest- 도메인 확인 (보안·외부 발송 차단) |

→ 5종 모두 통과 = passed · 1개라도 needs_review = 검토 권장 · blocked = 발송 차단

---

## 2. 워크-스루 순서 (확장된 8분 진행 — 10 화면 + 콘텐츠 빌더 + 블록 에디터)

### 전체 흐름 한눈에
```
📊 대시보드 (📖 업무 흐름 위젯)
   → 🔍 비정기 수집 (5 에이전트 협력)
   → 🎯 리드 목록 (분류·라우팅·스코어)
   → 📤 발송 큐 (검증 에이전트·승인·발송 모킹)
   → 📈 콜드메일 메트릭 (산업별 반응율)
   → 🗂 템플릿 관리 (블록 에디터) + 📚 콘텐츠 라이브러리 (RAG)
   → ⏱ SLA 모니터 → 📋 검증 로그
```

### 추가 진행 포인트 (확장된 화면 활용)

#### Step A — 메일 생성 모드 비교 (1분)
🎯 리드 목록 → 셀트리온 김철수 클릭 → 하단 "📨 메일 생성":
1. **🤖 Claude 모드** → 생성 → Claude가 새 본문 작성 (1:1 맞춤)
2. 동일 리드 → **🗂 템플릿 직접 모드** → "insight_report_ko_html" 선택 → 생성
   → 변수만 치환 (디자인 일관성)
3. 📤 발송 큐에서 두 메일 본문 비교 (모드·형식 컬럼)

#### Step B — 콘텐츠 라이브러리 ↔ 템플릿 (블록 에디터) (1분)
🗂 템플릿 관리 → "insight_report_ko_html" 클릭:
- HTML 본문에 `{트렌드}`·`{사례}`·`{신규기능}` 3 섹션 명시 (색별)
- 리비전 이력에서 자동 `📚 인용 콘텐츠 타입: 📈 trend · 🏢 case_study · ✨ new_feature` 라벨 표시
- ✏️ 새 리비전 작성 (블록 에디터) → 5개 limit 블록으로 본문 구성:
  - 📚 콘텐츠 카드 블록 (필터·선택) + ✏️ 직접 작성 블록 (Plain/HTML 오버라이드)
  - ↑↓ 순서·🗑 삭제·🖼 합쳐진 본문 미리보기
  - 🔧 변수 치환 미리보기 (샘플 리드 + 변수 사용 현황)

#### Step C — A/B 테스트 (리비전 시각화)
🗂 템플릿 관리 → "한국 콜드 소개" → 리비전 이력:
- v1 (초기 버전) / v2 (🤖 AI 개선 — 위고비 트렌드 반영) 비교
- 각 리비전: 제목·본문·변경 사유·사용 변수
- 📨 이 템플릿으로 발송된 메일 → 행 클릭 → 본문 미리보기 + 인용 콘텐츠 추적

#### Step D — SLA·메트릭·검증 (마무리, 1분)
- ⏱ SLA 모니터: 응답 임박·초과 리드 표시
- 📈 콜드메일 메트릭: 기간 필터 (전체/7일/30일) + 산업별 반응율 + 너처링 시퀀스 효과
- 📋 검증 로그: 🛡 검증 에이전트(AI) vs 📋 룰 분리 + 카테고리별 카운트

---

### Step 1 — 대시보드 진입 + 데이터 확인 (40초)

```bash
# 브라우저: http://localhost:8501
```

✅ 체크 포인트:
- 좌측 사이드바 **3 그룹 LNB** (📋 운영 · 🔍 수집·분석 · 📚 콘텐츠) 펼치기/접기 작동
- 📊 대시보드 진입 시 **📖 업무 흐름 8단계 위젯** (단계별 실시간 카운트) 표시
- funnel·산업·국가 차트 표시
- 우측 하단 🔄 새로고침 작동

### Step 2 — 비정기 수집 (5 에이전트 협력) (90초)

좌측 **🔍 비정기 수집** 클릭

```
[검색 쿼리: 한국 바이오 대기업 3개]
[회사 수: 3 / Hunter 체크 OFF]
[🚀 발굴 시작]
```

#### 다양한 쿼리 예시 (조원과 공유 시 활용)
```
"Korea bio pharmaceutical cold chain companies"
"Japan cold chain logistics forwarders"
"Singapore pharma 3PL providers"
"Vietnam food cold chain export"
"Celltrion Samsung Biologics SK Bioscience"  (회사 직접 지정)
"한국 바이오 대기업 3개"
"일본 의약품 콜드체인 5개"
```

⚠️ Tavily 1 credit/회사 1건 소비. Hunter 체크 시 도메인당 1 credit 추가.

✅ 체크 포인트:
- 5 에이전트 단계별 결과 expander 자동 펼침 (의도 → 쿼리 → 수집 → 정제 → 저장)
- 신규 리드 카드 표시
- 모든 이메일 자동 `willogtest-` 프리픽스 (외부 발송 차단)

### Step 3 — 리드 목록·상세 검증 (60초)

좌측 **🎯 리드 목록** 클릭

#### 다양한 필터·검색 예시
```
필터: 트랙 = 🎯 영업 대상 / 상품군 = 바이오·의약품 → SAL+ 영업 배정 대상
필터: 트랙 = 📢 캠페인 대상 / 단계 = lead·MQL → 마케팅 너처링 진행 중
필터: 단계 = SQL → 즉시 영업 접촉 (점수 80+)
검색: "셀트리온"·"매튜"·"현대글로비스" 등 회사·담당자 직접 검색
```

행 클릭 → 하단 상세 패널:
- 📊 Fit 점수 (0-70) + 행동 점수 (0-30) 분해
- 📍 현재 단계 안내 + 다음 액션 4개 가이드
- 🎯 영업팀 배정 (Router 결과) — **SAL+ 단계만 영업 배정** (lead·MQL은 마케팅)
- 🏷 자동 분류 (Classifier 4차원: 이해관계자·상품군·니즈·서비스)
- 📅 너처링 시퀀스 상태 (Day 0/3/7/14/21)
- 📜 행동 이벤트 타임라인 (open·click·reply·bounce)
- 📈 점수 변화 이력
- 📝 메모·니즈·분류·배정 편집 폼

✅ 체크 포인트:
- 분류·배정·단계가 자료와 일치 (셀트리온 = 바이오·SQL·바이오사업부)
- 편집 폼 저장 → DB·표 즉시 반영
- SAL 미만 단계는 영업팀 배정 X (마케팅 너처링)

### Step 4 — 라이브 점수 변화 (30초)

```bash
# 별도 터미널
source venv/bin/activate

# 예시 1 — 답장 시그널
python src/scripts/live_event.py "현대글로비스" reply
# → 점수 +15, MQL → SAL 자동 전환

# 예시 2 — 오픈 시그널
python src/scripts/live_event.py "셀트리온제약" open
# → 점수 +3 (recency_weight 적용)

# 예시 3 — 클릭 시그널 (강한 관심)
python src/scripts/live_event.py "CJ대한통운" click
# → 점수 +8

# 예시 4 — bounce (악영향)
python src/scripts/live_event.py "테스트회사" bounce
# → 점수 -5
```

✅ 체크 포인트:
- 점수 변화·단계 전환 즉시 (대시보드 새로고침)
- 점수 변화 이력 그래프 갱신
- 🔄 새로고침 후 변화 즉시 반영

### Step 5 — 발송 큐 워크플로우 (90초)

좌측 **📤 발송 큐** 클릭

```
필터: 상태 = draft (검증 대기)
행 클릭 → 메일 본문 표시 + 인용 콘텐츠 카드
```

#### 워크-스루 시나리오 1 — 정상 메일 (passed)
1. 🛡 검증 에이전트 실행 → 5종 모두 passed
2. ✅ 마케팅 승인 (콜드·너처링) → status = approved
3. 📨 발송 (모킹) → status = sent (외부 X)

#### 워크-스루 시나리오 2 — 할루시네이션 (blocked)
1. 의도적 할루시네이션 본문 (예: "ISO-9001 30년 보유") 메일 추가
2. 🛡 검증 → hallucination = blocked
3. 차단됨, 본문 수정 권장

#### 워크-스루 시나리오 3 — 외부 도메인 (blocked)
1. willogtest- 없는 도메인으로 메일 수동 작성
2. 발송 버튼 → "🚫 발송 차단 — willogtest- 도메인 아님 (안전망)"

#### 워크-스루 시나리오 4 — 영업 승인 (SAL+ 미팅 제안)
1. 단계 SAL/SQL 리드의 meeting_proposal 메일
2. 영업 담당이 승인 (Pipedrive·캘린더 외부 영역) → 발송

✅ 체크 포인트:
- willogtest- 도메인이 아니면 발송 차단
- 검증 needs_review / blocked 결과 명확
- 단계별 승인 주체 분기 (마케팅 vs 영업)

### Step 6 — 검증 로그 (20초)

좌측 **📋 검증 로그** 클릭

✅ 체크 포인트:
- 🛡 검증 에이전트(AI) · 📋 룰 카테고리별 분리
- 필터: 전체 / 에이전트만 / 룰만
- 카운트 5종 카테고리별 표시

---

## 3. 입력·편집·삭제 점검 (수동)

### A. 새 리드 추가 (자동 분류·배정)

🎯 리드 목록 → "➕ 새 리드 추가" expander 펼침

```
☑ 자동 분류·배정 체크
회사명: 신규테스트회사
담당자명: 김민수
이메일 local: minsoo
단계: SAL
[➕ 리드 추가]
```

✅ 체크 포인트:
- `willogtest-신규테스트회사.kr` 자동 도메인
- 자동 분류 (Classifier 호출) + 배정 (Router 호출) 결과 표시 (SAL+이므로 영업 배정 발생)

#### 다양한 케이스 시도
- **단계 = lead·MQL**: 자동 배정 X (마케팅 너처링 진행)
- **단계 = SAL·SQL**: Router 자동 배정 (콜드체인 → 바이오사업부·디바이스 등)
- **외국 회사명** (예: "Pfizer Korea"): 분류 결과 = 외국 본사 → 법인 배정
- **국책 키워드** (예: "한국과학기술원"): 연구기팀 배정

### B. 리드 편집

리드 행 클릭 → 하단 "📝 메모·니즈 편집" 폼:
- 메모 수정
- 니즈 multiselect 변경 (18종): 화물(온도·습도·충격·위치·파손·발열·진동·기울어짐·낙하) / 디바이스(실시간·비실시간·일회용·다회용) / SW(일탈알람·대시보드·데이터분석·고객맞춤) / 보험
- 단계 변경 (수동 SAL→SQL 등)
- 분류 (이해관계자·상품군·서비스) 수정
- 배정 팀 변경
- 뉴스레터 구독 체크
- **💾 저장**

✅ 체크 포인트: 저장 후 표·상세 즉시 반영. 단계 변경 시 점수와 일관성 확인.

### C. 너처링 종료 (Lost·비활성화)

```
❌ Lost (영업 포기) — 단계 `lost` 변경 + 너처링 종료
⏸ 비활성화 — 단계 유지 + 너처링 종료
🗑️ 영구 삭제 — expander 안 (확인 체크박스)
```

✅ 체크 포인트: Lost 처리 후 발송 큐·너처링 시퀀스에서 제외.

### D. 템플릿 새로 만들기 (블록 에디터)

🗂 템플릿 관리 → 페이지 하단 "➕ 새 템플릿 추가" expander:
```
이름: cold_pharma_jp
타입: cold / 언어: ja / 형식: Plain
제목: [{회사명}] 일본 의약품 콜드체인 — {신규기능}
📦 본문 블록:
  - 직접 작성 블록 #1 (인사·소개)
  - 콘텐츠 카드 블록 #2 (📈 trend — 위고비 트렌드)
  - 콘텐츠 카드 블록 #3 (🏢 case_study — 셀트리온)
  - 직접 작성 블록 #4 (CTA — 데모 일정)
[➕ 새 템플릿 추가] → 마스터 + v1 동시 생성
```

✅ 체크 포인트:
- 한 번 클릭으로 마스터 + v1 동시 생성
- 위 템플릿 목록에 즉시 표시
- 합쳐진 본문 미리보기에서 4 블록 합쳐진 결과 확인

### E. 콘텐츠 라이브러리 추가

📚 콘텐츠 라이브러리 → "➕ 새 콘텐츠 추가":
```
타입: trend / 언어: ko
제목: 신규 GDP 인증 의무화 — 2027년 시행
본문: 식약처가 2027년부터 GDP 인증을 의무화...
산업: 바이오·의약품 / 전체
```

✅ 체크 포인트: 추가 후 다음 메일 생성 시 자동 RAG 인용 (산업·언어 매칭).

---

## 4. 시드 데이터 (이미 완료)

| 스크립트 | 무엇 | 실행 |
|---|---|---|
| `src/supabase/schema.sql` | 15 테이블 + 시드 (teams 9·templates 6) | (1회) |
| `src/scripts/seed_demo_data.py` | 10 조직·10 담당자·10 리드 | ✅ |
| `src/scripts/seed_content_library.py` | 콘텐츠 10건 | ✅ |
| `src/scripts/seed_strategy_content.py` | 자료 기반 콘텐츠 8건 (=18) | ✅ |
| `src/scripts/seed_full_leads.py` | xlsx 자료 235건 (총 200 정제 후) | ✅ |
| `src/scripts/update_lead_full.py` | 자료 메모·니즈·목적 보강 | ✅ |
| `src/scripts/fix_pipeline_stage.py` | 영업 파이프라인 진입 SAL 강제 | ✅ |
| `src/scripts/seed_email_events.py` | 모킹 이벤트 19건 | ✅ |
| `src/scripts/seed_nurturing_state.py` | 너처링 시퀀스 상태 시드 | ✅ |
| `src/scripts/seed_newsletter.py` | 뉴스레터 구독자 5명 | ✅ |
| `src/scripts/seed_more_teams.py` | 펄스·연구기·디바이스 팀 추가 | ✅ |
| `src/scripts/seed_insight_template.py` | insight_report_ko_html 템플릿 v1 (시각적 HTML) | ✅ |

→ 새로 실행할 필요 X. 이미 DB에 반영됨.

---

## 5. CLI 에이전트 직접 호출 (디버깅)

```bash
# 의도 파악
python -m src.agents.intent_parser "한국 바이오 대기업 5개"

# 쿼리 생성
python -m src.agents.query_generator "한국 바이오"

# 수집 (Tavily + Hunter)
python -m src.agents.lead_collector "Korea cold chain pharma"
python -m src.agents.lead_collector --pipeline "한국 바이오 3개"

# 분류
python -m src.agents.classifier "셀트리온"
python -m src.agents.classifier --all       # 미분류만
python -m src.agents.classifier --all --force  # 전체 재분류

# 스코어링
python -m src.agents.lead_scorer "셀트리온"
python -m src.agents.lead_scorer            # 전체

# 생애주기 (Lifecycle)
python -m src.agents.lifecycle "셀트리온"
# → 점수·DB stage·계산 stage·다음 액션 비교 출력

# 라우팅
python -m src.agents.router "셀트리온"
python -m src.agents.router --all

# 너처링
python -m src.agents.nurturer --dry-run     # 도래 확인만
python -m src.agents.nurturer               # 실제 메일 생성

# 검증 에이전트 (Guardian)
python -m src.agents.guardian --recent              # 최근 발송 메일 검증
python -m src.agents.guardian --classification 10   # 최근 N건 분류 검증
python -m src.agents.guardian --routing 10          # 최근 N건 라우팅 검증

# 메일 작성 (테스트)
python src/scripts/compose_demo_email.py --all
```

---

## 6. 비상 시 대비

| 문제 | 해결 |
|---|---|
| Streamlit "ModuleNotFoundError" | `source venv/bin/activate` 후 실행 |
| Supabase 연결 실패 | `.env` 확인 (`SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`) |
| Tavily/Hunter 실패 | API 키 확인 / Hunter 잔여 credit 확인 (`hunter_usage_log`) |
| Claude Code 호출 실패 | `claude` CLI 설치·PATH / Team 플랜 로그인 |
| 점수 변동 없음 | `python -m src.agents.lead_scorer` 수동 실행 |
| 발송 큐 비어있음 | `python src/scripts/compose_demo_email.py --all` (메일 4건 생성) |
| 데이터 깨짐 | (최후 수단) `python src/scripts/cleanup_invalid_orgs.py` |
| Streamlit 모듈 reload 안 됨 | `pkill -f streamlit && streamlit run src/dashboard/app.py` |

---

## 7. 아직 미구현 (보류·향후)

### ❌ 의도적 보류 (원칙 / 본인 결정)

| 항목 | 사유 |
|---|---|
| **외부 발송** (SendGrid·Gmail SMTP) | 원칙 — 외부 발송 절대 차단. 모킹 + willogtest- 도메인 |
| **Slack API** (알림·자연어 명령) | 본인 사적 부담 (작업 채널 스크리닝). 당일 합의 시 |
| **n8n 워크플로우** | 시간 부족. 너처링 cron 자동화 향후 |
| **유료 결제 API** (Claude API·Pipedrive Premium 등) | 회사 정책 — Team 플랜 subprocess 대체 |

### ⚠️ 시간 부족 / 향후

| 항목 | 상태 | 영향 |
|---|---|---|
| **pgvector·임베딩 RAG** | ❌ 룰 매칭 (산업·언어)만 | 콘텐츠 정확도 향후 ↑ |
| **변수 치환 미리보기** in 발송 큐 | ❌ 발송 큐에서는 치환된 결과만 | 디버깅 측면에서 향후 |
| **마케팅 빌더 (Beefree 스타일)** | ❌ WYSIWYG + HTML 복붙으로 대체 | 외부 도구 활용 권장 |
| **이메일 트래킹 픽셀·webhook** | ❌ 모킹 데이터 | SendGrid 연동 시 자동 |
| **다국어 자동 번역** | ❌ | ko·en·ja 템플릿 시드 분리로 대응 |
| **Bulk 발송 큐** | ❌ 1건씩 | 운영 범위 외 |
| **모바일 반응형 UI** | ⚠️ Streamlit 기본 | 운영용으로 충분 |
| **CSRF·인증·권한** | ❌ | 사내 운영 시 별도 |
| **Calendly 임베드** | ❌ 더미 링크 | 가입 후 링크 1줄 교체 |

### 📊 진행률 요약

| | 진행률 |
|---|---|
| 11 에이전트 | **11/11 = 100%** (lifecycle 분리 완료) |
| 12 Phase | **~92%** (Slack 보류 + Phase 12 본인 직접) |
| 10 화면 | **10/10** (Phase 9 9화면 +1) |
| 자료 4종 | (작성 진행 중 — 5/29 마무리) |

---

## 8. 5/29 정리 시 체크리스트

```
□ Streamlit 정상 작동 (10 화면)
□ 200건 리드·분류·라우팅·점수 일관
□ 발송 큐 워크플로우 가능
□ 라이브 이벤트 → 점수 변화 즉시 반영
□ 자료 4종 (submission/) 검토·다듬기
□ SHOWCASE.md 5분 흐름 워크-스루
□ 비상 시 대비 (정적 스크린샷 백업)
□ 발표 멘트 정리 (한 줄 핵심)
□ 검증 에이전트 5종 차단 케이스 실제 작동 (할루시·도메인)
```
