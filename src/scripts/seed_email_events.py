"""
email_events 모킹 시드 — 시연용 행동 점수 검증

리드별 다양한 행동 패턴:
- 셀트리온 김철수 (SQL 후보): open 3 + click 2 + reply 1 = 강한 행동
- CJ 박영희 (SAL): open 5 + click 1 = 중간
- 현대글로비스 이상훈 (MQL): open 2 = 약한
- DHL Sarah (SAL 유지): open 1 + click 1 = 약한
- 나머지 = 행동 없음 (정적 점수만)

⚠️ 실제 운영에선 SendGrid·Mailgun webhook으로 자동 수집.
"""
from __future__ import annotations

import os
import random
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


def days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


# 리드 매핑 — 회사명·담당자명으로 찾기
def find_lead(org_name: str, person_name: str | None = None) -> str | None:
    q = supabase.table("leads").select(
        "id, organizations(name), persons(name)"
    ).execute()
    for l in q.data:
        org = l.get("organizations") or {}
        person = l.get("persons") or {}
        if org_name in (org.get("name") or ""):
            if not person_name or person_name in (person.get("name") or ""):
                return l["id"]
    return None


# 시연용 행동 패턴
patterns = [
    # 강한 행동 — SQL 후보
    ("셀트리온", "김철수", [
        ("open", 2),    # 2일 전
        ("open", 5),    # 5일 전
        ("open", 10),   # 10일 전
        ("click", 3),
        ("click", 8),
        ("reply", 1),
    ]),
    # 중간 — SAL
    ("CJ제일제당", "박영희", [
        ("open", 1),
        ("open", 4),
        ("open", 7),
        ("open", 15),
        ("open", 25),
        ("click", 6),
    ]),
    # 약한 — MQL 유지
    ("현대글로비스", "이상훈", [
        ("open", 12),
        ("open", 20),
    ]),
    # 약한 외국 lead
    ("DHL Express", "Sarah", [
        ("open", 3),
        ("click", 10),
    ]),
    # 오래된 행동 (recency 약함) — 점수 거의 안 오름
    ("HMM", None, [
        ("open", 60),
        ("open", 80),
        ("click", 45),
    ]),
]

print("📧 email_events 모킹 시드 시작\n")
inserted = 0
skipped = 0

for org_name, person_name, events in patterns:
    lead_id = find_lead(org_name, person_name)
    if not lead_id:
        print(f"⚠️ {org_name} - {person_name or '*'}: 리드 없음 → 건너뜀")
        skipped += 1
        continue

    print(f"📨 {org_name} - {person_name or '*'} ({len(events)} 이벤트)")
    for event_type, days in events:
        supabase.table("email_events").insert({
            "lead_id": lead_id,
            "event_type": event_type,
            "occurred_at": days_ago(days),
            "event_data": {"days_ago": days, "mock": True},
        }).execute()
        print(f"  + {event_type} ({days}일 전)")
        inserted += 1
    print()

print("=" * 50)
print(f"✅ 시드 완료 — 삽입 {inserted}건 / 건너뜀 {skipped}건")
print("\n다음 단계:")
print("  python -m src.agents.lead_scorer   # 전체 재계산")
