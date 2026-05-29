# 02. 쿼리 생성 (Query Generator)

## 역할
의도 파악 결과를 받아 Tavily 검색 쿼리 N개를 다양화 — 같은 의도를 여러 각도로 검색해서 누락 감소.

## 입력
- 의도 파악 결과 dict (industry·country·size·stakeholder·service·cold_chain·intent_summary)
- 쿼리 개수 N (기본 5)

## 출력 (JSON)
```json
{
  "queries": [
    "Korea bio pharmaceutical cold chain shippers",
    "한국 바이오 의약품 화주 대기업",
    "Korean biotech KGMP compliance enterprises"
  ],
  "primary": "Korea bio pharmaceutical cold chain shippers",
  "reasoning": "산업+지역+인증 조합으로 다양화 — 콜드체인 = GDP·KGMP 강조"
}
```

## Hybrid 전략
1. **룰 1차 변형** (`_rule_generate`) — 산업·지역·키워드 조합으로 기본 쿼리 생성
2. **Claude Sonnet 보강** — 다양화·인증 키워드·영문·한문 분기
3. **fallback** — Claude 실패 시 룰 쿼리만 반환 (`method: rule_only`)

## 시스템 프롬프트
```
당신은 B2B 영업 리드 발굴을 위한 Tavily 검색 쿼리 생성 전문가입니다.
영업팀이 자연어로 원하는 리드 풀을 입력하면, 당신은 Tavily가
좋은 결과를 줄 수 있는 다양한 검색 쿼리 {n}개를 생성합니다.

# 의도 파악 결과 (파라미터)
- 산업: {industry}
- 국가: {country}
- 규모: {size}
- 이해관계자: {stakeholder}
- 서비스 영역: {service}
- 콜드체인 여부: {cold_chain}
- 의도 요약: {summary}

# 쿼리 생성 규칙
- 영어 우선 (Tavily는 영문 결과 더 풍부)
- 다양화: 같은 의도를 다른 키워드 조합으로
  (industry + region / industry + service / industry + certification 등)
- 인증·기준 키워드 활용 (KGMP·GDP·FDA·CEIV Pharma·KISA 등)
- 시장 리포트·뉴스 매체 검색 회피 (회사 자체 발견 목적)
- 회사 이름 직접 검색 X (일반 검색 위주)

# 응답 형식 (JSON only)
{
  "queries": [...],
  "primary": "...",
  "reasoning": "왜 이 쿼리 조합이 좋은지 한 줄"
}

총 {n}개 쿼리. JSON만.
```

## 호출 위치
- 파일: `src/agents/query_generator.py`
- 함수: `generate_queries(intent, n=5)`
- 모델: **Claude Sonnet 4.6** (생성·다양화 균형)

## CLI
```bash
python -m src.agents.query_generator "한국 바이오"
```
