"""
너처링 에이전트 (Lead Nurturing)

5 단계 시퀀스 (Day 0/3/7/14/21):
| Step | Day | 콘텐츠 타입        | 의도                  |
|------|-----|--------------------|------------------------|
| 1    | 0   | case_study         | 동종업계 사례 (가치)    |
| 2    | 3   | trend              | 시장 인사이트 (가치)    |
| 3    | 7   | new_feature        | 신규 기능 소개 (가치)   |
| 4    | 14  | case_study         | 사회적 증명 (가치)      |
| 5    | 21  | meeting_proposal   | 미팅 제안 (요청)        |

대상: stage in (lead, MQL) AND nurturing.terminated 아님
종료: reply 받음 / unsubscribe / stage SAL+ 자동 전환 / Step 5 완료

상태 저장: leads.metadata.nurturing = {step, last_sent_at, terminated, reason}
"""
from __future__ import annotations

import os
import sys
from datetime import datetime, timezone, timedelta
from dateutil import parser as dt_parser
from dotenv import load_dotenv
from supabase import create_client

from src.agents.email_composer import compose_email

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

# ─────────────────────────────────────────────
# 시퀀스 정의
# ─────────────────────────────────────────────
SEQUENCE = [
    {"step": 1, "day": 0,  "template_type": "nurturing",         "content_type": "case_study"},
    {"step": 2, "day": 3,  "template_type": "nurturing",         "content_type": "trend"},
    {"step": 3, "day": 7,  "template_type": "nurturing",         "content_type": "new_feature"},
    {"step": 4, "day": 14, "template_type": "nurturing",         "content_type": "case_study"},
    {"step": 5, "day": 21, "template_type": "meeting_proposal",  "content_type": None},
]

TARGET_STAGES = {"lead", "MQL"}


# ─────────────────────────────────────────────
# 상태 조회·저장
# ─────────────────────────────────────────────
def get_state(lead: dict) -> dict:
    meta = lead.get("metadata") or {}
    return meta.get("nurturing") or {
        "step": 0,
        "last_sent_at": None,
        "terminated": False,
        "reason": None,
    }


def save_state(lead_id: str, state: dict):
    res = supabase.table("leads").select("metadata").eq("id", lead_id).execute()
    meta = (res.data[0].get("metadata") if res.data else {}) or {}
    meta["nurturing"] = state
    supabase.table("leads").update({"metadata": meta}).eq("id", lead_id).execute()


# ─────────────────────────────────────────────
# 종료 조건 체크
# ─────────────────────────────────────────────
def check_termination(lead: dict) -> tuple[bool, str | None]:
    """종료 사유 있으면 (True, reason). 아니면 (False, None)"""
    lead_id = lead["id"]
    person = lead.get("persons") or {}

    # 1. stage SAL/SQL → 종료
    if lead.get("stage") in {"SAL", "SQL", "opp", "win"}:
        return True, "stage_up"

    # 2. reply 이벤트 있으면 종료
    ev = supabase.table("email_events").select("id").eq(
        "lead_id", lead_id
    ).eq("event_type", "reply").limit(1).execute()
    if ev.data:
        return True, "replied"

    # 3. unsubscribe
    email = person.get("email")
    if email:
        un = supabase.table("unsubscribes").select("id").eq("email", email).execute()
        if un.data:
            return True, "unsubscribed"

    return False, None


# ─────────────────────────────────────────────
# 다음 step 도래 체크
# ─────────────────────────────────────────────
def determine_next_step(lead: dict) -> dict | None:
    """발송해야 할 다음 step 반환. 없으면 None."""
    state = get_state(lead)

    if state.get("terminated"):
        return None

    current = state.get("step", 0)
    last_sent = state.get("last_sent_at")

    # 시퀀스 완료
    if current >= len(SEQUENCE):
        return None

    next_step_def = SEQUENCE[current]  # 0-indexed → 다음 step
    next_day = next_step_def["day"]

    # Step 1 (Day 0) = 시작 안 했으면 즉시 발송
    if current == 0:
        return next_step_def

    # Day 도래 체크 — last_sent_at + (next_day - prev_day) <= now
    prev_day = SEQUENCE[current - 1]["day"]
    interval_days = next_day - prev_day

    if not last_sent:
        return next_step_def  # 이력 없으면 그냥 발송

    last_dt = dt_parser.isoparse(last_sent) if isinstance(last_sent, str) else last_sent
    if last_dt.tzinfo is None:
        last_dt = last_dt.replace(tzinfo=timezone.utc)

    due_at = last_dt + timedelta(days=interval_days)
    now = datetime.now(timezone.utc)

    if now >= due_at:
        return next_step_def
    return None


