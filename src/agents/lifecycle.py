"""생애주기 (Lifecycle) 에이전트 — 리드 Stage 자동 결정

점수와 시그널로 리드 funnel 단계를 자동 결정:
  potential → lead → MQL → SAL → SQL → customer / lost

각 단계 결정 시 자동 트리거:
- 너처링 시퀀스 (lead → MQL)
- 영업 배정 (SAL+ 만 라우팅 — 메모리 룰)
- SLA 카운트 (SQL → 미팅)
- 점수 cap (SQL 도달 후 더 안 올림)
- 영업 파이프라인 진입 보호 (자동 점수 떨어져도 SAL 이상 유지)
"""
from __future__ import annotations


# ─────────────────────────────────────────────
# Stage 정의 + 결정 규칙
# ─────────────────────────────────────────────
STAGES = {
    "potential": {"order": 0, "label": "잠재", "desc": "발굴됨, 미접촉"},
    "lead": {"order": 1, "label": "리드", "desc": "콜드메일 1회 발송"},
    "MQL": {"order": 2, "label": "마케팅 적합 리드", "desc": "콘텐츠 열람·관심 시그널"},
    "SAL": {"order": 3, "label": "영업 수용", "desc": "영업이 받을 만한 수준"},
    "SQL": {"order": 4, "label": "영업 적합 리드", "desc": "미팅 잡힘·진성 의향"},
    "customer": {"order": 5, "label": "고객", "desc": "계약 완료"},
    "lost": {"order": -1, "label": "Lost", "desc": "이탈·수신거부·비활성"},
}


def determine_stage(score: int, lead: dict | None = None) -> str:
    """점수 기반 stage. 영업 파이프라인 진입 시 최소 SAL 보장.

    Args:
        score: 0-100 정수 점수 (lead_scorer.compute_fit_score + compute_behavior_score 합)
        lead: 리드 dict (metadata.in_pipeline·probability 활용)

    Returns:
        stage 문자열 ("potential" | "lead" | "MQL" | "SAL" | "SQL")
    """
    base = (
        "SQL" if score >= 80 else
        "SAL" if score >= 65 else
        "MQL" if score >= 50 else
        "lead" if score >= 30 else
        "potential"
    )
    # 영업 파이프라인 진입 보호 — in_pipeline 메타데이터 = 영업 진행 중. 자동 점수 떨어져도 SAL 이상
    if lead and (lead.get("metadata") or {}).get("in_pipeline"):
        pct = (lead.get("metadata") or {}).get("probability") or 0
        if pct >= 50:
            return "SQL" if base != "SQL" else base
        # SAL 이상 보장
        if base in ("potential", "lead", "MQL"):
            return "SAL"
    return base


def stage_label(stage: str) -> str:
    """한국어 라벨"""
    return STAGES.get(stage, {}).get("label", stage)


def is_sales_assignable(stage: str) -> bool:
    """영업 배정 가능 단계 — SAL+ 만 (메모리 룰)"""
    return STAGES.get(stage, {}).get("order", -99) >= 3


def is_nurturing_active(stage: str) -> bool:
    """너처링 시퀀스가 도는 단계 — lead·MQL"""
    return stage in ("lead", "MQL")


def next_action(stage: str) -> str:
    """단계별 다음 액션 가이드"""
    return {
        "potential": "발굴 직후 — 콜드메일 1회 발송",
        "lead": "콜드 발송 후 응답 대기 → Day3 너처링 시작",
        "MQL": "콘텐츠 열람 활성 → 미팅 제안 메일 검토",
        "SAL": "영업 배정 — 라우팅된 팀이 후속 조치",
        "SQL": "미팅 일정 잡힘 — SLA 카운트 시작",
        "customer": "계약 완료 — 사후 관리",
        "lost": "이탈 — Re-engagement 캠페인 대상",
    }.get(stage, "")


# ─────────────────────────────────────────────
# CLI — 단일 리드 stage 확인
# ─────────────────────────────────────────────
if __name__ == "__main__":
    import os, sys
    from dotenv import load_dotenv
    from supabase import create_client

    load_dotenv()
    sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

    if len(sys.argv) < 2:
        print("사용: python -m src.agents.lifecycle <회사명 or 리드 ID>")
        sys.exit(1)

    arg = sys.argv[1]
    # 회사명으로 lead 조회
    org = sb.table("organizations").select("id, name").ilike("name", f"%{arg}%").limit(1).execute()
    if not org.data:
        # 리드 ID 시도
        lead = sb.table("leads").select("*, organizations(name)").eq("id", arg).execute()
        if not lead.data:
            print(f"❌ '{arg}' 찾을 수 없음")
            sys.exit(1)
        lead_row = lead.data[0]
    else:
        org_id = org.data[0]["id"]
        lead = sb.table("leads").select("*, organizations(name)").eq("organization_id", org_id).limit(1).execute()
        if not lead.data:
            print(f"❌ {org.data[0]['name']} 리드 없음")
            sys.exit(1)
        lead_row = lead.data[0]

    score = lead_row.get("score") or 0
    stage_calc = determine_stage(score, lead_row)
    stage_db = lead_row.get("stage")
    org_name = (lead_row.get("organizations") or {}).get("name", "?")

    print(f"🔍 {org_name} 생애주기 분석")
    print(f"   점수: {score}")
    print(f"   DB stage: {stage_db}")
    print(f"   계산 stage: {stage_calc} ({stage_label(stage_calc)})")
    print(f"   영업 배정 가능: {'✅' if is_sales_assignable(stage_calc) else '❌'}")
    print(f"   너처링 활성: {'✅' if is_nurturing_active(stage_calc) else '❌'}")
    print(f"   다음 액션: {next_action(stage_calc)}")
    if stage_db != stage_calc:
        print(f"   ⚠️ DB와 계산 결과 불일치 — lead_scorer 재실행 권장")
