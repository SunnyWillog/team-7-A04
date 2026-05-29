"""
A-04 시연용 가짜 데이터 삽입
- 윌로그 영업 시나리오 (한국·해외·다양한 단계)
- 대시보드에 보일 데이터
"""
import os
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from supabase import create_client

# .env 로드
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    print("❌ .env에 SUPABASE_URL·SUPABASE_SERVICE_ROLE_KEY 입력 필요")
    exit(1)

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
print(f"✅ Supabase 연결: {SUPABASE_URL}")

# ─────────────────────────────────────────────
# 1. organizations (10개)
# ─────────────────────────────────────────────
orgs_data = [
    {"name": "셀트리온", "name_kr": "셀트리온", "name_en": "Celltrion",
     "domain": "celltrion.com", "country": "KR", "industry": "바이오의약품",
     "stakeholder_type": "화주", "product_group": "바이오·코스메틱",
     "service_inquiry_type": "바이오", "size_category": "대기업"},
    {"name": "CJ제일제당", "name_kr": "CJ제일제당", "name_en": "CJ CheilJedang",
     "domain": "cj.co.kr", "country": "KR", "industry": "식품",
     "stakeholder_type": "화주", "product_group": "식품",
     "service_inquiry_type": "국제운송", "size_category": "대기업"},
    {"name": "현대글로비스", "name_kr": "현대글로비스", "name_en": "Hyundai Glovis",
     "domain": "glovis.net", "country": "KR", "industry": "물류",
     "stakeholder_type": "포워더", "product_group": "기타",
     "service_inquiry_type": "국제운송", "size_category": "대기업"},
    {"name": "HMM", "name_kr": "에이치엠엠", "name_en": "HMM",
     "domain": "hmm21.com", "country": "KR", "industry": "해운",
     "stakeholder_type": "선사", "product_group": "귀중품",
     "service_inquiry_type": "국제운송", "size_category": "대기업"},
    {"name": "쿠팡", "name_kr": "쿠팡", "name_en": "Coupang",
     "domain": "coupang.com", "country": "KR", "industry": "이커머스·물류",
     "stakeholder_type": "화주", "product_group": "식품",
     "service_inquiry_type": "SI", "size_category": "대기업"},
    {"name": "Pfizer Korea", "name_kr": "한국화이자제약", "name_en": "Pfizer Korea",
     "domain": "pfizer.co.kr", "country": "KR", "industry": "바이오의약품",
     "stakeholder_type": "화주", "product_group": "바이오·코스메틱",
     "service_inquiry_type": "바이오", "size_category": "대기업"},
    {"name": "ABC Logistics Singapore", "name_en": "ABC Logistics",
     "domain": "abclogistics.sg", "country": "SG", "industry": "물류",
     "stakeholder_type": "포워더", "product_group": "기타",
     "service_inquiry_type": "국제운송", "size_category": "중견"},
    {"name": "Yamato Cold Chain", "name_kr": "야마토 콜드체인", "name_en": "Yamato Cold Chain",
     "domain": "yamato-coldchain.jp", "country": "JP", "industry": "콜드체인 물류",
     "stakeholder_type": "포워더", "product_group": "식품",
     "service_inquiry_type": "차량", "size_category": "대기업"},
    {"name": "DHL Express US", "name_en": "DHL Express US",
     "domain": "dhl.com", "country": "US", "industry": "글로벌 물류",
     "stakeholder_type": "포워더", "product_group": "기타",
     "service_inquiry_type": "국제운송", "size_category": "대기업"},
    {"name": "Moderna Therapeutics", "name_en": "Moderna",
     "domain": "modernatx.com", "country": "US", "industry": "바이오의약품",
     "stakeholder_type": "화주", "product_group": "바이오·코스메틱",
     "service_inquiry_type": "바이오", "size_category": "대기업"},
]

print("\n📦 organizations 삽입 중...")
org_ids = {}
for org in orgs_data:
    result = supabase.table("organizations").insert(org).execute()
    org_ids[org["name"]] = result.data[0]["id"]
    print(f"  ✅ {org['name']}")

