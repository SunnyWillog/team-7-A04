# 01. 의도 파악 (Intent Parser)

## 역할
사용자 자연어 쿼리(예: "한국 바이오 대기업 5개")를 8개 파라미터로 추출 — 후속 쿼리 생성·수집 단계의 입력.

## 입력
- 자연어 쿼리 (영업·마케팅의 한 줄 요청)

## 출력 (JSON)
```json
{
  "industry": "바이오·의약품",
  "country": "KR",
  "size": "대기업",
  "count": 5,
  "stakeholder": "화주",
  "service": null,
  "cold_chain": true,
  "intent_summary": "한국 바이오 대기업 콜드체인 리드 발굴"
}
```

## Hybrid 전략
1. **룰 1차 추출** (`rule_extract`) — 정규표현식으로 산업·국가·규모·숫자·키워드 매칭. 빠르고 결정적.
2. **Claude Haiku 보강** (`claude_extract`) — 룰 miss 또는 모호한 부분만 보강.
3. **fallback** — Claude 실패 시 룰 결과 그대로 반환.

## 시스템 프롬프트 (Claude 보강 호출)
```
당신은 영업 리드 발굴 쿼리의 의도 파악 전문가입니다.

# 사용자 자연어 쿼리
"{query}"

# 룰 기반 1차 추출 결과
{rule_result_json}

# 보강할 차원 (모르면 null)
- industry: 바이오·의약품 / 코스메틱 / 식품·식자재 / 의류 / 제지 /
           귀중품·고가화물 / 소재·부품·장비 / 반도체 / 화학 / 자동차 부품 / 물류 / 기타
- country: KR / JP / US / SG / CN / VN / DE 등 ISO 2자리
- size: 대기업 / 중견 / SMB / null
- count: 1-1000 사이 정수 / null (명시 안 했으면 기본 5)
- stakeholder: 화주 / 포워더 / 선사 / 인프라사 / null
- service: 국제운송 / 차량 관제 / 창고 모니터링 / SI·플랫폼 연계 / 기타 / null
- cold_chain: true / false / null
- intent_summary: 한 줄 요약 (영업 입장)

# 응답 형식 (JSON only)
{ ... }

JSON만.
```

## 호출 위치
- 파일: `src/agents/intent_parser.py`
- 함수: `parse_intent(query) → rule_extract + claude_extract`
- 모델: **Claude Haiku 4.5** (빠른 분류)

## CLI
```bash
python -m src.agents.intent_parser "한국 바이오 대기업 5개"
```
