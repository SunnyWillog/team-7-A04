"""
너처링 시연용 상태 시드
- 일부 리드에 nurturing.step·last_sent_at 미리 설정
- 다양한 케이스 (Day 도래 / 아직 / 종료) 보이게
"""
from __future__ import annotations

import os
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


def days_ago_iso(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()


def find_lead(org_name: str, person_name: str | None = None) -> str | None:
    q = supabase.table("leads").select(
        "id, organizations(name), persons(name)"
    ).execute()
    for l in q.data:
        org = (l.get("organizations") or {}).get("name", "")
        person = (l.get("persons") or {}).get("name", "")
        if org_name in org and (not person_name or person_name in person):
            return l["id"]
    return None


def set_nurturing(lead_id: str, step: int, days_since_last_sent: int | None,
                  terminated: bool = False, reason: str | None = None,
                  content_type: str | None = None):
    """leads.metadata.nurturing 갱신"""
    res = supabase.table("leads").select("metadata").eq("id", lead_id).execute()
    meta = (res.data[0].get("metadata") if res.data else {}) or {}

    last_sent = days_ago_iso(days_since_last_sent) if days_since_last_sent is not None else None

    meta["nurturing"] = {
        "step": step,
        "last_sent_at": last_sent,
        "terminated": terminated,
        "reason": reason,
        "content_type": content_type,
    }
    supabase.table("leads").update({"metadata": meta}).eq("id", lead_id).execute()


# ─────────────────────────────────────────────
# 시연 케이스
# ─────────────────────────────────────────────
# Step 정의: 1=Day0 / 2=Day3 / 3=Day7 / 4=Day14 / 5=Day21
patterns = [
    # 1. 시퀀스 시작 안 함 (step 0) — 오늘 Day 0 도래
    #   → 너처링 실행하면 Step 1 (case_study) 발송됨
    ("Pfizer Korea", "윤지영", 0, None, False, None),

    # 2. Step 1 완료 후 4일 지남 — Step 2 도래 (Day 3 < 4)
    #   → 실행하면 Step 2 (trend) 발송됨
    ("ABC Logistics", "John Tan", 1, 4, False, "case_study"),

    # 3. Step 2 완료 후 1일 지남 — 아직 도래 X (Day 7-3=4일 기다려야)
    #   → 스킵됨
    ("Yamato Cold", "Hiroshi", 2, 1, False, "trend"),

    # 4. Step 3 완료 후 8일 지남 — Step 4 도래 (Day 14-7=7일 < 8)
    #   → 실행하면 Step 4 (case_study) 발송됨
    ("Moderna", "Mike", 3, 8, False, "new_feature"),

    # 5. 답장 받아서 종료 (이미)
    ("쿠팡", "Hong-seok", 2, 5, True, "trend"),

    # 6. 시퀀스 완료 (Step 5 끝)
    ("HMM", "정민주", 5, 3, True, None),
]

print("📅 너처링 상태 시드 시작\n")
applied = 0

for org_name, person_name, step, days_since, terminated, content in patterns:
    lead_id = find_lead(org_name, person_name)
    if not lead_id:
        print(f"⚠️ {org_name} - {person_name}: 리드 없음")
        continue

    reason = "replied" if terminated and step != 5 else ("sequence_completed" if step == 5 else None)
    set_nurturing(lead_id, step, days_since, terminated, reason, content)

    state_desc = (
        f"Step {step}"
        + (f" / {days_since}일 전 마지막 발송" if days_since is not None else " / 시작 안 함")
        + (f" / 종료 ({reason})" if terminated else "")
    )
    print(f"  ✅ {org_name} - {person_name}: {state_desc}")
    applied += 1

print(f"\n✅ {applied}건 적용\n")
print("다음 단계:")
print("  python -m src.agents.nurturer --dry-run   # 도래 여부만 확인")
print("  python -m src.agents.nurturer             # 실제 메일 생성")
