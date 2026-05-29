# 09. 메일 작성 (Composer)

## 역할
리드 + 메일 타입 + RAG 콘텐츠 → **개인화 메일 본문 생성**. Claude Sonnet + content_library RAG 인용.

## 입력
- lead·person·organization
- template_type (cold·nurturing·meeting_proposal·cx_response)
- mode ("claude" = 자유 생성 / "template" = 템플릿 직접 + 변수 치환)

## 출력 (email_sent_log 행 추가)
- subject (제목)
- body (본문)
- metadata.cited_contents (인용 콘텐츠 ID 추적)
- metadata.mode ("claude" or "template")
- metadata.body_format ("html" or "plain")
- status = "draft"

## 메일 타입 4종

| 타입 | 단계 | 톤 | 담당 | 예시 템플릿 |
|---|---|---|---|---|
| **cold** | potential·lead | 정중·간결 | 마케팅 | `cold_pharma_ko` (Plain), `cold_logistics_en` |
| **nurturing** | lead·MQL | 친밀·정보형 | 마케팅 | `nurturing_food_ko` (Plain), `insight_report_ko_html` (시각적 HTML), `newsletter_ko_html`, `catalog_ko_html` |
| **meeting_proposal** | SAL·SQL | 적극·실용 | 영업 | `meeting_proposal_ko` |
| **cx_response** | (인바운드 응대) | 친절·전문 | 영업·CX | `cx_response_ko` |

→ 뉴스레터·인사이트 리포트·자료 발송 = `nurturing` 타입의 시각적 HTML 변종. composer는 같은 함수로 처리.

## 모드 분기

### Claude 모드 (default)
- Claude Sonnet 4.6 호출 → 1:1 맞춤 본문 생성
- content_library RAG → 산업·언어 매칭 콘텐츠 자동 인용
- 모든 변수 자연스럽게 녹여 작성

### 템플릿 모드
- email_template_revisions에서 최신 v 가져옴
- 변수만 치환 (`{회사명}`·`{담당자}`·`{사례}` 등)
- Claude 호출 X (속도·비용 ↓)

## 시스템 프롬프트 (Claude 모드)
```
당신은 윌로그(Willog) 영업담당입니다.
다음 리드에게 보낼 **{메일_타입_라벨} 1통**을 작성해주세요.

# 메일 타입: {타입}
{타입_설명}

# 리드 정보
- 회사: {회사명} ({영문명})
- 산업: {산업}
- 국가: {국가}
- 이해관계자: {화주/포워더/...}
- 상품군: {바이오·의약품/...}
- 서비스 관심: {국제운송/...}
- 담당자: {이름} ({직책})
- 이메일: {이메일}
- 점수: {점수}점 ({stage})
- 출처: {tavily/hunter/exhibition/...}

# 작성 규칙
- 언어: {한국어/영어}
- 톤: {정중·간결 / 친밀·정보형 / 적극·실용}
- 핵심 키워드: {KGMP·GDP·CEIV Pharma 등}
- 가치 제안: {이해관계자별 다름}
- 길이: 한국어 150-250자 / 영어 80-150 단어
- 메일 하단에 수신거부 안내 포함 (정통망법 50조)

# 이 메일 타입의 핵심 (반드시 반영)
- 제목 형식: {타입별 가이드}
- 시작 톤: {타입별 가이드}
- 핵심 포인트: {타입별 가이드}

# 인용 가능 콘텐츠 (산업·언어 매칭 RAG)
## [case_study] 셀트리온 — 백신 운송 폐기 0건
...
## [trend] 위고비·마운자로 한국 도입 — 콜드체인 수요 ↑
...
## [new_feature] V5C V2 — 진동 모니터링 추가
...

# 📌 콘텐츠 활용 규칙
- 위 콘텐츠에서 **이 회사·산업에 가장 관련 있는 1-2개 인용**
- 일반 문구 X. 구체적인 신규 기능·트렌드·case study·수치 활용
- 예: "위고비 한국 도입 → 콜드체인 수요 ↑", "셀트리온 폐기 0건 사례"

# 출력 형식 (정확히 이 형식)
SUBJECT: <메일 제목>

BODY:
<메일 본문>
```

## RAG 콘텐츠 인용 (`get_relevant_content`)
- content_library에서 산업·언어 매칭 (단순 SQL filter)
- 타입별 골고루 (case_study·trend·new_feature·company 각 최대 2건)
- 총 limit 5건
- 향후 pgvector 도입 시 = 임베딩 유사도 기반 정밀 매칭

## 호출 위치
- 파일: `src/agents/email_composer.py`
- 함수: `compose_email(lead_id, template_type, mode, template_id)`
- 모델: **Claude Sonnet 4.6** (자유 생성 균형)

## 안전망
- 발송 직전 검증 에이전트 (Guardian) 5종 자동 검증
- willogtest- 도메인이 아니면 발송 차단