# ─────────────────────────────────────────────
# 대상 검색
# ─────────────────────────────────────────────
def find_candidates() -> list[dict]:
    """너처링 대상 리드 검색 (stage = lead/MQL)"""
    res = supabase.table("leads").select(
        "*, persons(*), organizations(*)"
    ).in_("stage", list(TARGET_STAGES)).execute()
    return res.data or []


# ─────────────────────────────────────────────
# 발송 (드래프트 생성)
# ─────────────────────────────────────────────
def send_nurturing(lead: dict, step_def: dict, verbose: bool = True) -> bool:
    """compose_email 호출 + state 갱신. 실제 메일 발송은 모킹 (email_sent_log 기록)."""
    lead_id = lead["id"]
    person = lead.get("persons") or {}
    org = lead.get("organizations") or {}

    if verbose:
        print(f"  📨 Step {step_def['step']} (Day {step_def['day']}) → {step_def['template_type']}/{step_def['content_type'] or '-'}")

    # email_composer가 type 자동 결정. step 5는 meeting_proposal 강제.
    template_type = step_def["template_type"] if step_def["step"] == 5 else None
    try:
        result = compose_email(lead_id, template_type=template_type)
    except Exception as e:
        if verbose:
            print(f"    ❌ 메일 생성 실패: {e}")
        return False

    # state 갱신
    state = get_state(lead)
    state["step"] = step_def["step"]
    state["last_sent_at"] = datetime.now(timezone.utc).isoformat()
    state["content_type"] = step_def["content_type"]
    if step_def["step"] == len(SEQUENCE):
        state["terminated"] = True
        state["reason"] = "sequence_completed"
    save_state(lead_id, state)

    if verbose:
        print(f"    ✅ 드래프트 저장 (template={template_type or '자동'})")
    return True


# ─────────────────────────────────────────────
# 메인 흐름
# ─────────────────────────────────────────────
def nurture_all(dry_run: bool = False):
    """전체 너처링 대상 검사 + 발송"""
    candidates = find_candidates()
    if not candidates:
        print("📭 너처링 대상 없음 (stage = lead/MQL인 리드 0건)")
        return

    print(f"📅 너처링 대상 검사 중 — {len(candidates)}건\n")

    summary = {"sent": 0, "skipped": 0, "terminated": 0}

    for lead in candidates:
        org_name = (lead.get("organizations") or {}).get("name", "?")
        person_name = (lead.get("persons") or {}).get("name", "?")
        state = get_state(lead)

        # 1. 종료 조건 체크
        should_term, reason = check_termination(lead)
        if should_term and not state.get("terminated"):
            state["terminated"] = True
            state["reason"] = reason
            save_state(lead["id"], state)
            print(f"🚫 {org_name} - {person_name}: 종료 ({reason})")
            summary["terminated"] += 1
            continue

        if state.get("terminated"):
            print(f"⏭️  {org_name} - {person_name}: 이미 종료 ({state.get('reason')})")
            summary["skipped"] += 1
            continue

        # 2. 다음 step 도래?
        next_step = determine_next_step(lead)
        if not next_step:
            print(f"⏸️  {org_name} - {person_name}: 아직 도래 X (현재 Step {state.get('step', 0)})")
            summary["skipped"] += 1
            continue

        # 3. 발송
        print(f"🎯 {org_name} - {person_name} (현재 Step {state.get('step', 0)} → Step {next_step['step']})")
        if dry_run:
            print(f"   [DRY RUN] Step {next_step['step']} / {next_step['template_type']} / {next_step['content_type'] or '-'}")
            summary["sent"] += 1
        else:
            ok = send_nurturing(lead, next_step)
            if ok:
                summary["sent"] += 1
        print()

    print("=" * 50)
    print(f"✅ 완료 — 발송 {summary['sent']} / 종료 {summary['terminated']} / 스킵 {summary['skipped']}")


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    nurture_all(dry_run=dry)
