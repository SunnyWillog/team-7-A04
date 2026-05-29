"""
정제 에이전트 (Normalizer) — Haiku/룰
- 입력: 수집 결과 raw (회사·이메일·메모 등)
- 출력: 정규화된 데이터 + 중복 제거 + 표준화 + 검증

룰 기반 (빠름·결정적):
1. 회사명 표준화 ("주식회사 ABC" / "(주)ABC" / "ABC" → "ABC")
2. 도메인 정규화 (www., http, 끝 슬래시 제거)
3. 이메일 유효성 (형식·도메인)
4. 기존 DB 중복 체크
5. willogtest- 안전 변환 (외부 발송 차단)
"""
from __future__ import annotations

import os
import re
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


# ─────────────────────────────────────────────
# 회사명 표준화
# ─────────────────────────────────────────────
COMPANY_SUFFIX_PATTERNS = [
    r"^\(주\)\s*",
    r"^주식회사\s*",
    r"^㈜\s*",
    r"\s*주식회사\s*$",
    r"\s*\(주\)\s*$",
    r"\s*Inc\.?\s*$",
    r"\s*Corp\.?\s*$",
    r"\s*Co\.?\s*Ltd\.?\s*$",
    r"\s*Ltd\.?\s*$",
    r"\s*LLC\.?\s*$",
    r"\s*GmbH\s*$",
]


def normalize_company_name(name: str) -> str:
    """회사명 정규화 — '주식회사 ABC' → 'ABC'"""
    if not name:
        return ""
    n = str(name).strip()
    for pattern in COMPANY_SUFFIX_PATTERNS:
        n = re.sub(pattern, "", n, flags=re.IGNORECASE)
    n = re.sub(r"\s+", " ", n).strip()
    return n


# ─────────────────────────────────────────────
# 도메인 정규화·안전 변환
# ─────────────────────────────────────────────
def normalize_domain(domain: str) -> str:
    """도메인 정규화 — 'https://www.abc.com/' → 'abc.com'"""
    if not domain:
        return ""
    d = str(domain).lower().strip()
    d = re.sub(r"^https?://", "", d)
    d = re.sub(r"^www\.", "", d)
    d = d.split("/")[0]
    d = d.strip(".")
    return d


def safe_domain(domain: str) -> str:
    """willogtest- 안전 프리픽스 — 외부 발송 차단"""
    if not domain or domain.startswith("willogtest-"):
        return domain
    return f"willogtest-{domain}"


def safe_email(email: str) -> str:
    if not email or "@" not in email or "willogtest-" in email:
        return email
    local, dom = email.split("@", 1)
    return f"{local}@willogtest-{dom}"


# ─────────────────────────────────────────────
# 이메일 유효성
# ─────────────────────────────────────────────
EMAIL_PATTERN = re.compile(
    r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
)


def is_valid_email_format(email: str) -> bool:
    if not email:
        return False
    return bool(EMAIL_PATTERN.match(str(email).strip()))


# ─────────────────────────────────────────────
# 중복 체크
# ─────────────────────────────────────────────
def check_company_exists(name: str, domain: str = None) -> dict | None:
    """기존 DB에 회사 존재 여부 — 이름·도메인 매칭"""
    n_normalized = normalize_company_name(name)

    # 이름 매칭 (정규화된 이름)
    res = sb.table("organizations").select("id, name, domain").execute()
    for org in res.data or []:
        existing_name = normalize_company_name(org.get("name", ""))
        if existing_name == n_normalized:
            return org
        # 도메인 매칭
        if domain and org.get("domain"):
            if normalize_domain(org["domain"]).replace("willogtest-", "") == \
               normalize_domain(domain).replace("willogtest-", ""):
                return org
    return None


def check_email_exists(email: str) -> bool:
    """이메일 중복 체크 (persons 테이블)"""
    safe_em = safe_email(email)
    res = sb.table("persons").select("id").eq("email", safe_em).execute()
    return bool(res.data)


