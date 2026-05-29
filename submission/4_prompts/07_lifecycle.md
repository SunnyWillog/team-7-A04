# 07. 생애주기 (Lifecycle)

## 역할
점수 + 시그널로 **리드 funnel 단계 자동 결정**. lead_scorer와 분리된 별도 에이전트.

## 리드 funnel 7 단계

```
potential (잠재) → lead (콜드 발송됨) → MQL (콘텐츠 열람·관심)
              → SAL (영업 받아들임) → SQL (미팅 잡힘·진성 의향)
              → customer (계약 완료) / lost (이탈)
```

## 결정 규칙

| 점수 | 기본 단계 |
|---|---|
| 80+ | SQL |
| 65-79 | SAL |
| 50-64 | MQL |
| 30-49 | lead |
| 0-29 | potential |

### 영업 파이프라인 진입 보호
`metadata.in_pipeline = true` 회사 (영업 진행 중):
- `probability >= 50` → **SQL 강제**
- 기본 단계가 potential/lead/MQL이어도 → **SAL 이상 보장**

→ 자동 점수가 떨어져도 영업 파이프라인 진입 = 영업이 핸들링 중이라 단계 떨어뜨리지 않음.

## 단계별 자동 트리거

| 단계 | 자동 트리거 |
|---|---|
| **lead** | 너처링 시퀀스 Day 0 시작 |
| **MQL** | 너처링 시퀀스 진행 + open/click 시그널 추적 |
| **SAL** | Router 영업팀 자동 배정 (원칙: SAL+ 만) |
| **SQL** | SLA 카운트 시작 (미팅까지) |
| **customer** | 너처링 종료 + 사후 관리 |
| **lost** | 너처링 종료 + Re-engagement 캠페인 대상 |

## 단계별 다음 액션 (UI 가이드)

| 단계 | 다음 액션 |
|---|---|
| potential | 발굴 직후 — 콜드메일 1회 발송 |
| lead | 콜드 발송 후 응답 대기 → Day3 너처링 시작 |
| MQL | 콘텐츠 열람 활성 → 미팅 제안 메일 검토 |
| SAL | 영업 배정 — 라우팅된 팀이 후속 조치 |
| SQL | 미팅 일정 잡힘 — SLA 카운트 시작 |
| customer | 계약 완료 — 사후 관리 |
| lost | 이탈 — Re-engagement 캠페인 대상 |

## 핵심 함수
```python
def determine_stage(score: int, lead: dict | None = None) -> str:
    """점수 기반 stage. 영업 파이프라인 진입 시 최소 SAL 보장."""

def stage_label(stage: str) -> str:
    """한국어 라벨"""

def is_sales_assignable(stage: str) -> bool:
    """영업 배정 가능 — SAL+ 만"""

def is_nurturing_active(stage: str) -> bool:
    """너처링 진행 중 — lead·MQL"""

def next_action(stage: str) -> str:
    """단계별 다음 액션 가이드"""
```

## 왜 룰만 쓰는가
- 리드 funnel = 도메인 표준 (HubSpot·Pipedrive 등). 룰로 표현 가능
- 점수와 단계 = 1:1 매핑 + 보호 룰만 추가 → Claude 호출 불필요
- 감사 가능: "왜 SQL이 됐나" = 점수 + in_pipeline + probability 보면 됨

## 호출 위치
- 파일: `src/agents/lifecycle.py`
- lead_scorer에서 `determine_stage` import하여 점수 계산 후 stage 결정
- composer·router도 `is_sales_assignable`·`next_action` 활용

## 모델
- **룰 (Python)**. Claude 호출 X.

## CLI
```bash
python -m src.agents.lifecycle "셀트리온"
# 출력:
# 🔍 셀트리온 생애주기 분석
#    점수: 90
#    DB stage: SQL
#    계산 stage: SQL (영업 적합 리드)
#    영업 배정 가능: ✅
#    너처링 활성: ❌
#    다음 액션: 미팅 일정 잡힘 — SLA 카운트 시작
```
