# 03. 수집 — 회사 추출 (Lead Collector)

## 역할
Tavily 검색 결과(snippet + URL)에서 **콜드체인·물류 화주/포워더 회사**를 JSON 배열로 추출. 도메인 매칭 엄격 (잘못 매칭 X).

## 입력
- Tavily 검색 결과 raw (title·URL·snippet)
- target_count (최대 추출 회사 수)

## 출력 (JSON 배열)
```json
[
  {
    "name": "셀트리온",
    "name_kr": "셀트리온",
    "name_en": "Celltrion",
    "domain": "celltrion.com",
    "industry": "pharma",
    "country": "KR",
    "stakeholder_type": "화주"
  }
]
```

## Hybrid 전략
- **Tavily 검색** → URL·snippet 수집 (외부 API)
- **Claude Sonnet 추출** → 회사명·도메인·산업·국가 구조화
- **도메인 매칭 엄격 룰** — 매칭 불확실 = `null` (잘못 매칭 절대 X)

## 시스템 프롬프트
```
아래 검색 결과에서 **콜드체인·물류 화주 또는 포워더 회사** 정보를
JSON 배열로 추출하세요.

검색 결과 ({len(candidates)}개):
{candidates_json}

## ⚠️ 도메인 매칭 규칙 (가장 중요)
- 도메인은 그 회사의 공식 사이트일 때만 채움.
- URL이 뉴스 기사·시장 리포트·블로그·플랫폼이면
  → 그 URL의 도메인은 절대 회사 도메인 아님.
  - 예: `koreabiomed.com/Zuellig-Pharma-한국진출`
    → koreabiomed.com은 매체. Zuellig의 도메인 X.
- 도메인 회사명 매칭 명확히 확인:
  - `celltrion.com` ↔ "Celltrion" / "셀트리온" — 일치 ✅
  - `dhl.com` ↔ "DHL" — 일치 ✅
  - `koreabiomed.com` ↔ "Zuellig Pharma" — 불일치 ❌ → `domain: null`
- 후보 도메인 리스트에 회사 공식 사이트가 없으면 `domain: null` (추측 X).

## 회사 선정 규칙
- 회사명만 추출 (시장 리포트·뉴스 매체·미디어 자체 X)
- 같은 회사 중복 X
- 한국어 이름·영어 이름 둘 다 있으면 둘 다
- 산업: bio·food·logistics·pharma·forwarder·shipper·warehouse
- 국가: KR·US·JP·SG·CN·VN·DE 등 ISO 2자리
- 이해관계자: 화주·포워더·선사·인프라사 중 하나

응답 형식 (JSON 배열만, 다른 텍스트·코드블록 X):
[ ... ]

최대 {target_count}개. **도메인 매칭 불확실하면 null** (잘못 매칭하지 말 것).
```

## 호출 위치
- 파일: `src/agents/lead_collector.py`
- 함수: `extract_companies(search_results, target_count)`
- 모델: **Claude Sonnet 4.6**

## 후속 처리
- Hunter Domain Search → 이메일 추출 (옵션)
- Normalizer로 회사명·도메인 표준화 + `willogtest-` 안전 변환
- DB 저장 (organizations + persons + leads)

## CLI
```bash
python -m src.agents.lead_collector "Korea cold chain pharma"
python -m src.agents.lead_collector --pipeline "한국 바이오 3개"
```
