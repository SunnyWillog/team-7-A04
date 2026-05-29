# 06. 스코어링 (Scorer)

## 역할
리드의 **Fit + 행동 점수** 자동 계산 (0-100). 룰만 사용 (Python).

## 입력
- lead·person·organization·email_events

## 출력 (DB 갱신)
- `leads.score` (0-100)
- `lead_score_history` 1행 추가 (변화 이력)

## 점수 구조

```
총점 = Fit 점수 (최대 70) + 행동 점수 (최대 30) = 0-100
```

### Fit 점수 (Static — 회사·담당자 속성, 최대 70)

| 항목 | 점수 | 룰 |
|---|---|---|
| **산업** | 0-20 | 바이오·의약품 = 20 / 식품·식자재·반도체 = 15 / 화학·자동차 = 10 / 기타 = 5 |
| **규모** | 0-15 | 대기업 = 15 / 중견 = 10 / SMB = 5 |
| **직책** | 0-15 | CXO/임원 = 15 / 팀장·실장 = 10 / 매니저 = 7 / 사원 = 3 |
| **출처** | 0-10 | 박람회 = 10 / 자료 = 8 / 외부 발굴 = 5 / 수동 = 7 |
| **이메일 품질** | 0-10 | 회사 도메인 = 10 / Gmail 등 개인 = 3 |

### 행동 점수 (Dynamic — email_events 누적, 최대 30)

| 이벤트 | 점수 |
|---|---|
| **reply** (답장) | +15 |
| **click** (링크 클릭) | +8 |
| **open** (오픈) | +3 |
| **bounce** | -5 |
| **complaint** | -10 |

→ **recency weight**: 최근 이벤트 1.0 → 30일 전 0.5 → 90일 전 0.2 (시간 감쇠)
→ **cap 30**: 동일 종류 이벤트 다수 시 점수 cap 적용

## 핵심 함수
```python
def score_industry(org) -> tuple[int, str]
def score_size(org) -> tuple[int, str]
def score_title(person) -> tuple[int, str]
def score_source(lead) -> tuple[int, str]
def score_email_quality(person) -> tuple[int, str]

def compute_fit_score(lead, person, org) -> (score, breakdown)

def recency_weight(occurred_at) -> float
def compute_behavior_score(lead_id) -> (score, breakdown)

def score_lead(lead_id) -> dict  # 메인 진입
```

## 왜 룰만 쓰는가
- **결정적**: 같은 입력 = 같은 점수 (감사·디버깅 쉬움)
- **빠름**: 룰 = ~10ms vs Claude = ~1초
- **저비용**: 룰 = $0 (총 200건 점수 = 0원)
- **투명**: 점수 변화 이력 분해 표 가능 (UI 상세에서 표시)

## 호출 위치
- 파일: `src/agents/lead_scorer.py`
- 함수: `score_lead(lead_id)` / `score_all()`
- 모델: **룰 (Python)**

## CLI
```bash
python -m src.agents.lead_scorer "셀트리온"
python -m src.agents.lead_scorer            # 전체
```
