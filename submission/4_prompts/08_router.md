# 08. 라우팅 (Router)

## 역할
리드 분류 결과 + 국가 + 메모 → **영업팀 자동 배정**. SAL+ 단계만 영업 배정 (원칙).

## 입력
- lead·organization (industry·country·classification)
- 리드 단계

## 출력 (DB 갱신)
- `leads.assigned_team_id`
- `leads.assigned_at`
- `leads.assigned_to` (담당자, 옵션)

## 9개 팀 정의 (teams 테이블)

| 팀 ID | 팀명 | 담당 |
|---|---|---|
| sales_bio | **바이오사업부 영업** | 바이오·의약품 콜드체인 (셀트리온·SK바이오 등) |
| sales_pulse | **펄스 영업** | 식품·코스메틱·제지 등 비-콜드체인 일반 |
| sales_overseas | **해외법인 영업** | 외국 본사·글로벌 화주 |
| sales_research | **연구기·국책 영업** | KAIST·정부 과제·KIST 등 |
| sales_device | **디바이스 영업** | V5C·T70 디바이스 단건 판매 |
| sales_si | **SI·플랫폼 영업** | 고객사 ERP·TMS·WMS·SAP 연동, OKTA SSO 통합 |
| sales_unassigned | **분류 미정** | 다중 산업·복합 케이스 |
| marketing | **마케팅** | lead·MQL 단계 너처링 (영업 배정 X) |
| cx | **CX 응대** | 인바운드 문의 처리 |

## 라우팅 룰 (decide_team)

```
1. 단계 체크 — 영업 배정 가능 단계(SAL+)인지
   - SAL+ 아니면 → 영업 배정 X (반환 None or 'marketing')
   - 원칙: lead·MQL 단계 = 마케팅 너처링 (영업 X)

2. 외국 본사 키워드 (메모·회사명·도메인)
   → sales_overseas (해외법인)

3. 콜드체인 상품군 (바이오·의약품·식품·식자재·코스메틱·화학)
   → sales_bio (바이오사업부)

4. 비-콜드체인 상품군 (의류·제지·반도체·자동차 등)
   → sales_pulse (펄스 영업)

5. 디바이스 단건 (서비스 = "차량 관제"·"창고 모니터링"만)
   → sales_device

6. 국책·연구기 키워드 (KAIST·KIST·과학기술원·국가과제)
   → sales_research

7. SI·플랫폼 연계 서비스
   → sales_si

8. 다중 산업·복합 (위 모두 매칭 안 됨)
   → sales_unassigned (분류 미정)
```

## 핵심 함수
```python
def decide_team(lead: dict, person: dict, org: dict) -> str:
    """라우팅 룰 적용 — SAL+ 만 영업 배정. 룰 위주."""

    stage = lead.get("stage")
    # SAL+ 단계 확인 (원칙)
    if not is_sales_assignable(stage):
        return "marketing"  # 너처링 대상

    # 외국 본사
    if has_overseas_keyword(org, lead):
        return "sales_overseas"

    # 산업·상품군 기반 분기
    product_group = classification.get("product_group")
    if product_group in COLD_CHAIN_GROUPS:
        return "sales_bio"
    elif product_group in NON_COLD_GROUPS:
        return "sales_pulse"

    # ... (이하 룰 체인)

    return "sales_unassigned"
```

## 왜 룰만 쓰는가
- 영업팀 배정 = 도메인 룰 (조직 구조에 따라 결정)
- 일관성: 같은 산업 = 같은 팀 (영업 책임 명확)
- 새 룰 추가 = Python 코드 1줄 (룰 체인 확장)
- 감사 가능: "왜 이 팀이 배정?" = 룰 체인 따라 추적 가능

## 호출 위치
- 파일: `src/agents/router.py`
- 함수: `decide_team(lead, person, org) → team_id`
- 모델: **룰 (Python)**

## CLI
```bash
python -m src.agents.router "셀트리온"   # 1개 리드 라우팅
python -m src.agents.router --all         # 미배정 전체
```
