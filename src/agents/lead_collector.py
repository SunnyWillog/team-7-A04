"""
수집 에이전트 (Lead Collector)
- Tavily 검색 → 회사 발견
- Claude로 회사명·산업·국가 추출
- 도메인은 검색 결과 URL에서 직접 파싱 (안전)
- Hunter Domain Search → 이메일 추출
- willogtest- 프리픽스 자동 변환 (안전 모드)
- DB 저장: organizations + persons + leads
"""
from __future__ import annotations  # Python 3.9 | union 호환

import os
import re
import json
import requests
from urllib.parse import urlparse
from dotenv import load_dotenv
from tavily import TavilyClient
from supabase import create_client

from src.agents.claude_helper import call_claude

load_dotenv()

supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)
tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
HUNTER_KEY = os.getenv("HUNTER_API_KEY")


# ─────────────────────────────────────────────
# 안전 모드 변환
# ─────────────────────────────────────────────
def safe_domain(domain: str) -> str:
    if not domain or domain.startswith("willogtest-"):
        return domain
    return f"willogtest-{domain}"


def safe_email(email: str) -> str:
    if not email or "@" not in email or "willogtest-" in email:
        return email
    local, dom = email.split("@", 1)
    return f"{local}@willogtest-{dom}"


# ─────────────────────────────────────────────
# Tavily 검색 → 회사 후보
# ─────────────────────────────────────────────
SKIP_DOMAINS = {
    # SNS·검색·플랫폼
    "wikipedia.org", "linkedin.com", "facebook.com", "twitter.com", "x.com",
    "youtube.com", "google.com", "bing.com", "reddit.com",
    "medium.com", "github.com", "amazon.com", "instagram.com",
    # 시장 리포트·DB
    "marketresearch.com", "kenresearch.com", "marketresearchfuture.com",
    "globenewswire.com", "prnewswire.com", "businesswire.com",
    "statista.com", "alibaba.com", "tradeford.com",
    # 영문 매체
    "bloomberg.com", "reuters.com", "ft.com", "wsj.com", "nytimes.com",
    "forbes.com", "cnbc.com", "techcrunch.com", "scmp.com",
    # 한국 매체 (뉴스·바이오·제약·물류)
    "koreabiomed.com", "mk.co.kr", "hankyung.com", "chosun.com", "biz.chosun.com",
    "yna.co.kr", "donga.com", "hankookilbo.com", "joongang.co.kr", "edaily.co.kr",
    "etnews.com", "zdnet.co.kr", "newsis.com", "kbs.co.kr", "mbc.co.kr", "sbs.co.kr",
    "medigatenews.com", "dailymedi.com", "dailypharm.com", "medipana.com",
    "kpanews.co.kr", "docdocdoc.co.kr", "monews.co.kr", "health.chosun.com",
    "khan.co.kr", "ohmynews.com", "nocutnews.co.kr", "newstomato.com",
    "businesspost.co.kr", "biospectator.com", "thebionews.net", "biotimes.co.kr",
    "ksilbo.co.kr", "joseilbo.com", "fnnews.com", "asiae.co.kr",
    "ilyo.co.kr", "newdaily.co.kr", "topdaily.kr",
    # 일본 매체
    "nikkei.com", "asahi.com", "yomiuri.co.jp", "mainichi.jp",
    "japantimes.co.jp",
    # 학술·정부
    "nih.gov", "ncbi.nlm.nih.gov", "pubmed.ncbi.nlm.nih.gov",
    "europa.eu", "who.int", "oecd.org",
}


def _extract_domain(url: str) -> str | None:
    """URL → 도메인 (www. 제거, 미디어·DB 사이트는 제외)"""
    try:
        host = urlparse(url).netloc.lower()
        host = re.sub(r"^www\.", "", host)
        if not host or any(host.endswith(s) for s in SKIP_DOMAINS):
            return None
        return host
    except Exception:
        return None


def tavily_search(query: str, max_results: int = 5) -> list[dict]:
    """Tavily 검색 → 결과 리스트"""
    print(f"🔍 Tavily 검색: '{query}' (최대 {max_results}건)")
    response = tavily.search(
        query=query,
        max_results=max_results,
        search_depth="basic",
    )
    return response["results"]


