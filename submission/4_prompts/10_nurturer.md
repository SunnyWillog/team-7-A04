# 10. 너처링 (Nurturer)

## 역할
lead·MQL 단계 리드에게 **Day 0/3/7/14/21 자동 시퀀스** 진행. 마케팅 담당.

## 입력
- 자동: leads 테이블에서 stage in ("lead", "MQL") + 마지막 발송 시점 체크
- 수동: `python -m src.agents.nurturer` CLI

## 출력
- composer 호출 → email_sent_log status='draft' 추가
- leads.metadata.nurturing 갱신 (`step`, `last_sent_at`, `terminated`, `reason`)

## 시퀀스 정의

| Day | 메일 타입 | 콘텐츠 강조 |
|---|---|---|
| **Day 0** | cold | 첫 소개 + 신규 기능 |
| **Day 3** | nurturing | case_study (셀트리온·CJ대한통운 등) |
| **Day 7** | nurturing | trend (위고비·홍해사태 등) |
| **Day 14** | nurturing | new_feature (V5C V2·T70·API v3) |
| **Day 21** | meeting_proposal | 미팅 제안 (SAL 도달 시) — 영업 핸드오프 |

## 종료 조건 (`terminated = true`)

| 사유 | 트리거 |
|---|---|
| **unsubscribed** | 수신거부 클릭 |
| **bounced** | 메일 bounce 누적 |
| **complained** | 스팸 신고 |
| **stage_upgrade** | SAL+ 도달 (영업이 핸들링) |
| **stage_lost** | Lost 처리 (영업 포기) |
| **completed** | Day 21 미팅 제안 후 응답 없음 → 30일 후 자동 종료 |

## 핵심 로직

```python
def nurture_all(dry_run=False):
    """
    모든 lead·MQL 리드 점검:
    1. 단계 검증 (lead·MQL만 진행)
    2. 종료 조건 체크 (unsubscribed·bounced·SAL+·lost)
    3. 마지막 발송 시점 + Day 단계 체크
    4. 도래한 Day → composer 호출 (status='draft')
    5. metadata.nurturing 갱신
    """
    for lead in fetch_active_nurturing_leads():
        if is_terminated(lead):
            continue
        next_day = compute_next_day(lead.metadata.nurturing)
        if next_day_due(lead, next_day):
            compose_and_queue(lead, day=next_day)
            update_nurturing_meta(lead, step=next_day)
```

## 영업·마케팅 분리

| 단계 | 너처링 진행 | 발송 승인 |
|---|---|---|
| **potential** | 시작 전 | (해당 없음 — 콜드 1회 발송 후 lead 전환) |
| **lead** | Day 0/3/7 진행 | **마케팅 승인** |
| **MQL** | Day 14/21 진행 | **마케팅 승인** |
| **SAL** | 너처링 종료 (`stage_upgrade`) | **영업 승인** (미팅 제안 메일) |
| **SQL** | 너처링 종료 | **영업 승인** |
| **lost** | 너처링 종료 | (해당 없음) |

→ 원칙: 영업 배정은 SAL+ 만. lead·MQL은 마케팅이 처리.

## 호출 위치
- 파일: `src/agents/nurturer.py`
- 함수: `nurture_all(dry_run=False)`
- 모델: composer 호출 → Claude Sonnet 4.6 (composer 내부)

## CLI
```bash
python -m src.agents.nurturer --dry-run     # 도래 확인만
python -m src.agents.nurturer               # 실제 메일 생성 (status='draft')
```

## 자동 스케줄링 (향후)
- 현재: 수동 CLI 또는 대시보드에서 트리거
- 향후: n8n cron / crontab으로 매일 09:00 자동 실행 (5-10분 작업)
