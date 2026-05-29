"""
시연용 라이브 이벤트 추가
- 회사명·담당자명으로 리드 찾고 → email_events 추가 → 즉시 재계산
- 사용법:
    python src/scripts/live_event.py "현대글로비스" click
    python src/scripts/live_event.py "이상훈" reply
    python src/scripts/live_event.py "셀트리온 김철수" open --count 3

⚠️ 시연 전용. 실제 운영에선 SendGrid·Mailgun webhook이 자동 채움.
"""
from __future__ import annotations

import os
import sys
import argparse
from datetime import datetime, timezone
from dotenv import load_dotenv
from supabase import create_client

# scorer 재사용
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from src.agents.lead_scorer import score_lead

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

VALID_EVENTS = {"open", "click", "reply", "bounce", "unsubscribe"}


def find_lead(query: str) -> dict | None:
    """회사명·담당자명·이메일로 리드 검색 (가장 가까운 1건)"""
    res = supabase.table("leads").select(
        "id, score, stage, organizations(name), persons(name, email)"
    ).execute()

    matches = []
    for l in res.data or []:
        org = l.get("organizations") or {}
        person = l.get("persons") or {}
        target = f"{org.get('name', '')} {person.get('name', '')} {person.get('email', '')}"
        if query.lower() in target.lower():
            matches.append(l)

    if not matches:
        return None
    if len(matches) > 1:
        print(f"⚠️ '{query}' 매칭 {len(matches)}건. 가장 첫 매칭 사용:")
        for m in matches[:5]:
            org_name = (m.get("organizations") or {}).get("name", "?")
            person_name = (m.get("persons") or {}).get("name", "?")
            print(f"  - {org_name} - {person_name} (현 {m['score']}점 / {m['stage']})")
        print()
    return matches[0]


def add_event(lead_id: str, event_type: str, count: int = 1):
    """email_events에 라이브 이벤트 추가 (occurred_at = 지금)"""
    now = datetime.now(timezone.utc).isoformat()
    for i in range(count):
        supabase.table("email_events").insert({
            "lead_id": lead_id,
            "event_type": event_type,
            "occurred_at": now,
            "event_data": {"source": "live_demo", "i": i + 1},
        }).execute()


def main():
    parser = argparse.ArgumentParser(description="시연용 라이브 이벤트 추가")
    parser.add_argument("query", help="회사명·담당자명·이메일 (부분 매칭)")
    parser.add_argument("event_type", choices=sorted(VALID_EVENTS),
                        help="이벤트 종류")
    parser.add_argument("--count", "-n", type=int, default=1,
                        help="추가할 이벤트 개수 (기본 1)")
    args = parser.parse_args()

    # 1. 리드 찾기
    lead = find_lead(args.query)
    if not lead:
        print(f"❌ '{args.query}' 매칭 리드 없음")
        sys.exit(1)

    org_name = (lead.get("organizations") or {}).get("name", "?")
    person_name = (lead.get("persons") or {}).get("name", "?")
    before_score = lead["score"]
    before_stage = lead["stage"]

    print(f"🎯 대상: {org_name} - {person_name}")
    print(f"   이전: {before_score}점 ({before_stage})")
    print(f"   추가: {args.event_type} × {args.count}\n")

    # 2. 이벤트 추가
    add_event(lead["id"], args.event_type, args.count)

    # 3. 재계산
    print("🔄 점수 재계산 중...\n")
    result = score_lead(lead["id"])

    # 4. 변화 요약
    after_score = result["new_score"]
    after_stage = result["new_stage"]
    delta = after_score - before_score

    print("=" * 50)
    if delta > 0:
        print(f"📈 점수 상승: {before_score} → {after_score} (+{delta})")
    elif delta < 0:
        print(f"📉 점수 하락: {before_score} → {after_score} ({delta})")
    else:
        print(f"➖ 점수 동일: {after_score}점")

    if before_stage != after_stage:
        print(f"🎯 stage 전환: {before_stage} → {after_stage}")

    print("\n→ Streamlit 대시보드 새로고침해서 확인")


if __name__ == "__main__":
    main()
