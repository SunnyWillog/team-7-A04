"""
xlsx 자료 전체 활용 — 일괄 시드 추가
- 5개 시트 통합 추출 (scm리드, 박람회, 국제운송요청, mat_리드, mat_명함리드)
- stage 매핑: 시트 출처 기반
  - mat_리드 = lead (박람회 일반)
  - mat_명함리드 = MQL (명함 받음 = 강한 관심)
  - scm리드 = lead/MQL (영업구분 따라)
  - 박람회 = lead
  - 국제운송요청 = potential/lead
  - 2단계 영업 파이프라인 = SAL/SQL
- 회사명 = 자료 그대로 / 도메인 = willogtest-comp{N}.kr 패턴
- 담당자·전화·이메일 = 가공 (자료의 진짜 정보 X)
- 니즈·메모 = leads.metadata에 저장
"""
from __future__ import annotations

import os
import re
import random
import pandas as pd
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

XLSX = "/Users/willog/Downloads/윌로그_국제운송_사업전략_자료수집 진행중.xlsx"

# ─────────────────────────────────────────────
# 가공 도구
# ─────────────────────────────────────────────
FIRST_NAMES = ["민수", "정희", "지훈", "수민", "성호", "재호", "준영", "미경",
                "영진", "선우", "다은", "현우", "지영", "민지", "성훈", "유리",
                "동현", "혜진", "재민", "수진", "정민", "지원", "민호", "예진"]
LAST_NAMES = ["김", "이", "박", "최", "정", "강", "조", "윤", "장", "임",
              "한", "오", "서", "신", "권", "황", "안", "송", "전", "홍"]


def fake_name(seed: int) -> str:
    random.seed(seed)
    return random.choice(LAST_NAMES) + random.choice(FIRST_NAMES)


def fake_phone(seed: int) -> str:
    random.seed(seed * 7919)
    return f"010-{random.randint(1000, 9999)}-{random.randint(1000, 9999)}"


def slugify(name: str, idx: int) -> str:
    """회사명 → 영문 슬러그. 한글이면 인덱스 기반."""
    s = re.sub(r"[^a-zA-Z0-9]", "", name)
    if not s:
        return f"comp{idx:03d}"
    return s.lower()[:20]


def safe_email(first_name: str, domain: str) -> str:
    # 가공 이메일 (영문)
    en_map = {"민수": "minsu", "정희": "jhee", "지훈": "jihoon", "수민": "smin",
              "성호": "sungho", "재호": "jaeho", "준영": "junyoung", "미경": "mkyung",
              "영진": "yjin", "선우": "sunwoo", "다은": "daeun", "현우": "hwoo",
              "지영": "jyoung", "민지": "minji", "성훈": "shoon", "유리": "yuri",
              "동현": "dhyun", "혜진": "hjin", "재민": "jmin", "수진": "sjin",
              "정민": "jmin2", "지원": "jiwon", "민호": "minho", "예진": "yejin"}
    en = en_map.get(first_name, "user")
    return f"{en}@{domain}"


# ─────────────────────────────────────────────
# stage·source 매핑
# ─────────────────────────────────────────────
def map_stage_source(sheet: str, level: str | None = None) -> tuple[str, str, str]:
    """시트 + level → (source, source_detail, stage)"""
    if "mat_리드" in sheet:
        return "exhibition", "MAT 박람회 일반", "lead"
    if "mat_명함" in sheet:
        return "exhibition", "MAT 박람회 명함", "MQL"
    if "scm" in sheet.lower():
        if level == "영업진행":
            return "exhibition", "SCM Fair 영업진행", "MQL"
        return "exhibition", "SCM Fair 일반", "lead"
    if "박람회" in sheet:
        return "exhibition", "박람회 일반", "lead"
    if "국제운송 요청" in sheet:
        return "tavily", "국제운송 외부 발굴", "potential"
    if "영업 파이프라인" in sheet:
        return "pipedrive", "영업 파이프라인 진입", "SAL"
    return "exhibition", sheet, "lead"


# ─────────────────────────────────────────────
# 시트별 추출
# ─────────────────────────────────────────────
def extract_scm():
    """1단계 scm리드 — 가장 깔끔한 시트"""
    df = pd.read_excel(XLSX, sheet_name="1단계 scm리드의 사본")
    rows = []
    for i, r in df.iterrows():
        name = str(r.get("회사", "")).strip()
        if not name or name in ("nan", "회사", "_"):
            continue
        rows.append({
            "company": name,
            "interest": str(r.get("관심 제품", "")).strip(),
            "memo": str(r.get("기타", "")).strip(),
            "biz_division": str(r.get("영업구분", "")).strip(),
            "category": str(r.get("상품군", "")).strip(),
            "customer_type": str(r.get("고객 특징", "")).strip(),
            "sheet": "1단계 scm리드",
        })
    return rows