def extract_companies(results: list[dict], target_count: int) -> list[dict]:
    """Claude로 검색 결과에서 회사 정보 추출"""
    if not results:
        return []

    # URL에서 도메인 후보 미리 추출
    candidates = []
    for r in results:
        d = _extract_domain(r.get("url", ""))
        if d:
            candidates.append({"url": r["url"], "domain": d, "title": r["title"], "snippet": r["content"][:300]})

    if not candidates:
        return []

    prompt = f"""아래 검색 결과에서 **콜드체인·물류 화주 또는 포워더 회사** 정보를 JSON 배열로 추출하세요.

검색 결과 ({len(candidates)}개):
{json.dumps(candidates, ensure_ascii=False, indent=2)}

## ⚠️ 도메인 매칭 규칙 (가장 중요)

- **도메인은 그 회사의 공식 사이트일 때만 채움**.
- URL이 뉴스 기사·시장 리포트·블로그·플랫폼이면 → 그 URL의 도메인은 절대 회사 도메인 아님.
  - 예: `koreabiomed.com/Zuellig-Pharma-한국진출` → koreabiomed.com은 매체. Zuellig의 도메인 X.
- 도메인 회사명 매칭 명확히 확인:
  - `celltrion.com` ↔ "Celltrion" / "셀트리온" — 일치 ✅
  - `dhl.com` ↔ "DHL" — 일치 ✅
  - `koreabiomed.com` ↔ "Zuellig Pharma" — **불일치** ❌ → `domain: null`
- 후보 도메인 리스트에 회사 공식 사이트가 없으면 **`domain: null`** (추측 X).

## 회사 선정 규칙

- 회사명만 추출 (시장 리포트·뉴스 매체·미디어 자체 X)
- 같은 회사 중복 X
- 한국어 이름·영어 이름 둘 다 있으면 둘 다
- 산업: bio·food·logistics·pharma·forwarder·shipper·warehouse
- 국가: KR·US·JP·SG·CN·VN·DE 등 ISO 2자리
- 이해관계자: 화주·포워더·선사·인프라사 중 하나

응답 형식 (JSON 배열만, 다른 텍스트·코드블록 X):
[
  {{
    "name": "셀트리온",
    "name_kr": "셀트리온",
    "name_en": "Celltrion",
    "domain": "celltrion.com",
    "industry": "pharma",
    "country": "KR",
    "stakeholder_type": "화주"
  }}
]

최대 {target_count}개. **도메인 매칭 불확실하면 null** (잘못 매칭하지 말 것)."""

    print("🤖 Claude로 회사 정보 추출 중...")
    response_text = call_claude(prompt, timeout=120)

    # JSON 추출 (코드 블록 등 제거)
    m = re.search(r"\[.*\]", response_text, re.DOTALL)
    if not m:
        print(f"❌ Claude 응답에서 JSON 찾지 못함:\n{response_text[:500]}")
        return []

    try:
        companies = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        print(f"❌ JSON 파싱 실패: {e}\n{m.group(0)[:500]}")
        return []

    return companies[:target_count]


# ─────────────────────────────────────────────
# Hunter 이메일 추출
# ─────────────────────────────────────────────
def hunter_emails(domain: str, limit: int = 2) -> list[dict]:
    """Hunter Domain Search → 이메일 목록 (변환 전 raw)"""
    r = requests.get(
        "https://api.hunter.io/v2/domain-search",
        params={"domain": domain, "api_key": HUNTER_KEY, "limit": limit},
    )
    if r.status_code != 200:
        print(f"  ❌ Hunter 에러 {r.status_code}: {r.text[:200]}")
        return []

    data = r.json().get("data", {})
    emails = data.get("emails", [])
    return [
        {
            "email_raw": e["value"],
            "first_name": e.get("first_name"),
            "last_name": e.get("last_name"),
            "position": e.get("position"),
            "confidence": e.get("confidence") or 0,
            "type": e.get("type"),  # personal / generic
        }
        for e in emails
    ]


def update_hunter_usage(consumed: int):
    """hunter_usage_log 업데이트 (없으면 생성)"""
    from datetime import datetime
    month = datetime.now().strftime("%Y-%m")
    res = supabase.table("hunter_usage_log").select("*").eq("month", month).execute()
    if res.data:
        current = res.data[0]["credits_used"]
        supabase.table("hunter_usage_log").update({
            "credits_used": current + consumed,
            "credits_remaining": 25 - (current + consumed),
        }).eq("month", month).execute()
    else:
        supabase.table("hunter_usage_log").insert({
            "month": month,
            "credits_used": consumed,
            "credits_remaining": 25 - consumed,
        }).execute()


# ─────────────────────────────────────────────
# DB 저장
# ─────────────────────────────────────────────
def save_organization(c: dict) -> tuple[str | None, bool]:
    """organizations insert → (id, already_existed). 도메인 중복 시 기존 사용"""
    safe_dom = safe_domain(c.get("domain"))

    # 중복 체크 (도메인 기준)
    if safe_dom:
        exist = supabase.table("organizations").select("id").eq("domain", safe_dom).execute()
        if exist.data:
            print(f"  ↪ 이미 존재 (org_id={exist.data[0]['id'][:8]}...) — 재사용")
            return exist.data[0]["id"], True

    res = supabase.table("organizations").insert({
        "name": c.get("name") or c.get("name_en") or c.get("name_kr"),
        "name_kr": c.get("name_kr"),
        "name_en": c.get("name_en"),
        "domain": safe_dom,
        "industry": c.get("industry"),
        "country": c.get("country"),
        "stakeholder_type": c.get("stakeholder_type"),
    }).execute()
    return (res.data[0]["id"] if res.data else None), False


