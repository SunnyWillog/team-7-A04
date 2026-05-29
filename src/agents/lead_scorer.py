"""
분류·스코어 에이전트
- Fit 점수 (70점): 산업·규모·직책·출처·이메일 신뢰도
- 행동 점수 (30점): open·click·reply + recency weighting
- 총점 0-100 → stage 자동 전환 (potential → lead → MQL → SAL → SQL)
- lead_score_history 기록 (변화 이력 추적)

⚠️ 실제 트래킹은 SendGrid·Mailgun webhook 연동 시 자동.
   현재는 email_events 모킹 데이터 기반.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from dateutil import parser as dt_parser
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


# ─────────────────────────────────────────────
# 1. Fit 점수 (70점)
# ─────────────────────────────────────────────
def score_industry(org: dict) -> tuple[int, str]:
    """산업·이해관계자 적합도 (20점)"""
    industry = (org.get("industry") or "").lower()
    stakeholder = (org.get("stakeholder_type") or "").lower()

    if any(k in industry for k in ["pharma", "bio", "food", "바이오", "제약", "식품"]):
        return 20, f"콜드체인 화주 산업 ({industry or stakeholder})"
    if any(k in industry for k in ["logistics", "forwarder", "물류", "포워더"]) or "포워더" in stakeholder:
        return 15, f"3PL/포워더 ({industry or stakeholder})"
    if "shipper" in stakeholder or "선사" in stakeholder:
        return 10, f"선사"
    if "warehouse" in industry or "인프라" in stakeholder:
        return 7, f"인프라사"
    return 5, f"산업 미상 ({industry or '?'})"


def score_size(org: dict) -> tuple[int, str]:
    """회사 규모·국가 (15점)"""
    country = (org.get("country") or "").upper()
    emp = org.get("employee_count") or 0
    size_cat = (org.get("size_category") or "").lower()

    is_target_country = country in {"KR", "JP", "US", "DE", "SG"}

    if emp >= 1000 or "대기업" in size_cat:
        return (15 if is_target_country else 12), f"대기업 ({country})"
    if emp >= 100 or "중견" in size_cat:
        return (12 if is_target_country else 10), f"중견 ({country})"
    if emp > 0 or size_cat:
        return 5, f"SMB ({country})"
    return 5, f"규모 미상 ({country or '?'})"


def score_title(person: dict) -> tuple[int, str]:
    """직책 결정권자 (15점)"""
    title = (person.get("title") or "").lower()

    c_level = ["ceo", "cto", "coo", "cfo", "founder", "president", "대표", "사장"]
    vp = ["vp", "vice president", "전무", "상무", "부사장"]
    director = ["director", "head", "이사", "본부장", "팀장"]
    manager = ["manager", "lead", "매니저", "실장", "차장"]

    if any(k in title for k in c_level):
        return 15, f"C-level ({person.get('title')})"
    if any(k in title for k in vp):
        return 13, f"VP/임원 ({person.get('title')})"
    if any(k in title for k in director):
        return 10, f"디렉터급 ({person.get('title')})"
    if any(k in title for k in manager):
        return 7, f"매니저급 ({person.get('title')})"
    if title:
        return 5, f"실무 ({person.get('title')})"
    return 3, "직책 미상"


def score_source(lead: dict) -> tuple[int, str]:
    """출처·세부 (10점)"""
    source = (lead.get("source") or "").lower()
    detail = lead.get("source_detail") or ""

    if source == "exhibition":
        return 10, f"전시회 인입 ({detail or 'exhibition'})"
    if source == "pipedrive":
        return 8, "기존 CRM 리드"
    if source in {"webform", "email"}:
        return 7, f"인입 문의 ({source})"
    if source in {"tavily", "hunter"}:
        return 5, "외부 발굴 (자동)"
    return 5, f"기타 ({source})"


def score_email_quality(person: dict) -> tuple[int, str]:
    """이메일 신뢰도·공식 여부 (10점)"""
    email = person.get("email") or ""
    is_official = person.get("is_official_email", False)

    if is_official:
        return 10, "공식 이메일 (info@·sales@)"

    # email local part로 추정
    local = email.split("@")[0] if "@" in email else ""
    if local in {"info", "sales", "contact", "hello", "marketing"}:
        return 10, f"공식 이메일 ({local}@)"
    if "." in local or local.count("_") > 0:
        return 8, "개인 이메일 (이름 패턴)"
    if email:
        return 6, "개인 이메일"
    return 0, "이메일 없음"


def compute_fit_score(lead: dict, person: dict, org: dict) -> tuple[int, list[str]]:
    """Fit 5항목 합산 (max 70)"""
    breakdown = []
    total = 0

    for fn, args in [
        (score_industry, (org,)),
        (score_size, (org,)),
        (score_title, (person,)),
        (score_source, (lead,)),
        (score_email_quality, (person,)),
    ]:
        pts, reason = fn(*args)
        total += pts
        breakdown.append(f"{pts:+d} {reason}")

    return total, breakdown


# ─────────────────────────────────────────────
# 2. 행동 점수 (30점) — recency 적용
# ─────────────────────────────────────────────
EVENT_POINTS = {"open": 3, "click": 6, "reply": 15}
EVENT_CAPS = {"open": 9, "click": 18, "reply": 15}


def recency_weight(occurred_at: str | datetime) -> float:
    """단순 구간: 0-7일=1.0 / 8-30일=0.5 / 31일+=0.1"""
    if isinstance(occurred_at, str):
        # Supabase가 마이크로초 5자리 반환할 때 fromisoformat 실패 → dateutil 사용
        occurred_at = dt_parser.isoparse(occurred_at)
    if occurred_at.tzinfo is None:
        occurred_at = occurred_at.replace(tzinfo=timezone.utc)

    days = (datetime.now(timezone.utc) - occurred_at).days
    if days <= 7:
        return 1.0
    if days <= 30:
        return 0.5
    return 0.1


def compute_behavior_score(lead_id: str) -> tuple[int, list[str]]:
    """email_events 누적 점수 (max 30, recency 적용)"""
    res = supabase.table("email_events").select("*").eq("lead_id", lead_id).execute()
    events = res.data or []

    if not events:
        return 0, ["행동 이벤트 없음"]

    per_type = {"open": 0.0, "click": 0.0, "reply": 0.0}
    breakdown = []

    for e in events:
        et = e["event_type"]
        if et not in EVENT_POINTS:
            continue
        w = recency_weight(e["occurred_at"])
        pts = EVENT_POINTS[et] * w
        per_type[et] = min(per_type[et] + pts, EVENT_CAPS[et])

    for et, pts in per_type.items():
        if pts > 0:
            count = sum(1 for e in events if e["event_type"] == et)
            breakdown.append(f"+{pts:.1f} {et} × {count} (recency 적용)")

    total = round(sum(per_type.values()))
    return min(total, 30), breakdown


# ─────────────────────────────────────────────
# 3. Stage 전환
# ─────────────────────────────────────────────
# Stage 결정은 lifecycle 에이전트로 분리 — 영업 funnel 단계는 별도 책임
from src.agents.lifecycle import determine_stage  # noqa: E402


# ─────────────────────────────────────────────
# 4. 메인 — 리드 1건 스코어
# ─────────────────────────────────────────────
def score_lead(lead_id: str, verbose: bool = True) -> dict:
    """리드 1건 점수 계산 + DB 업데이트 + history 기록"""
    res = supabase.table("leads").select(
        "*, persons(*), organizations(*)"
    ).eq("id", lead_id).execute()

    if not res.data:
        return {"error": "lead not found"}

    lead = res.data[0]
    person = lead.get("persons") or {}
    org = lead.get("organizations") or {}

    fit_score, fit_breakdown = compute_fit_score(lead, person, org)
    beh_score, beh_breakdown = compute_behavior_score(lead_id)
    total = fit_score + beh_score
    new_stage = determine_stage(total, lead)
    # 영업 파이프라인 진입 시 점수도 최소 보장
    if (lead.get("metadata") or {}).get("in_pipeline") and new_stage == "SAL" and total < 68:
        total = 68
    elif (lead.get("metadata") or {}).get("in_pipeline") and new_stage == "SQL" and total < 82:
        total = 82

    old_score = lead.get("score") or 0
    old_stage = lead.get("stage")
    delta = total - old_score

    if verbose:
        org_name = org.get("name", "?")
        person_name = person.get("name", "?")
        print(f"📊 {org_name} - {person_name}")
        print(f"   이전: {old_score}점 ({old_stage}) → 새: {total}점 ({new_stage})")
        print(f"   Fit ({fit_score}/70):")
        for line in fit_breakdown:
            print(f"     {line}")
        print(f"   행동 ({beh_score}/30):")
        for line in beh_breakdown:
            print(f"     {line}")
        if old_stage != new_stage:
            print(f"   🎯 stage 전환: {old_stage} → {new_stage}")
        print()

    # leads 업데이트
    supabase.table("leads").update({
        "score": total,
        "stage": new_stage,
    }).eq("id", lead_id).execute()

    # history 기록
    if delta != 0 or old_stage != new_stage:
        reasons = " / ".join(fit_breakdown + beh_breakdown)
        supabase.table("lead_score_history").insert({
            "lead_id": lead_id,
            "delta": delta,
            "reason": reasons[:500],
            "new_score": total,
            "triggered_by": "auto",
        }).execute()

    return {
        "lead_id": lead_id,
        "old_score": old_score,
        "new_score": total,
        "delta": delta,
        "old_stage": old_stage,
        "new_stage": new_stage,
        "fit_breakdown": fit_breakdown,
        "behavior_breakdown": beh_breakdown,
    }


def score_all(verbose: bool = True):
    """모든 리드 재계산"""
    res = supabase.table("leads").select("id").execute()
    leads = res.data or []
    print(f"📊 총 {len(leads)}건 리드 재계산\n")

    summary = {"upgraded": 0, "downgraded": 0, "unchanged": 0}
    for l in leads:
        result = score_lead(l["id"], verbose=verbose)
        if result.get("delta", 0) > 0:
            summary["upgraded"] += 1
        elif result.get("delta", 0) < 0:
            summary["downgraded"] += 1
        else:
            summary["unchanged"] += 1

    print("=" * 50)
    print(f"✅ 완료 — 상승 {summary['upgraded']} / 하락 {summary['downgraded']} / 동일 {summary['unchanged']}")


def compute_only(lead_id: str) -> dict:
    """DB 업데이트 X. 점수·breakdown만 계산해서 반환 (대시보드 조회용)."""
    res = supabase.table("leads").select(
        "*, persons(*), organizations(*)"
    ).eq("id", lead_id).execute()
    if not res.data:
        return {}

    lead = res.data[0]
    person = lead.get("persons") or {}
    org = lead.get("organizations") or {}

    fit_score, fit_breakdown = compute_fit_score(lead, person, org)
    beh_score, beh_breakdown = compute_behavior_score(lead_id)

    return {
        "fit_score": fit_score,
        "fit_breakdown": fit_breakdown,
        "behavior_score": beh_score,
        "behavior_breakdown": beh_breakdown,
        "total": fit_score + beh_score,
        "stage": determine_stage(fit_score + beh_score),
    }


def score_by_name(query: str):
    """회사명·담당자명으로 검색해서 매칭 리드 모두 재계산"""
    res = supabase.table("leads").select(
        "id, organizations(name), persons(name)"
    ).execute()

    matched = []
    for l in res.data or []:
        org = l.get("organizations") or {}
        person = l.get("persons") or {}
        if query in (org.get("name") or "") or query in (person.get("name") or ""):
            matched.append(l)

    if not matched:
        print(f"❌ '{query}' 매칭 리드 없음")
        return

    print(f"🔎 '{query}' 매칭 {len(matched)}건\n")
    for m in matched:
        score_lead(m["id"])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        arg = sys.argv[1]
        # UUID 형식 (8-4-4-4-12) 인지 확인
        if len(arg) == 36 and arg.count("-") == 4:
            score_lead(arg)
        else:
            # 회사명·담당자명으로 검색
            score_by_name(arg)
    else:
        # 전체 재계산
        score_all()