def extract_with_header(sheet: str, header_row: int, name_col_idx: int, memo_col_idx: int = None):
    """헤더 보정해서 회사명·메모 추출"""
    df = pd.read_excel(XLSX, sheet_name=sheet, header=header_row)
    rows = []
    cols = list(df.columns)
    if name_col_idx >= len(cols):
        return []
    name_col = cols[name_col_idx]
    for _, r in df.iterrows():
        name = str(r.get(name_col, "")).strip()
        if not name or name == "nan" or name in ("회사", "기업명", "업체명", "_", "?"):
            continue
        memo = ""
        if memo_col_idx and memo_col_idx < len(cols):
            memo = str(r.get(cols[memo_col_idx], "")).strip()
            if memo == "nan":
                memo = ""
        rows.append({"company": name, "memo": memo, "sheet": sheet})
    return rows


# ─────────────────────────────────────────────
# 메인 — 자료 통합 추출
# ─────────────────────────────────────────────
print("📥 자료 추출 중...\n")

all_rows = []

# 1. scm리드 (가장 풍부한 정보)
scm_rows = extract_scm()
all_rows.extend(scm_rows)
print(f"  ✅ 1단계 scm리드: {len(scm_rows)}건")

# 2. 1단계 mat_리드 (header 보정 필요)
try:
    df = pd.read_excel(XLSX, sheet_name="1단계 mat_리드의 사본", header=2)
    cols = list(df.columns)
    for _, r in df.iterrows():
        if "회사명" in df.columns:
            name = str(r.get("회사명", "")).strip()
        else:
            name = str(r.iloc[1]).strip()  # B 컬럼 (인덱스 1)
        if not name or name == "nan" or name in ("회사명", "_"):
            continue
        memo = str(r.iloc[2] if len(cols) > 2 else "").strip()
        if memo == "nan":
            memo = ""
        all_rows.append({"company": name, "memo": memo, "sheet": "1단계 mat_리드"})
    mat_count = sum(1 for x in all_rows if x["sheet"] == "1단계 mat_리드")
    print(f"  ✅ 1단계 mat_리드: {mat_count}건")
except Exception as e:
    print(f"  ⚠️ mat_리드 추출 실패: {e}")

# 3. 1단계 mat_명함리드
try:
    df = pd.read_excel(XLSX, sheet_name="1단계 mat_명함리드의 사본", header=2)
    for _, r in df.iterrows():
        name = str(r.iloc[1]).strip()  # B 컬럼
        if not name or name == "nan" or name in ("회사명", "_"):
            continue
        memo = str(r.iloc[2] if len(r) > 2 else "").strip()
        if memo == "nan":
            memo = ""
        all_rows.append({"company": name, "memo": memo, "sheet": "1단계 mat_명함리드"})
    mat_card_count = sum(1 for x in all_rows if x["sheet"] == "1단계 mat_명함리드")
    print(f"  ✅ 1단계 mat_명함리드: {mat_card_count}건")
except Exception as e:
    print(f"  ⚠️ mat_명함리드 추출 실패: {e}")

# 4. 고객 정리(박람회)
try:
    df = pd.read_excel(XLSX, sheet_name="고객 정리(박람회)", header=2)
    for _, r in df.iterrows():
        name = str(r.iloc[1]).strip()
        if not name or name == "nan" or name in ("기업명", "_", "?"):
            continue
        memo = ""
        all_rows.append({"company": name, "memo": memo, "sheet": "고객 정리(박람회)"})
    bara_count = sum(1 for x in all_rows if x["sheet"] == "고객 정리(박람회)")
    print(f"  ✅ 고객 정리(박람회): {bara_count}건")
except Exception as e:
    print(f"  ⚠️ 박람회 추출 실패: {e}")

# 5. 국제운송 요청 고객 리스트
try:
    df = pd.read_excel(XLSX, sheet_name="국제운송 요청 고객 리스트", header=1)
    for _, r in df.iterrows():
        name = str(r.iloc[1]).strip() if len(r) > 1 else ""
        if not name or name == "nan" or name in ("업체명", "_"):
            continue
        memo = ""
        all_rows.append({"company": name, "memo": memo, "sheet": "국제운송 요청"})
    intl_count = sum(1 for x in all_rows if x["sheet"] == "국제운송 요청")
    print(f"  ✅ 국제운송 요청 고객 리스트: {intl_count}건")
except Exception as e:
    print(f"  ⚠️ 국제운송요청 추출 실패: {e}")

