"""
자료 전체 활용 — 회사·니즈·목적·상품군·고객특징·회의록·매출·확률 모두 leads.metadata에 보강
- 진짜 영업 담당자·연락처는 가공·제외 (안전)
- 회의록 URL은 가공 (/internal/notes/{id})
"""
from __future__ import annotations

import os
import re
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

XLSX = "/Users/willog/Downloads/윌로그_국제운송_사업전략_자료수집 진행중.xlsx"


def parse_needs(s: str) -> list[str]:
    if not s or str(s).strip() in ("", "-", "nan", "_"):
        return []
    s = str(s)
    found = []
    for kw in ["온도", "습도", "충격", "위치"]:
        if kw in s:
            found.append(kw)
    if ("발열" in s or "폭발" in s) and "온도" not in found:
        found.append("온도")
    return found


def clean(s) -> str:
    if pd.isna(s):
        return ""
    s = str(s).strip()
    if s in ("nan", "None", "_", "-", "0"):
        return ""
    return s


def parse_pct(s) -> int | None:
    """가능성 % → int"""
    if pd.isna(s):
        return None
    s = str(s).replace("%", "").strip()
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return None


# 회사명 → 풍부 정보 모음
records: dict[str, dict] = {}


def merge(name: str, data: dict):
    if not name:
        return
    name = name.strip()
    if name in records:
        for k, v in data.items():
            if v and not records[name].get(k):
                records[name][k] = v
    else:
        records[name] = data


# 1. 국제운송 요청 고객 리스트 (header=2)
df = pd.read_excel(XLSX, sheet_name="국제운송 요청 고객 리스트", header=2)
for _, r in df.iterrows():
    name = clean(r.get("업체명"))
    if not name:
        continue
    merge(name, {
        "source_sheet": "국제운송 요청 고객 리스트",
        "customer_type": clean(r.get("고객 종류")),
        "trade_item": clean(r.get("수출입 취급 물품")),
        "product_group": clean(r.get("상품군 구분")),
        "purpose": clean(r.get("목적")),
        "needs": parse_needs(r.get("니즈")),
        "need_detail": clean(r.get("상세내용"))[:500],
    })

# 2. 박람회 (header=1)
df = pd.read_excel(XLSX, sheet_name="고객 정리(박람회)", header=1)
for _, r in df.iterrows():
    name = clean(r.get("기업명"))
    if not name:
        continue
    needs_text = clean(r.get("주요 니즈 정리 (센서 기준)"))
    has_meeting = bool(clean(r.get("회의록")))
    merge(name, {
        "source_sheet": "박람회",
        "customer_type": clean(r.get("고객 종류")),
        "product_group_main": clean(r.get("상품군")),
        "industry": clean(r.get("산업군")),
        "product_group": clean(r.get("상품군 구분")),
        "hs_code": clean(r.get("HS CODE")),
        "needs_text": needs_text,
        "needs": parse_needs(needs_text),
        "purpose": clean(r.get("니즈 정리 (목적)")),
        "memo": clean(r.get("메모"))[:500],
        "has_meeting_notes": has_meeting,
    })

# 3. mat_리드 (header=2)
df = pd.read_excel(XLSX, sheet_name="1단계 mat_리드의 사본", header=2)
for _, r in df.iterrows():
    name = clean(r.get("회사명"))
    if not name:
        continue
    memo = clean(r.get("메모"))
    merge(name, {
        "source_sheet": "mat_리드" if records.get(name, {}).get("source_sheet") is None else records[name].get("source_sheet"),
        "memo": memo[:500] if memo else "",
        "needs": parse_needs(memo),
        "involvement_level": clean(r.get("관여도\n분류")) or clean(r.get("관여도 분류")),
    })

# 4. mat_명함리드 (header=1)
df = pd.read_excel(XLSX, sheet_name="1단계 mat_명함리드의 사본", header=1)
for _, r in df.iterrows():
    name = clean(r.get("회사명"))
    if not name:
        continue
    memo = clean(r.get("메모"))
    merge(name, {
        "source_sheet": "mat_명함리드" if records.get(name, {}).get("source_sheet") is None else records[name].get("source_sheet"),
        "memo": memo[:500] if memo else "",
        "needs": parse_needs(memo),
        "involvement_level": clean(r.get("관여도 분류")),
    })

