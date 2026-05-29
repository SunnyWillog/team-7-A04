"""
시연용 메일 작성 트리거
- 사용법:
  python src/scripts/compose_demo_email.py            # 자동 선택 (점수 최고)
  python src/scripts/compose_demo_email.py <lead_id>  # 특정 리드
  python src/scripts/compose_demo_email.py --all      # 4가지 타입 시연 (콜드·너처링·미팅·CX)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.agents.email_composer import compose_email
from supabase import create_client
from dotenv import load_dotenv

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


def pick_demo_leads():
    """4가지 타입 시연용 리드 자동 선택"""
    leads_by_type = {}

    # 1. 미팅 제안 (exhibition + SQL/SAL)
    res = (
        supabase.table("leads")
        .select("id, score, source, stage, persons(name), organizations(name)")
        .eq("source", "exhibition")
        .in_("stage", ["SQL", "SAL"])
        .limit(1)
        .execute()
    )
    if res.data:
        leads_by_type["미팅 제안"] = res.data[0]

    # 2. 너처링 (exhibition + MQL/lead)
    res = (
        supabase.table("leads")
        .select("id, score, source, stage, persons(name), organizations(name)")
        .eq("source", "exhibition")
        .in_("stage", ["MQL", "lead"])
        .limit(1)
        .execute()
    )
    if res.data:
        leads_by_type["너처링"] = res.data[0]

    # 3. 콜드 (tavily)
    res = (
        supabase.table("leads")
        .select("id, score, source, stage, persons(name), organizations(name)")
        .eq("source", "tavily")
        .limit(1)
        .execute()
    )
    if res.data:
        leads_by_type["콜드"] = res.data[0]

    # 4. CX 응대 (email)
    res = (
        supabase.table("leads")
        .select("id, score, source, stage, persons(name), organizations(name)")
        .eq("source", "email")
        .limit(1)
        .execute()
    )
    if res.data:
        leads_by_type["CX 응대"] = res.data[0]

    return leads_by_type


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--all":
        # 4가지 타입 한 번에 시연
        leads = pick_demo_leads()
        if not leads:
            print("❌ 데모 리드 없음")
            return

        print(f"🎬 다양한 타입 메일 시연 — 총 {len(leads)}건\n")
        for type_label, lead in leads.items():
            print("=" * 60)
            print(f"📨 [{type_label}] {lead['organizations']['name']} - {lead['persons']['name']}")
            print(f"   출처: {lead['source']} / 단계: {lead['stage']} / 점수: {lead['score']}")
            print("=" * 60)
            compose_email(lead["id"])
            print("\n\n")

    elif len(sys.argv) > 1:
        # 특정 lead_id
        compose_email(sys.argv[1])

    else:
        # 자동 선택 (점수 최고)
        res = (
            supabase.table("leads")
            .select("id, score, persons(name, email), organizations(name)")
            .order("score", desc=True)
            .limit(1)
            .execute()
        )
        if not res.data:
            print("❌ 리드 없음")
            return
        lead = res.data[0]
        print(f"🎯 자동 선택: {lead['organizations']['name']} - {lead['persons']['name']} ({lead['score']}점)\n")
        compose_email(lead["id"])


if __name__ == "__main__":
    main()