# 6. 2단계 리드->영업 파이프라인
try:
    df = pd.read_excel(XLSX, sheet_name="2단계 리드->영업 파이프라인의 사본", header=2)
    for _, r in df.iterrows():
        name = str(r.iloc[0]).strip()
        if not name or name == "nan" or name in ("업체명", "_"):
            continue
        memo = str(r.iloc[7] if len(r) > 7 else "").strip()
        if memo == "nan":
            memo = ""
        all_rows.append({"company": name, "memo": memo, "sheet": "2단계 영업 파이프라인"})
    pipe_count = sum(1 for x in all_rows if x["sheet"] == "2단계 영업 파이프라인")
    print(f"  ✅ 2단계 영업 파이프라인: {pipe_count}건")
except Exception as e:
    print(f"  ⚠️ 영업파이프라인 추출 실패: {e}")

print(f"\n📊 총 추출: {len(all_rows)}건 (중복 포함)")

# ─────────────────────────────────────────────
# 중복 제거 (회사명 기준) + 기존 DB 중복 제거
# ─────────────────────────────────────────────
print("\n🔄 중복 제거 중...")
seen_companies = set()

# 기존 DB 회사명 가져오기
existing = supabase.table("organizations").select("name").execute()
existing_names = {r["name"] for r in existing.data}
print(f"  기존 DB 회사 {len(existing_names)}개 (skip)")

unique_rows = []
for r in all_rows:
    name = r["company"]
    if name in seen_companies or name in existing_names:
        continue
    if any(skip in name for skip in ["주식회사", "(주)"]):
        name = re.sub(r"\(주\)|주식회사", "", name).strip()
        r["company"] = name
    if not name or len(name) < 2:
        continue
    seen_companies.add(name)
    unique_rows.append(r)

print(f"  ✅ 중복 제거 후 신규: {len(unique_rows)}건")

# ─────────────────────────────────────────────
# DB 일괄 insert
# ─────────────────────────────────────────────
print("\n💾 DB 시드 추가 중...\n")

added = 0
for idx, r in enumerate(unique_rows):
    name = r["company"]
    memo = r.get("memo", "")
    sheet = r["sheet"]

    biz = r.get("biz_division", "")
    source, source_detail, stage = map_stage_source(sheet, biz)

    # 도메인 = willogtest-comp{N}.kr (한글 회사 회피)
    domain = f"willogtest-comp{idx + 100:03d}.kr"

    # 가공 담당자
    person_name = fake_name(idx + 1000)
    first = re.sub(r"^[가-힣]", "", person_name)  # 성 제거 → 이름만
    if not first:
        first = "user"
    phone = fake_phone(idx + 100)
    email = safe_email(first, domain)

    # 1) organization insert
    try:
        org_res = supabase.table("organizations").insert({
            "name": name,
            "domain": domain,
            "industry": r.get("category", "")[:50] or "기타",
            "country": "KR",
            "stakeholder_type": r.get("customer_type", "")[:30] or "화주",
            "metadata": {"source_sheet": sheet, "memo": memo[:500] if memo else ""},
        }).execute()
        org_id = org_res.data[0]["id"]

        # 2) person insert
        person_res = supabase.table("persons").insert({
            "organization_id": org_id,
            "name": person_name,
            "email": email,
            "title": "담당자",
            "language": "ko",
            "phone": phone,
            "is_official_email": False,
            "metadata": {"newsletter": {"subscribed": False}},
        }).execute()
        person_id = person_res.data[0]["id"]

        # 3) lead insert (메모·니즈 metadata에 저장)
        score_guess = {"potential": 25, "lead": 40, "MQL": 55, "SAL": 70, "SQL": 85}.get(stage, 40)
        lead_meta = {
            "needs": [],
            "need_detail": memo[:300] if memo else "",
            "interest": r.get("interest", "")[:200],
            "memo": memo[:500] if memo else "",
            "source_sheet": sheet,
        }
        supabase.table("leads").insert({
            "person_id": person_id,
            "organization_id": org_id,
            "source": source,
            "source_detail": source_detail,
            "stage": stage,
            "score": score_guess,
            "metadata": lead_meta,
        }).execute()
        added += 1
        if added % 20 == 0:
            print(f"  ... {added}건 진행")
    except Exception as e:
        print(f"  ⚠️ {name} skip: {str(e)[:100]}")
        continue

print(f"\n✅ {added}건 추가 완료")
print(f"📊 총 리드 수: {len(existing_names) + added}건")
print("\n다음:")
print("  python -m src.agents.lead_scorer    # 점수 재계산")
print("  Streamlit 새로고침")