# ─────────────────────────────────────────────
# 메인 — 회사·이메일 정제
# ─────────────────────────────────────────────
def normalize_company(raw: dict) -> dict:
    """
    수집된 회사 정보 raw → 정제 결과.

    Args:
        raw: {
          "name": "주식회사 ABC",
          "domain": "https://www.abc.com/",
          "industry": "...",
          "country": "...",
          ...
        }

    Returns:
        {
          "name": "ABC",
          "domain_raw": "abc.com",
          "domain_safe": "willogtest-abc.com",
          "is_duplicate": False,
          "existing_org_id": None,
          "valid": True,
          "issues": [],  # 검증 이슈
        }
    """
    issues = []

    name = normalize_company_name(raw.get("name", ""))
    if not name or len(name) < 2:
        issues.append("회사명 너무 짧음")

    domain_raw = normalize_domain(raw.get("domain", ""))
    domain_safe = safe_domain(domain_raw) if domain_raw else None

    # 중복 체크
    existing = check_company_exists(name, domain_raw)

    return {
        "name": name,
        "name_kr": raw.get("name_kr"),
        "name_en": raw.get("name_en"),
        "domain_raw": domain_raw,
        "domain_safe": domain_safe,
        "industry": raw.get("industry"),
        "country": raw.get("country"),
        "stakeholder_type": raw.get("stakeholder_type"),
        "is_duplicate": bool(existing),
        "existing_org_id": existing["id"] if existing else None,
        "valid": len(issues) == 0,
        "issues": issues,
    }


def normalize_email_record(raw: dict, org_domain_safe: str = None) -> dict:
    """
    Hunter 응답 등의 이메일 raw → 정제 결과.

    Args:
        raw: {
          "email_raw": "john@abc.com",
          "first_name": "John",
          "last_name": "Doe",
          "position": "CEO",
          "confidence": 95,
        }

    Returns:
        {
          "email_safe": "john@willogtest-abc.com",
          "full_name": "John Doe",
          "position": "CEO",
          "confidence": 95,
          "valid_format": True,
          "is_duplicate": False,
          "issues": [],
        }
    """
    issues = []

    raw_email = raw.get("email_raw", "")
    if not is_valid_email_format(raw_email):
        issues.append(f"이메일 형식 오류: {raw_email}")

    safe_em = safe_email(raw_email)
    full_name = " ".join(filter(None, [raw.get("first_name"), raw.get("last_name")])).strip()

    is_dup = check_email_exists(raw_email) if raw_email else False

    return {
        "email_raw": raw_email,
        "email_safe": safe_em,
        "first_name": raw.get("first_name"),
        "last_name": raw.get("last_name"),
        "full_name": full_name or None,
        "position": raw.get("position"),
        "confidence": raw.get("confidence"),
        "type": raw.get("type"),  # personal / generic
        "valid_format": is_valid_email_format(raw_email),
        "is_duplicate": is_dup,
        "issues": issues,
    }


def deduplicate_companies(companies: list[dict]) -> list[dict]:
    """회사 리스트 중복 제거 (정규화된 이름 기준)"""
    seen = set()
    unique = []
    for c in companies:
        name_norm = normalize_company_name(c.get("name", ""))
        if not name_norm or name_norm in seen:
            continue
        seen.add(name_norm)
        unique.append(c)
    return unique


if __name__ == "__main__":
    # 테스트
    sample = {
        "name": "주식회사 셀트리온",
        "domain": "https://www.celltrion.com/",
        "industry": "바이오",
        "country": "KR",
    }
    print("회사 정제:")
    print(normalize_company(sample))

    print("\n이메일 정제:")
    print(normalize_email_record({
        "email_raw": "john.doe@celltrion.com",
        "first_name": "John",
        "last_name": "Doe",
        "position": "CEO",
        "confidence": 95,
    }))
