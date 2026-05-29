"""
영업 파이프라인 진입 회사 = stage SAL/SQL 강제 (자료 일치)
- metadata.in_pipeline=True → 가능성 % 기반 stage 결정
- score 보정 (SAL 70 / SQL 82 이상 보장)
- lead_score_history에 사유 기록
"""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

res = sb.table("leads").select("id, metadata, score, stage, organizations(name), persons(name)").execute()
all_leads = res.data or []

fixed = 0
for ld in all_leads:
    meta = ld.get("metadata") or {}
    if not meta.get("in_pipeline"):
        continue

    pct = meta.get("probability") or 0
    sales_assigned = meta.get("sales_owner_assigned", False)
    deal_status = meta.get("deal_status", "")

    # stage 결정
    if pct >= 50:
        new_stage, new_score = "SQL", max(ld.get("score") or 0, 82)
        reason = f"영업 파이프라인 진입·가능성 {pct}% (자료 2단계)"
    elif pct >= 30:
        new_stage, new_score = "SAL", max(ld.get("score") or 0, 70)
        reason = f"영업 파이프라인 진입·가능성 {pct}% (자료 2단계)"
    elif sales_assigned or deal_status:
        new_stage, new_score = "SAL", max(ld.get("score") or 0, 68)
        reason = "영업 파이프라인 진입·영업 담당 배정 (자료 2단계)"
    else:
        new_stage, new_score = "SAL", max(ld.get("score") or 0, 67)
        reason = "영업 파이프라인 진입 (자료 2단계)"

    old_stage = ld.get("stage")
    old_score = ld.get("score") or 0

    if new_stage == old_stage and new_score == old_score:
        continue

    sb.table("leads").update({"stage": new_stage, "score": new_score}).eq("id", ld["id"]).execute()

    # 히스토리 기록
    sb.table("lead_score_history").insert({
        "lead_id": ld["id"],
        "delta": new_score - old_score,
        "reason": reason,
        "new_score": new_score,
        "triggered_by": "pipeline_override",
    }).execute()

    org_name = (ld.get("organizations") or {}).get("name", "?")
    person_name = (ld.get("persons") or {}).get("name", "?")
    print(f"  ✅ {org_name} - {person_name}: {old_stage}({old_score}) → {new_stage}({new_score})")
    fixed += 1

print(f"\n✅ {fixed}건 보정 완료")
