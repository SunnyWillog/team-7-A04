"""
사업전략 자료 기반 리드 5명 추가
- 자료의 실제 회사 + willogtest- 도메인 변환 (안전)
- 담당자 이름·전화번호 = 가공 (자료 진짜 정보 X)
- 산업·니즈·level은 자료 기반
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


# 자료 기반 회사 (회사명만 + willogtest- 변환 + 가공 담당자)
new_leads = [
    {
        "org": {
            "name": "깨끗한나라",
            "name_kr": "깨끗한나라",
            "name_en": "KleanNara",
            "domain": "willogtest-kkclean.com",
            "industry": "제지·생활용품",
            "country": "KR",
            "stakeholder_type": "화주",
            "product_group": "제지",
            "service_inquiry_type": "차량 관제",
            "size_category": "중견",
            "employee_count": 800,
        },
        "person": {
            "name": "최성호",
            "email": "sungho.choi@willogtest-kkclean.com",
            "title": "물류팀 차장",
            "language": "ko",
            "is_official_email": False,
        },
        "lead": {
            "source": "exhibition",
            "source_detail": "MAT 2026",
            "stage": "MQL",
            "score": 60,  # lead_scorer가 재계산할 거
        },
    },
    {
        "org": {
            "name": "SCL헬스케어",
            "name_kr": "SCL헬스케어",
            "name_en": "SCL Healthcare",
            "domain": "willogtest-sclhc.com",
            "industry": "바이오·의약품",
            "country": "KR",
            "stakeholder_type": "화주",
            "product_group": "바이오",
            "service_inquiry_type": "차량+박스 콜드체인",
            "size_category": "중견",
            "employee_count": 500,
        },
        "person": {
            "name": "정수민",
            "email": "smjeong@willogtest-sclhc.com",
            "title": "콜드체인 PM",
            "language": "ko",
            "is_official_email": False,
        },
        "lead": {
            "source": "exhibition",
            "source_detail": "MAT 2026",
            "stage": "MQL",
            "score": 55,
        },
    },
    {
        "org": {
            "name": "동진쎄미켐",
            "name_kr": "동진쎄미켐",
            "name_en": "Dongjin Semichem",
            "domain": "willogtest-dongjin.com",
            "industry": "반도체·소재",
            "country": "KR",
            "stakeholder_type": "화주",
            "product_group": "반도체 소부장",
            "service_inquiry_type": "GW 차량 관제",
            "size_category": "대기업",
            "employee_count": 2500,
        },
        "person": {
            "name": "박준영",
            "email": "junyoung.park@willogtest-dongjin.com",
            "title": "공정·운송 매니저",
            "language": "ko",
            "is_official_email": False,
        },
        "lead": {
            "source": "webform",
            "source_detail": "공식 사이트 견적 문의",
            "stage": "lead",
            "score": 45,
        },
    },
    {
        "org": {
            "name": "면사랑",
            "name_kr": "면사랑",
            "name_en": "Myunsarang",
            "domain": "willogtest-myunsarang.com",
            "industry": "식품·식자재",
            "country": "KR",
            "stakeholder_type": "화주",
            "product_group": "식품 유통",
            "service_inquiry_type": "GW 차량 온도",
            "size_category": "중견",
            "employee_count": 400,
        },
        "person": {
            "name": "이미경",
            "email": "mkyung.lee@willogtest-myunsarang.com",
            "title": "물류운영 팀장",
            "language": "ko",
            "is_official_email": False,
        },
        "lead": {
            "source": "exhibition",
            "source_detail": "MAT 2026",
            "stage": "MQL",
            "score": 58,
        },
    },
    {
        "org": {
            "name": "한국파렛트풀",
            "name_kr": "한국파렛트풀",
            "name_en": "Korea Pallet Pool",
            "domain": "willogtest-kpp.co.kr",
            "industry": "물류 인프라",
            "country": "KR",
            "stakeholder_type": "인프라사",
            "product_group": "팔레트",
            "service_inquiry_type": "팔레트 온습도",
            "size_category": "중견",
            "employee_count": 300,
        },
        "person": {
            "name": "윤재호",
            "email": "jaeho.yoon@willogtest-kpp.co.kr",
            "title": "신사업 기획",
            "language": "ko",
            "is_official_email": False,
        },
        "lead": {
            "source": "exhibition",
            "source_detail": "SCM Fair 2026",
            "stage": "lead",
            "score": 40,
        },
    },
]


print(f"📦 사업전략 자료 기반 리드 {len(new_leads)}건 추가 중...\n")

added = 0
for item in new_leads:
    org = item["org"]
    person = item["person"]
    lead = item["lead"]

    # 1) organization 중복 체크
    exist = supabase.table("organizations").select("id").eq("domain", org["domain"]).execute()
    if exist.data:
        org_id = exist.data[0]["id"]
        print(f"  ↪ {org['name']}: org 이미 존재 — 재사용 ({org_id[:8]}...)")
    else:
        org_res = supabase.table("organizations").insert(org).execute()
        org_id = org_res.data[0]["id"]
        print(f"  ✅ org 생성: {org['name']} ({org_id[:8]}...)")

    # 2) person 중복 체크
    pexist = supabase.table("persons").select("id").eq("email", person["email"]).execute()
    if pexist.data:
        person_id = pexist.data[0]["id"]
        print(f"     ↪ person 이미 존재 — 재사용")
    else:
        person_data = {**person, "organization_id": org_id}
        person_res = supabase.table("persons").insert(person_data).execute()
        person_id = person_res.data[0]["id"]
        print(f"     ✅ person: {person['name']} ({person['title']})")

    # 3) lead 추가 (org+person 중복은 OK — 다른 출처일 수 있음)
    lead_data = {
        **lead,
        "person_id": person_id,
        "organization_id": org_id,
    }
    lead_res = supabase.table("leads").insert(lead_data).execute()
    print(f"     ✅ lead: {lead['source']}/{lead['source_detail']} · {lead['stage']} · {lead['score']}점\n")
    added += 1

print("=" * 50)
print(f"✅ {added}건 추가 완료")
print("\n다음 단계 권장:")
print("  python -m src.agents.lead_scorer   # 새 리드 점수·stage 자동 재계산")
print("  Streamlit 새로고침 → 리드 목록에 5건 추가 확인")