def save_person_and_lead(org_id: str, em: dict, source_detail: str) -> bool:
    """persons + leads insert. 이메일 중복 시 skip"""
    safe_em = safe_email(em["email_raw"])

    # 중복 체크
    exist = supabase.table("persons").select("id").eq("email", safe_em).execute()
    if exist.data:
        return False

    name = " ".join(filter(None, [em.get("first_name"), em.get("last_name")])) or None

    person_res = supabase.table("persons").insert({
        "organization_id": org_id,
        "name": name,
        "email": safe_em,
        "title": em.get("position"),
        "is_official_email": em.get("type") == "generic",
    }).execute()

    if not person_res.data:
        return False
    person_id = person_res.data[0]["id"]

    supabase.table("leads").insert({
        "person_id": person_id,
        "organization_id": org_id,
        "source": "tavily",
        "source_detail": source_detail,
        "stage": "lead",
        "score": em.get("confidence", 50),
    }).execute()
    return True


# ─────────────────────────────────────────────
# 메인 흐름
# ─────────────────────────────────────────────
def collect(query: str, max_companies: int = 3, emails_per_company: int = 2):
    """전체 수집 흐름"""
    results = tavily_search(query, max_results=max_companies * 2)
    companies = extract_companies(results, target_count=max_companies)

    if not companies:
        print("❌ 회사 추출 실패")
        return

    print(f"\n📊 회사 {len(companies)}개 추출\n")
    hunter_consumed = 0

    for c in companies:
        if not c.get("domain"):
            print(f"⚠️ {c.get('name')}: 도메인 불명 → 건너뜀")
            continue

        safe_dom = safe_domain(c["domain"])
        print(f"🏢 {c.get('name')} | {c['domain']} → {safe_dom}")

        org_id, existed = save_organization(c)
        if not org_id:
            print(f"  ❌ org 저장 실패")
            continue

        # ⚠️ Hunter credit 보호 — 이미 존재하는 회사는 스킵
        if existed:
            print(f"  ⏭️  이미 존재 → Hunter 호출 스킵 (credit 보호)\n")
            continue

        raw_emails = hunter_emails(c["domain"], limit=emails_per_company)
        hunter_consumed += 1
        print(f"  📧 Hunter 응답 {len(raw_emails)}건 (도메인 변환 후 저장)")

        saved = 0
        for em in raw_emails:
            if save_person_and_lead(org_id, em, source_detail=f"query: {query}"):
                saved += 1
                print(f"    ✅ {safe_email(em['email_raw'])} ({em.get('confidence')}%)")
            else:
                print(f"    ↪ {safe_email(em['email_raw'])} 중복 → skip")
        print(f"  → 신규 리드 {saved}건 생성\n")

    if hunter_consumed > 0:
        update_hunter_usage(hunter_consumed)
        print(f"📊 Hunter credit {hunter_consumed} 소비 기록됨")