# 5. 영업 파이프라인 (header=1) — 가장 풍부
df = pd.read_excel(XLSX, sheet_name="2단계 리드->영업 파이프라인의 사본", header=1)
for _, r in df.iterrows():
    name = clean(r.get("업체명"))
    if not name:
        continue
    has_meeting = bool(clean(r.get("미팅회의록")))
    sales_assigned = bool(clean(r.get("영업\n담당자")) or clean(r.get("영업 담당자")))
    merge(name, {
        "source_sheet": "영업 파이프라인",
        "in_pipeline": True,
        "customer_type_pipeline": clean(r.get("고객\n구분")) or clean(r.get("고객 구분")),
        "customer_subtype": clean(r.get("고객유형")),
        "probability": parse_pct(r.get("가능성")),
        "deal_status": clean(r.get("진행 현황")),
        "deal_revenue_24y": clean(r.get("'24Y\n발생 매출")),
        "deal_value": clean(r.get("총 수주 \n매출")) or clean(r.get("총 수주 매출")),
        "expected_close_month": clean(r.get("(예상)\n계약 월")) or clean(r.get("(예상) 계약 월")),
        "product_group_main": clean(r.get("상품군")),
        "customer_trait": clean(r.get("고객 특징"))[:300],
        "memo": clean(r.get("비고"))[:500],
        "has_meeting_notes": has_meeting,
        "sales_owner_assigned": sales_assigned,
    })

# 6. scm리드 (header=0)
df = pd.read_excel(XLSX, sheet_name="1단계 scm리드의 사본")
for _, r in df.iterrows():
    name = clean(r.get("회사"))
    if not name:
        continue
    interest = clean(r.get("관심 제품"))
    memo_col = clean(r.get("기타"))
    biz_div = clean(r.get("영업구분"))
    sql_converted = clean(r.get("SQL 전환 여부"))
    full_memo = " / ".join(filter(None, [interest, memo_col]))
    merge(name, {
        "source_sheet": "scm리드",
        "interest_product": interest,
        "memo": full_memo[:500],
        "needs": parse_needs(full_memo),
        "biz_division": biz_div,
        "sql_converted": sql_converted,
        "additional_request": clean(r.get("추가 요청 사항")),
    })

print(f"📚 자료 매핑: {len(records)}개 회사")


# ─────────────────────────────────────────────
# 기존 leads의 metadata + org 정보 업데이트
# ─────────────────────────────────────────────
print("\n🔄 leads + organizations 업데이트 중...")

res = supabase.table("leads").select(
    "id, organization_id, metadata, organizations(name, industry, product_group, stakeholder_type, hs_code)"
).execute()
all_leads = res.data or []

updated_leads = 0
updated_orgs = 0
matched = 0

for lead in all_leads:
    org = lead.get("organizations") or {}
    org_id = lead.get("organization_id")
    name = org.get("name", "")
    if not name:
        continue

    rec = records.get(name)
    if not rec:
        cleaned_name = re.sub(r"\(주\)|주식회사|㈜", "", name).strip()
        rec = records.get(cleaned_name)
    if not rec:
        continue

    matched += 1

    # leads.metadata 보강
    current_meta = lead.get("metadata") or {}
    new_meta = {**current_meta}
    for key in ["needs", "need_detail", "memo", "purpose", "customer_type",
                "trade_item", "needs_text", "involvement_level", "in_pipeline",
                "customer_subtype", "probability", "deal_status", "deal_value",
                "expected_close_month", "customer_trait", "has_meeting_notes",
                "sales_owner_assigned", "interest_product", "biz_division",
                "sql_converted", "additional_request", "source_sheet"]:
        v = rec.get(key)
        if v not in (None, "", [], False):
            new_meta[key] = v

    # 회의록 가공 URL
    if rec.get("has_meeting_notes"):
        new_meta["meeting_notes_url"] = f"/internal/notes/{lead['id'][:8]}"

    supabase.table("leads").update({"metadata": new_meta}).eq("id", lead["id"]).execute()
    updated_leads += 1

    # organizations 보강 (산업·상품군·HS CODE·이해관계자)
    org_updates = {}
    if rec.get("industry") and not org.get("industry"):
        org_updates["industry"] = rec["industry"][:50]
    if rec.get("product_group_main") and not org.get("product_group"):
        org_updates["product_group"] = rec["product_group_main"][:30]
    if rec.get("hs_code") and not org.get("hs_code"):
        org_updates["hs_code"] = rec["hs_code"][:30]
    if rec.get("customer_type") and not org.get("stakeholder_type"):
        org_updates["stakeholder_type"] = rec["customer_type"][:30]
    if org_updates:
        supabase.table("organizations").update(org_updates).eq("id", org_id).execute()
        updated_orgs += 1

print(f"\n✅ 매칭 {matched}건 / leads {updated_leads} 업데이트 / orgs {updated_orgs} 업데이트")
