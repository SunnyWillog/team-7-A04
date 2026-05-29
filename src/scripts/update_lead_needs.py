"""
기존 시드 lead의 니즈·상세메모 업데이트
- 각 시트 정확한 컬럼으로 회사명 매칭
- leads.metadata에 needs(배열) + need_detail(텍스트) 보강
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

NEED_KEYWORDS = ["온도", "습도", "충격", "위치", "발열", "폭발"]


def parse_needs(s: str) -> list[str]:
    if not s or str(s).strip() in ("", "-", "nan", "_"):
        return []
    s = str(s)
    found = []
    for kw in ["온도", "습도", "충격", "위치"]:
        if kw in s:
            found.append(kw)
    if "발열" in s or "폭발" in s:
        if "온도" not in found:
            found.append("온도")
    return found


def clean(s) -> str:
    s = str(s).strip()
    if s in ("nan", "None", "_", "-"):
        return ""
    return s


# ─────────────────────────────────────────────
# 시트별 추출 (정확한 컬럼)
# ─────────────────────────────────────────────
records: dict[str, dict] = {}  # 회사명 → {needs, detail, memo, source_sheet}

# 1. 국제운송 요청 고객 리스트 (header=2)
df = pd.read_excel(XLSX, sheet_name="국제운송 요청 고객 리스트", header=2)
for _, r in df.iterrows():
    name = clean(r.get("업체명"))
    if not name:
        continue
    needs = parse_needs(r.get("니즈"))
    detail = clean(r.get("상세내용"))
    purpose = clean(r.get("목적"))
    full_memo = " / ".join(filter(None, [purpose, detail]))
    records[name] = {
        "needs": needs,
        "need_detail": full_memo[:500],
        "memo": full_memo[:500],
        "source_sheet": "국제운송 요청 고객 리스트",
    }

print(f"  ✅ 국제운송 요청: {len([r for r in records.values() if r['source_sheet']=='국제운송 요청 고객 리스트'])}건")

# 2. 박람회 (header=1)
df = pd.read_excel(XLSX, sheet_name="고객 정리(박람회)", header=1)
for _, r in df.iterrows():
    name = clean(r.get("기업명"))
    if not name:
        continue
    needs_text = clean(r.get("주요 니즈 정리 (센서 기준)"))
    needs = parse_needs(needs_text)
    purpose = clean(r.get("니즈 정리 (목적)"))
    memo_col = clean(r.get("메모"))
    full_memo = " / ".join(filter(None, [needs_text, purpose, memo_col]))
    if name not in records:
        records[name] = {
            "needs": needs,
            "need_detail": full_memo[:500],
            "memo": full_memo[:500],
            "source_sheet": "박람회",
        }

# 3. mat_리드 (header=2)
df = pd.read_excel(XLSX, sheet_name="1단계 mat_리드의 사본", header=2)
for _, r in df.iterrows():
    name = clean(r.get("회사명"))
    if not name:
        continue
    memo = clean(r.get("메모"))
    needs = parse_needs(memo)
    if name not in records:
        records[name] = {
            "needs": needs,
            "need_detail": memo[:500],
            "memo": memo[:500],
            "source_sheet": "mat_리드",
        }

# 4. mat_명함리드 (header=1)
df = pd.read_excel(XLSX, sheet_name="1단계 mat_명함리드의 사본", header=1)
for _, r in df.iterrows():
    name = clean(r.get("회사명"))
    if not name:
        continue
    memo = clean(r.get("메모"))
    needs = parse_needs(memo)
    if name not in records:
        records[name] = {
            "needs": needs,
            "need_detail": memo[:500],
            "memo": memo[:500],
            "source_sheet": "mat_명함리드",
        }

# 5. 영업 파이프라인 (header=1)
df = pd.read_excel(XLSX, sheet_name="2단계 리드->영업 파이프라인의 사본", header=1)
for _, r in df.iterrows():
    name = clean(r.get("업체명"))
    if not name:
        continue
    memo = clean(r.get("비고"))
    needs = parse_needs(memo)
    if name not in records:
        records[name] = {
            "needs": needs,
            "need_detail": memo[:500],
            "memo": memo[:500],
            "source_sheet": "영업 파이프라인",
        }

# 6. scm리드 (header=0)
df = pd.read_excel(XLSX, sheet_name="1단계 scm리드의 사본")
for _, r in df.iterrows():
    name = clean(r.get("회사"))
    if not name:
        continue
    interest = clean(r.get("관심 제품"))
    memo_col = clean(r.get("기타"))
    full_memo = " / ".join(filter(None, [interest, memo_col]))
    needs = parse_needs(full_memo)
    if name not in records:
        records[name] = {
            "needs": needs,
            "need_detail": full_memo[:500],
            "memo": full_memo[:500],
            "source_sheet": "scm리드",
        }

print(f"\n📚 전체 자료 매핑: {len(records)}개 회사")

# ─────────────────────────────────────────────
# 기존 leads의 metadata 업데이트
# ─────────────────────────────────────────────
print("\n🔄 기존 leads 업데이트 중...")

# 모든 lead 가져오기 (organization 이름과 함께)
res = supabase.table("leads").select(
    "id, metadata, organizations(name)"
).execute()
all_leads = res.data or []

updated = 0
matched = 0
for lead in all_leads:
    org = lead.get("organizations") or {}
    name = org.get("name", "")
    if not name:
        continue

    # 매칭 — 정확 일치 또는 정제된 이름 일치
    rec = records.get(name)
    if not rec:
        # 정제: 주식회사·(주) 제거 후 다시
        cleaned_name = re.sub(r"\(주\)|주식회사|㈜", "", name).strip()
        rec = records.get(cleaned_name)
    if not rec:
        continue

    matched += 1
    if not rec["needs"] and not rec["need_detail"]:
        continue  # 자료에 정보 없으면 skip

    # metadata 병합
    current_meta = lead.get("metadata") or {}
    new_meta = {
        **current_meta,
        "needs": rec["needs"] or current_meta.get("needs", []),
        "need_detail": rec["need_detail"] or current_meta.get("need_detail", ""),
        "memo": rec["memo"] or current_meta.get("memo", ""),
        "source_sheet": rec["source_sheet"],
    }
    supabase.table("leads").update({"metadata": new_meta}).eq("id", lead["id"]).execute()
    updated += 1

print(f"\n✅ 매칭 {matched}건 / 업데이트 {updated}건")
print(f"  매칭 안 된 회사: {len(all_leads) - matched}건 (시연용 기존 데이터 등)")