# ─────────────────────────────────────────────
# 2. persons (담당자 10개)
# ─────────────────────────────────────────────
persons_data = [
    {"name": "김철수", "email": "chulsoo.kim@celltrion.com", "title": "콜드체인 매니저",
     "language": "ko", "is_official_email": False, "org": "셀트리온"},
    {"name": "박영희", "email": "info@cj.co.kr", "title": "글로벌 영업팀",
     "language": "ko", "is_official_email": True, "org": "CJ제일제당"},
    {"name": "이상훈", "email": "sales@glovis.net", "title": "콜드체인 영업",
     "language": "ko", "is_official_email": True, "org": "현대글로비스"},
    {"name": "정민주", "email": "minjoo.jung@hmm21.com", "title": "민감화물 PM",
     "language": "ko", "is_official_email": False, "org": "HMM"},
    {"name": "Hong-seok Lee", "email": "partnership@coupang.com", "title": "SI 사업개발",
     "language": "ko", "is_official_email": True, "org": "쿠팡"},
    {"name": "윤지영", "email": "jiyoung.yoon@pfizer.co.kr", "title": "콜드체인 품질",
     "language": "ko", "is_official_email": False, "org": "Pfizer Korea"},
    {"name": "John Tan", "email": "john.tan@abclogistics.sg", "title": "Operations Director",
     "language": "en", "is_official_email": False, "org": "ABC Logistics Singapore"},
    {"name": "Hiroshi Sato", "email": "h.sato@yamato-coldchain.jp", "title": "Cold Chain Manager",
     "language": "ja", "is_official_email": False, "org": "Yamato Cold Chain"},
    {"name": "Sarah Williams", "email": "sarah.w@dhl.com", "title": "Solutions Engineer",
     "language": "en", "is_official_email": False, "org": "DHL Express US"},
    {"name": "Dr. Mike Chen", "email": "m.chen@modernatx.com", "title": "Supply Chain Director",
     "language": "en", "is_official_email": False, "org": "Moderna Therapeutics"},
]

print("\n👤 persons 삽입 중...")
person_ids = {}
for p in persons_data:
    org_name = p.pop("org")
    p["organization_id"] = org_ids[org_name]
    result = supabase.table("persons").insert(p).execute()
    person_ids[p["email"]] = result.data[0]["id"]
    print(f"  ✅ {p['name']} ({org_name})")

# ─────────────────────────────────────────────
# 3. leads (단계별 분포)
# ─────────────────────────────────────────────
now = datetime.now(timezone.utc)
leads_data = [
    # SQL 단계 (미팅 잡힘)
    {"source": "exhibition", "source_detail": "MAT 2026",
     "score": 92, "stage": "SQL",
     "email": "chulsoo.kim@celltrion.com",
     "bant_budget": True, "bant_authority": True, "bant_need": True, "bant_timeline": True},
    {"source": "webform", "source_detail": "willog.io/contact",
     "score": 85, "stage": "SQL",
     "email": "minjoo.jung@hmm21.com",
     "bant_budget": True, "bant_authority": True, "bant_need": True, "bant_timeline": False},
    # SAL 단계 (영업 수락)
    {"source": "email", "source_detail": "sales@",
     "score": 78, "stage": "SAL",
     "email": "info@cj.co.kr"},
    {"source": "tavily", "source_detail": "외부 발굴",
     "score": 75, "stage": "SAL",
     "email": "sarah.w@dhl.com"},
    # MQL 단계
    {"source": "exhibition", "source_detail": "SCM Fair 2026",
     "score": 68, "stage": "MQL",
     "email": "sales@glovis.net"},
    {"source": "webform", "source_detail": "willog.io/contact",
     "score": 65, "stage": "MQL",
     "email": "jiyoung.yoon@pfizer.co.kr"},
    {"source": "tavily", "source_detail": "외부 발굴",
     "score": 62, "stage": "MQL",
     "email": "john.tan@abclogistics.sg"},
    # 리드 단계 (콜드)
    {"source": "tavily", "source_detail": "외부 발굴",
     "score": 45, "stage": "lead",
     "email": "h.sato@yamato-coldchain.jp"},
    {"source": "tavily", "source_detail": "외부 발굴",
     "score": 40, "stage": "lead",
     "email": "m.chen@modernatx.com"},
    # 잠재 (분류 전)
    {"source": "tavily", "source_detail": "외부 발굴",
     "score": 25, "stage": "potential",
     "email": "partnership@coupang.com"},
]