# ─────────────────────────────────────────────
# 5 에이전트 협력 파이프라인 (의도→쿼리→수집→정제→Hunter→DB)
# ─────────────────────────────────────────────
def collect_pipeline(
    natural_query: str,
    max_companies: int = 3,
    emails_per_company: int = 0,
    n_queries: int = 5,
) -> dict:
    """
    의도파악 → 쿼리생성 → 수집 → 정제 → Hunter(옵션) → DB 저장.
    각 단계 결과를 dict로 반환 — 대시보드 시각화용.

    Args:
        natural_query: 자연어 ("한국 바이오 대기업 5개")
        max_companies: 회사 최대 수
        emails_per_company: 0이면 Hunter 호출 X (회사만 수집)
        n_queries: 쿼리 생성 변형 수

    Returns:
        각 단계별 결과 dict (대시보드용)
    """
    from src.agents.intent_parser import parse_intent
    from src.agents.query_generator import generate_queries
    from src.agents.normalizer import (
        normalize_company,
        normalize_email_record,
        safe_email,
    )

    result: dict = {"steps": []}

    # ── 1. 의도 파악 (Intent Parser) ──
    intent = parse_intent(natural_query)
    result["steps"].append({
        "step": 1,
        "name": "🧠 의도 파악 (Intent Parser)",
        "agent": "intent_parser.py",
        "input": natural_query,
        "output": {
            "industry": intent.get("industry"),
            "country": intent.get("country"),
            "size": intent.get("size"),
            "count": intent.get("count"),
            "stakeholder": intent.get("stakeholder"),
            "cold_chain": intent.get("cold_chain"),
        },
        "method": intent.get("method"),
        "summary": intent.get("intent_summary", ""),
    })
    result["intent"] = intent

    # ── 2. 쿼리 생성 (Query Generator) ──
    queries_data = generate_queries(intent, n=n_queries)
    result["steps"].append({
        "step": 2,
        "name": "🔁 쿼리 생성 (Query Generator)",
        "agent": "query_generator.py",
        "input": intent,
        "output": queries_data["queries"],
        "primary": queries_data["primary"],
        "method": queries_data["method"],
        "reasoning": queries_data.get("reasoning", ""),
    })
    result["queries"] = queries_data

    # ── 3. 수집 (Collector) — Tavily 검색 + Claude 회사 추출 ──
    tavily_results = tavily_search(queries_data["primary"], max_results=max_companies * 2)
    companies_raw = extract_companies(tavily_results, target_count=max_companies)
    result["steps"].append({
        "step": 3,
        "name": "🌐 수집 (Collector — Tavily + Claude)",
        "agent": "lead_collector.py",
        "input": queries_data["primary"],
        "tavily_results_count": len(tavily_results),
        "extracted_companies_count": len(companies_raw),
        "output": [
            {"name": c.get("name"), "domain": c.get("domain"), "industry": c.get("industry")}
            for c in companies_raw
        ],
    })
    result["raw_companies"] = companies_raw

    # ── 4. 정제 (Normalizer) — 표준화·중복·검증 ──
    normalized = [normalize_company(c) for c in companies_raw]
    unique = [n for n in normalized if not n["is_duplicate"] and n["valid"]]
    duplicates = [n for n in normalized if n["is_duplicate"]]
    invalid = [n for n in normalized if not n["valid"]]
    result["steps"].append({
        "step": 4,
        "name": "🧹 정제 (Normalizer)",
        "agent": "normalizer.py",
        "input_count": len(companies_raw),
        "output_count": len(unique),
        "duplicates_count": len(duplicates),
        "invalid_count": len(invalid),
        "output": [
            {"name": n["name"], "domain_safe": n["domain_safe"], "issues": n.get("issues", [])}
            for n in normalized
        ],
    })
    result["normalized"] = {
        "all": normalized,
        "unique": unique,
        "duplicates": duplicates,
        "invalid": invalid,
    }

    # ── 5. DB 저장 + Hunter (옵션) ──
    saved_persons_total = 0
    saved_leads_total = 0
    hunter_consumed = 0

    for n in unique:
        # 회사 정보를 raw 그대로 transform (collect 기존 흐름 활용)
        c_for_save = {
            "name": n["name"],
            "name_kr": n.get("name_kr"),
            "name_en": n.get("name_en"),
            "domain": n["domain_raw"],
            "industry": n.get("industry"),
            "country": n.get("country"),
            "stakeholder_type": n.get("stakeholder_type"),
        }

        org_id, existed = save_organization(c_for_save)
        if not org_id or existed:
            continue

        # Hunter 옵션 활성 시만
        if emails_per_company > 0 and n["domain_raw"]:
            raw_emails = hunter_emails(n["domain_raw"], limit=emails_per_company)
            hunter_consumed += 1
            for em in raw_emails:
                # 정제 적용
                em_norm = normalize_email_record(em)
                if not em_norm["valid_format"] or em_norm["is_duplicate"]:
                    continue
                if save_person_and_lead(org_id, em, source_detail=f"파이프라인: {natural_query[:50]}"):
                    saved_persons_total += 1
                    saved_leads_total += 1

    if hunter_consumed > 0:
        update_hunter_usage(hunter_consumed)

    result["steps"].append({
        "step": 5,
        "name": "💾 DB 저장",
        "agent": "lead_collector.py (save_organization·save_person_and_lead)",
        "output": {
            "new_organizations": len(unique),
            "new_persons": saved_persons_total,
            "new_leads": saved_leads_total,
            "hunter_credits_used": hunter_consumed,
        },
    })
    result["saved"] = {
        "organizations": len(unique),
        "persons": saved_persons_total,
        "leads": saved_leads_total,
        "hunter_credits_used": hunter_consumed,
    }

    return result


if __name__ == "__main__":
    import sys
    if "--pipeline" in sys.argv:
        sys.argv.remove("--pipeline")
        q = sys.argv[1] if len(sys.argv) > 1 else "한국 바이오 대기업 3개"
        from pprint import pprint
        result = collect_pipeline(q, max_companies=3, emails_per_company=0)
        pprint(result)
    else:
        q = sys.argv[1] if len(sys.argv) > 1 else "Korea cold chain pharmaceutical companies"
        collect(q, max_companies=3, emails_per_company=2)
