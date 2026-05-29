"""
뉴스레터 구독자 시드 (시연용)
- persons.metadata.newsletter_subscriber = true/false
- 일부 담당자를 구독자로 마킹 (다양한 분포 보이게)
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


def find_person(org_name: str, person_name: str | None = None) -> str | None:
    q = supabase.table("persons").select(
        "id, name, organizations(name)"
    ).execute()
    for p in q.data:
        org = (p.get("organizations") or {}).get("name", "")
        if org_name in org and (not person_name or person_name in (p.get("name") or "")):
            return p["id"]
    return None


def set_newsletter(person_id: str, subscribed: bool, days_since: int = 30):
    """persons.metadata.newsletter 갱신"""
    res = supabase.table("persons").select("metadata").eq("id", person_id).execute()
    meta = (res.data[0].get("metadata") if res.data else {}) or {}
    meta["newsletter"] = {
        "subscribed": subscribed,
        "subscribed_at": days_ago_iso(days_since) if subscribed else None,
    }
    supabase.table("persons").update({"metadata": meta}).eq("id", person_id).execute()


# 시연용: 다양한 분포
# - 셀트리온 김철수: 구독자 (SQL이라 영업 직접 + 뉴스레터 별도 트랙)
# - CJ제일제당 박영희: 구독자
# - 현대글로비스 이상훈: 구독자
# - Pfizer 윤지영: 구독자 (MQL — 너처링 + 뉴스레터 둘 다)
# - HMM 정민주: 구독자 (시퀀스 완료 후 뉴스레터로 유지)
# - 나머지: 비구독자
subscribers = [
    ("셀트리온", "김철수", 90),
    ("CJ제일제당", "박영희", 120),
    ("현대글로비스", "이상훈", 60),
    ("Pfizer", "윤지영", 200),
    ("HMM", "정민주", 30),
]

# 명시적으로 비구독자 표시 (없는 게 아니라 X 마킹)
explicit_non_subscribers = [
    ("Moderna", "Mike"),
    ("쿠팡", "Hong-seok"),
    ("ABC", "John"),
    ("Yamato", "Hiroshi"),
    ("DHL", "Sarah"),
    ("DHL", "Ivane"),
    ("DHL", "Matthew"),
]

print("📬 뉴스레터 구독 시드 시작\n")

applied = 0
for org, person, days in subscribers:
    pid = find_person(org, person)
    if not pid:
        print(f"⚠️ {org} - {person}: 담당자 없음")
        continue
    set_newsletter(pid, subscribed=True, days_since=days)
    print(f"  ✅ {org} - {person}: 구독자 ({days}일 전 구독)")
    applied += 1

print()
for org, person in explicit_non_subscribers:
    pid = find_person(org, person)
    if not pid:
        continue
    set_newsletter(pid, subscribed=False)
    print(f"  ❌ {org} - {person}: 비구독자")
    applied += 1

print(f"\n✅ {applied}건 적용\n")
print("Streamlit 새로고침 → 리드 목록에 '📬 뉴스레터' 컬럼·필터 확인")