print("\n🎯 leads 삽입 중...")
lead_ids = []
for lead in leads_data:
    email = lead.pop("email")
    lead["person_id"] = person_ids[email]
    # organization_id는 persons 통해 자동 매핑됨 (또는 직접 입력)
    person = supabase.table("persons").select("organization_id").eq("id", lead["person_id"]).execute()
    lead["organization_id"] = person.data[0]["organization_id"]
    lead["sla_deadline"] = (now + timedelta(hours=24)).isoformat()
    result = supabase.table("leads").insert(lead).execute()
    lead_ids.append(result.data[0]["id"])
    print(f"  ✅ {email} → {lead['stage']} ({lead['score']}점)")

# ─────────────────────────────────────────────
# 4. lead_score_history (몇 건)
# ─────────────────────────────────────────────
print("\n📊 lead_score_history 삽입 중...")
for lid in lead_ids[:5]:
    supabase.table("lead_score_history").insert({
        "lead_id": lid,
        "delta": 30,
        "reason": "MAT 박람회 출처",
        "new_score": 30,
        "triggered_by": "auto"
    }).execute()
print(f"  ✅ 5건 history 추가")

# ─────────────────────────────────────────────
# 5. email_events (몇 건)
# ─────────────────────────────────────────────
print("\n📧 email_events 삽입 중...")
events = [
    {"lead_id": lead_ids[0], "event_type": "open"},
    {"lead_id": lead_ids[0], "event_type": "click"},
    {"lead_id": lead_ids[0], "event_type": "reply"},
    {"lead_id": lead_ids[1], "event_type": "open"},
    {"lead_id": lead_ids[2], "event_type": "open"},
    {"lead_id": lead_ids[3], "event_type": "open"},
    {"lead_id": lead_ids[3], "event_type": "click"},
]
for e in events:
    supabase.table("email_events").insert(e).execute()
print(f"  ✅ {len(events)}건 events 추가")

# ─────────────────────────────────────────────
# 6. guardian_logs (시연용)
# ─────────────────────────────────────────────
print("\n🛡️ guardian_logs 삽입 중...")
gl = [
    {"target_type": "email", "target_id": lead_ids[0],
     "check_type": "hallucination", "result": "passed", "confidence": 0.95,
     "reasoning": "case study 인용 사실 일치"},
    {"target_type": "email", "target_id": lead_ids[1],
     "check_type": "unsubscribe", "result": "passed", "confidence": 1.0,
     "reasoning": "수신거부 명단에 없음"},
    {"target_type": "routing", "target_id": lead_ids[2],
     "check_type": "legal", "result": "needs_review", "confidence": 0.7,
     "reasoning": "외부 발굴 리드 — 사람 검토 권장"},
]
for g in gl:
    supabase.table("guardian_logs").insert(g).execute()
print(f"  ✅ {len(gl)}건 guardian logs")

# ─────────────────────────────────────────────
# 완료 통계
# ─────────────────────────────────────────────
print("\n" + "="*50)
print("✅ 시연용 가짜 데이터 삽입 완료")
print("="*50)
print(f"organizations: {len(orgs_data)}개")
print(f"persons:       {len(persons_data)}명")
print(f"leads:         {len(leads_data)}건")
print(f"  SQL:         {sum(1 for l in leads_data if l['stage']=='SQL')}건")
print(f"  SAL:         {sum(1 for l in leads_data if l['stage']=='SAL')}건")
print(f"  MQL:         {sum(1 for l in leads_data if l['stage']=='MQL')}건")
print(f"  lead:        {sum(1 for l in leads_data if l['stage']=='lead')}건")
print(f"  potential:   {sum(1 for l in leads_data if l['stage']=='potential')}건")
print(f"email_events:  {len(events)}건")
print(f"guardian_logs: {len(gl)}건")
