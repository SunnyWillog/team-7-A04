"""
라우팅 에이전트 (Router)
- 분류 결과 + 국가 + 메모 → 영업 팀 자동 배정
- 결과: leads.assigned_team_id + assigned_at
- guardian_logs 기록 (배정 사유·신뢰도)

룰 우선순위:
1. 외국 본사 (JP/US/SG)        → 해당 법인
2. 국책 연구과제                → 연구기팀
3. 디바이스·센서 단독           → 디바이스부서
4. SI / 니즈 다중               → 분류미정 (NULL)
5. 콜드체인 상품군              → 바이오사업부 영업
6. 비-콜드체인                  → 펄스부서
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


COLD_CHAIN_PRODUCTS = {"바이오·의약품", "코스메틱", "식품·식자재"}

# teams 이름 → id 캐시
_TEAM_CACHE: dict[str, str] = {}


def get_team_id(name: str) -> str | None:
    if name in _TEAM_CACHE:
        return _TEAM_CACHE[name]
    res = sb.table("teams").select("id").eq("name", name).execute()
    tid = res.data[0]["id"] if res.data else None
    _TEAM_CACHE[name] = tid
    return tid


SALES_STAGES = {"SAL", "SQL", "opp", "win"}  # 영업 사람 배정 대상


def decide_team(lead: dict) -> tuple[str | None, str, float]:
    """리드 정보 → (팀 이름 or None, 사유, 신뢰도)
    SAL+ 단계만 영업 팀 배정. lead/MQL/potential은 너처링 캠페인 영역.
    """
    org = lead.get("organizations") or {}
    meta = lead.get("metadata") or {}
    classification = meta.get("classification") or {}

    stage = lead.get("stage", "")
    country = (org.get("country") or "").upper()
    product_group = classification.get("product_group", "")
    service = classification.get("service", "")
    needs = classification.get("needs", [])

    # 0. SAL+ 단계인지 확인 (영업 배정 표준)
    if stage not in SALES_STAGES:
        return None, f"영업 배정 대상 외 — stage `{stage}` (너처링·캠페인 영역, SAL 진입 시 자동 배정)", 1.0

    memo_combined = " ".join(filter(None, [
        meta.get("memo", ""),
        meta.get("need_detail", ""),
        meta.get("customer_trait", ""),
        meta.get("customer_type", ""),
        meta.get("interest_product", ""),
        meta.get("purpose", ""),
        org.get("stakeholder_type", ""),
        org.get("service_inquiry_type", ""),
        org.get("industry", ""),
    ])).lower()

    # 1. 외국 본사 (최우선)
    if country == "JP":
        return "JP 법인", "일본 기업 — 본사 위치 기반", 1.0
    if country == "US":
        return "US 법인", "미국 기업 — 본사 위치 기반", 1.0
    if country == "SG":
        return "SG 법인", "싱가포르 기업 — 본사 위치 기반", 1.0

    # 2. 국책 연구과제
    research_kws = ["국책", "연구과제", "r&d", "rnd", "국가과제", "정부과제", "공공과제"]
    if any(kw in memo_combined for kw in research_kws):
        return "연구기팀", "국책 연구과제 키워드 매칭", 0.85

    # 3. 디바이스·센서 단독 (콜드체인 X)
    device_kws = ["스마트물류솔루션", "스마트물류", "iot", "디바이스 편입",
                   "센서로", "센서 도입", "타사 시스템", "자사 시스템 편입"]
    has_device = any(kw in memo_combined for kw in device_kws)
    if has_device and product_group not in COLD_CHAIN_PRODUCTS:
        return "디바이스부서", "디바이스·센서 단독 관심 (콜드체인 X)", 0.8

    # 4. SI / 니즈 다중 → 분류미정
    if service == "SI·플랫폼 연계":
        return None, "SI·플랫폼 연계 — 수동 검토 필요", 0.5
    if len(needs) >= 3:
        return None, f"니즈 다중 ({len(needs)}개: {', '.join(needs)}) — 수동 검토", 0.5

    # 5. 콜드체인 상품군 → 바이오사업부 영업
    if product_group in COLD_CHAIN_PRODUCTS:
        return "바이오사업부 영업", f"{product_group} 콜드체인 상품군", 0.9

    # 6. 비-콜드체인 → 펄스부서
    return "펄스부서", f"비-콜드체인 ({product_group or '기타'})", 0.85


def route_lead(lead_id: str, verbose: bool = True, record: bool = True) -> dict:
    """리드 1건 라우팅 + DB 업데이트"""
    res = sb.table("leads").select(
        "*, persons(name), organizations(name, country)"
    ).eq("id", lead_id).execute()
    if not res.data:
        return {"error": "lead not found"}

    lead = res.data[0]
    team_name, reason, conf = decide_team(lead)

    now_iso = datetime.now(timezone.utc).isoformat()
    update_data: dict = {"assigned_at": now_iso}
    if team_name:
        tid = get_team_id(team_name)
        update_data["assigned_team_id"] = tid
    else:
        update_data["assigned_team_id"] = None

    sb.table("leads").update(update_data).eq("id", lead_id).execute()

    if record:
        # 검증 에이전트 자동 호출 — 라우팅 일관성 안전망
        from src.agents.guardian import guard_routing
        stage = lead.get("stage")
        team_id_for_guard = team_name if team_name else None
        guard_routing(lead_id, stage, team_id_for_guard, reasoning_in=reason, record=True)

    if verbose:
        org_name = (lead.get("organizations") or {}).get("name", "?")
        person = (lead.get("persons") or {}).get("name", "?")
        emoji = "🎯" if team_name else "⚠️"
        print(f"{emoji} {org_name} - {person}: {team_name or '분류미정'} ({conf:.2f}) — {reason}")

    return {"team": team_name, "reason": reason, "confidence": conf}


def route_all(force: bool = False):
    """전체 리드 라우팅"""
    res = sb.table("leads").select("id, assigned_team_id").execute()
    all_leads = res.data or []
    print(f"📍 총 {len(all_leads)}건 라우팅 시작\n")

    summary = {"assigned": 0, "unassigned": 0, "skipped": 0}
    by_team: dict[str, int] = {}

    for ld in all_leads:
        if not force and ld.get("assigned_team_id"):
            summary["skipped"] += 1
            continue
        result = route_lead(ld["id"])
        if result.get("team"):
            summary["assigned"] += 1
            by_team[result["team"]] = by_team.get(result["team"], 0) + 1
        else:
            summary["unassigned"] += 1

    print("=" * 50)
    print(f"✅ 완료 — 배정 {summary['assigned']} / 미정 {summary['unassigned']} / 스킵 {summary['skipped']}")
    print("\n팀별 배정 분포:")
    for team, count in sorted(by_team.items(), key=lambda x: -x[1]):
        print(f"  {team}: {count}건")


def route_by_name(query: str):
    res = sb.table("leads").select("id, organizations(name), persons(name)").execute()
    matched = []
    for l in res.data or []:
        org_name = (l.get("organizations") or {}).get("name", "")
        person_name = (l.get("persons") or {}).get("name", "")
        if query in org_name or query in person_name:
            matched.append(l)

    if not matched:
        print(f"❌ '{query}' 매칭 리드 없음")
        return

    print(f"🔎 '{query}' 매칭 {len(matched)}건\n")
    for m in matched:
        route_lead(m["id"])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--all":
        force = "--force" in args
        route_all(force=force)
    elif args:
        route_by_name(args[0])
    else:
        print("사용법:")
        print("  python -m src.agents.router --all          # 미배정만")
        print("  python -m src.agents.router --all --force  # 전체 재배정")
        print("  python -m src.agents.router '셀트리온'     # 이름 검색")
