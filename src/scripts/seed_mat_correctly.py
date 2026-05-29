"""mat_리드·mat_명함리드를 정확한 컬럼명으로 다시 시드"""
from __future__ import annotations
import os, re, random
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))
XLSX = "/Users/willog/Downloads/윌로그_국제운송_사업전략_자료수집 진행중.xlsx"

FIRST = ["민수","정희","지훈","수민","성호","재호","준영","미경","영진","선우",
        "다은","현우","지영","민지","성훈","유리","동현","혜진","재민","수진"]
LAST = ["김","이","박","최","정","강","조","윤","장","임","한","오","서","신","권","황","안","송","전","홍"]

def fake_name(seed):
    random.seed(seed)
    return random.choice(LAST) + random.choice(FIRST)

def fake_phone(seed):
    random.seed(seed * 7919)
    return f"010-{random.randint(1000,9999)}-{random.randint(1000,9999)}"

def parse_needs(s):
    s = str(s or "")
    return [k for k in ["온도","습도","충격","위치"] if k in s]

def clean(s):
    if pd.isna(s): return ""
    s = str(s).strip()
    return "" if s in ("nan","None","_","-","0") else s

# 기존 회사 set
exist = sb.table("organizations").select("name").execute()
exist_names = {r["name"] for r in exist.data}
print(f"기존 회사 {len(exist_names)}개")

added = 0
idx_offset = 300  # 도메인 인덱스 충돌 방지

# 1. mat_리드 (header=2, 회사명 컬럼)
df = pd.read_excel(XLSX, sheet_name="1단계 mat_리드의 사본", header=2)
for _, r in df.iterrows():
    name = clean(r.get("회사명"))
    if not name or name in exist_names:
        continue
    memo = clean(r.get("메모"))
    needs = parse_needs(memo)
    level = clean(r.get("관여도\n분류")) or clean(r.get("관여도 분류"))

    idx_offset += 1
    domain = f"willogtest-comp{idx_offset:03d}.kr"
    pname = fake_name(idx_offset)
    phone = fake_phone(idx_offset)

    try:
        org_res = sb.table("organizations").insert({
            "name": name, "domain": domain, "industry": "기타",
            "country": "KR", "stakeholder_type": "화주",
            "metadata": {"source_sheet": "1단계 mat_리드"},
        }).execute()
        org_id = org_res.data[0]["id"]
        sb.table("persons").insert({
            "organization_id": org_id, "name": pname,
            "email": f"user{idx_offset}@{domain}", "title": "담당자",
            "language": "ko", "phone": phone, "is_official_email": False,
            "metadata": {"newsletter": {"subscribed": False}},
        }).execute()
        person_id = sb.table("persons").select("id").eq("email", f"user{idx_offset}@{domain}").execute().data[0]["id"]
        sb.table("leads").insert({
            "person_id": person_id, "organization_id": org_id,
            "source": "exhibition", "source_detail": "MAT 박람회 일반",
            "stage": "lead", "score": 40,
            "metadata": {"memo": memo[:500], "needs": needs, "need_detail": memo[:500],
                          "involvement_level": level, "source_sheet": "1단계 mat_리드"},
        }).execute()
        exist_names.add(name)
        added += 1
    except Exception as e:
        continue

print(f"  ✅ mat_리드 추가: {added}건")

# 2. mat_명함리드 (header=1, 회사명 컬럼)
added2 = 0
df = pd.read_excel(XLSX, sheet_name="1단계 mat_명함리드의 사본", header=1)
for _, r in df.iterrows():
    name = clean(r.get("회사명"))
    if not name or name in exist_names:
        continue
    memo = clean(r.get("메모"))
    needs = parse_needs(memo)
    level = clean(r.get("관여도 분류"))

    idx_offset += 1
    domain = f"willogtest-comp{idx_offset:03d}.kr"
    pname = fake_name(idx_offset)
    phone = fake_phone(idx_offset)

    try:
        org_res = sb.table("organizations").insert({
            "name": name, "domain": domain, "industry": "기타",
            "country": "KR", "stakeholder_type": "화주",
            "metadata": {"source_sheet": "1단계 mat_명함리드"},
        }).execute()
        org_id = org_res.data[0]["id"]
        sb.table("persons").insert({
            "organization_id": org_id, "name": pname,
            "email": f"user{idx_offset}@{domain}", "title": "담당자",
            "language": "ko", "phone": phone, "is_official_email": False,
            "metadata": {"newsletter": {"subscribed": False}},
        }).execute()
        person_id = sb.table("persons").select("id").eq("email", f"user{idx_offset}@{domain}").execute().data[0]["id"]
        sb.table("leads").insert({
            "person_id": person_id, "organization_id": org_id,
            "source": "exhibition", "source_detail": "MAT 박람회 명함",
            "stage": "MQL", "score": 55,
            "metadata": {"memo": memo[:500], "needs": needs, "need_detail": memo[:500],
                          "involvement_level": level, "source_sheet": "1단계 mat_명함리드"},
        }).execute()
        exist_names.add(name)
        added2 += 1
    except Exception:
        continue

print(f"  ✅ mat_명함리드 추가: {added2}건")

# 최종
remain_orgs = sb.table("organizations").select("id").execute()
remain_leads = sb.table("leads").select("id").execute()
print(f"\n📊 최종: 회사 {len(remain_orgs.data)}건 / 리드 {len(remain_leads.data)}건")
