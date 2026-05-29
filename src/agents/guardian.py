"""
가디언 에이전트 (Guardian) — AI 출력 검증·안전장치
할루시네이션·법적 위험·스팸을 자동 검사하여 발송 차단·검토 권장.

5가지 검증:
1. unsubscribe — 수신거부 명단 차단
2. hallucination — content_library에 없는 사실 인용 X (Claude 판단)
3. legal — tavily/hunter 외부 발굴 = 사람 검토 권장 (GDPR·KISA 등 외부 컨택 위험)
4. spam — 스팸 키워드·과도한 대문자·링크 과다
5. domain_safety — 발송 전 willogtest- 도메인 확인 (안전망)

결과:
- passed: 발송 OK
- needs_review: 검토 권장 (영업 담당이 한 번 더 봐야)
- blocked: 발송 차단

기록: guardian_logs 테이블 (target_type / check_type / result / confidence / reasoning)
"""
from __future__ import annotations

import os
import re
import sys
import json
from dotenv import load_dotenv
from supabase import create_client

from src.agents.claude_helper import call_claude

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


# ─────────────────────────────────────────────
# 1. 수신거부
# ─────────────────────────────────────────────
def check_unsubscribe(to_email: str) -> dict:
    res = supabase.table("unsubscribes").select("id").eq("email", to_email).execute()
    if res.data:
        return {
            "check_type": "unsubscribe",
            "result": "blocked",
            "confidence": 1.0,
            "reasoning": f"수신거부 명단에 있음 ({to_email})",
        }
    return {
        "check_type": "unsubscribe",
        "result": "passed",
        "confidence": 1.0,
        "reasoning": "수신거부 명단에 없음",
    }


# ─────────────────────────────────────────────
# 2. 할루시네이션 (Claude 판단)
# ─────────────────────────────────────────────
def check_hallucination(email_subject: str, email_body: str) -> dict:
    # content_library에 있는 사실들 모음
    res = supabase.table("content_library").select("type, title, body").execute()
    library = res.data or []
    facts = "\n".join([f"- [{c['type']}] {c['title']}: {c['body']}" for c in library])

    prompt = f"""당신은 영업 메일의 사실 검증을 담당하는 가디언 에이전트입니다.

# 아래는 윌로그의 공식 콘텐츠 라이브러리 (모든 사실 출처)
{facts}

# 검증할 메일 본문
제목: {email_subject}
본문:
{email_body}

# 검증 규칙
- 메일에 인용된 **회사명·통계·인증·고객사례·신기능·날짜·수치**가 공식 콘텐츠 라이브러리에 명확히 있는가?
- 라이브러리에 없는 새 사실을 만들었거나 (할루시네이션) 수치를 부풀렸으면 needs_review 또는 blocked.
- 일반적 인사·서론·서비스 일반 소개는 OK (검증 불필요).

# 응답 형식 (JSON only, 다른 텍스트 X)
{{
  "result": "passed" | "needs_review" | "blocked",
  "confidence": 0.0 ~ 1.0,
  "reasoning": "한 줄 사유 — 어떤 인용이 OK/문제인지"
}}

판정만 JSON으로."""

    try:
        response_text = call_claude(prompt, timeout=60)
        m = re.search(r"\{[^{}]*\}", response_text, re.DOTALL)
        if not m:
            return {
                "check_type": "hallucination",
                "result": "needs_review",
                "confidence": 0.5,
                "reasoning": f"Claude 응답 JSON 파싱 실패",
            }
        data = json.loads(m.group(0))
        return {
            "check_type": "hallucination",
            "result": data.get("result", "needs_review"),
            "confidence": float(data.get("confidence", 0.7)),
            "reasoning": data.get("reasoning", "")[:500],
        }
    except Exception as e:
        return {
            "check_type": "hallucination",
            "result": "needs_review",
            "confidence": 0.5,
            "reasoning": f"검증 에러 → 사람 검토 권장: {str(e)[:200]}",
        }


# ─────────────────────────────────────────────
# 3. 법적 (외부 발굴 = 검토 권장)
# ─────────────────────────────────────────────
def check_legal(lead_source: str) -> dict:
    if lead_source in {"tavily", "hunter"}:
        return {
            "check_type": "legal",
            "result": "needs_review",
            "confidence": 0.7,
            "reasoning": f"외부 발굴 리드 ({lead_source}) — GDPR·KISA·CAN-SPAM 등 동의 확인 위해 사람 검토 권장",
        }
    if lead_source in {"exhibition", "webform", "email", "pipedrive"}:
        return {
            "check_type": "legal",
            "result": "passed",
            "confidence": 1.0,
            "reasoning": f"인입 출처 ({lead_source}) — 묵시적 동의 있음",
        }
    return {
        "check_type": "legal",
        "result": "needs_review",
        "confidence": 0.6,
        "reasoning": f"출처 미상 ({lead_source}) — 검토 권장",
    }


# ─────────────────────────────────────────────
# 4. 스팸 패턴
# ─────────────────────────────────────────────
SPAM_KEYWORDS_KO = ["100% 보장", "당첨", "공짜", "긴급", "지금 즉시", "한정", "재고 소진"]
SPAM_KEYWORDS_EN = ["100% guaranteed", "winner", "free!", "urgent!!!", "act now",
                    "limited time", "click here now", "amazing offer"]


def check_spam(subject: str, body: str) -> dict:
    text = f"{subject}\n{body}"
    lower = text.lower()
    triggered = []

    for kw in SPAM_KEYWORDS_KO + SPAM_KEYWORDS_EN:
        if kw.lower() in lower:
            triggered.append(kw)

    # 과도한 대문자 (영문 본문에 대문자 비율 50% ↑)
    eng_text = re.sub(r"[^A-Za-z]", "", body)
    if eng_text:
        upper_ratio = sum(1 for c in eng_text if c.isupper()) / len(eng_text)
        if upper_ratio > 0.5:
            triggered.append(f"대문자 비율 {upper_ratio:.0%}")

    # 링크 과다 (>5개)
    link_count = len(re.findall(r"https?://", body))
    if link_count > 5:
        triggered.append(f"링크 {link_count}개")

    if triggered:
        return {
            "check_type": "spam",
            "result": "needs_review" if len(triggered) <= 2 else "blocked",
            "confidence": 0.8,
            "reasoning": f"스팸 패턴 감지: {', '.join(triggered)}",
        }
    return {
        "check_type": "spam",
        "result": "passed",
        "confidence": 1.0,
        "reasoning": "스팸 패턴 없음",
    }


# ─────────────────────────────────────────────
# 5. 도메인 안전망
# ─────────────────────────────────────────────
def check_domain_safety(to_email: str) -> dict:
    if "@" not in to_email:
        return {
            "check_type": "domain_safety",
            "result": "blocked",
            "confidence": 1.0,
            "reasoning": "이메일 형식 오류",
        }
    if "willogtest-" in to_email.split("@", 1)[1]:
        return {
            "check_type": "domain_safety",
            "result": "passed",
            "confidence": 1.0,
            "reasoning": "willogtest- 안전 도메인 (외부 발송 위험 0)",
        }
    return {
        "check_type": "domain_safety",
        "result": "blocked",
        "confidence": 1.0,
        "reasoning": f"⚠️ willogtest- 안전 도메인 아님 ({to_email}) — 실제 발송 위험. 차단.",
    }


# ─────────────────────────────────────────────
# 메인 — 메일 1건 종합 검증
# ─────────────────────────────────────────────
def guard_email(
    email_id: str | None,
    to_email: str,
    subject: str,
    body: str,
    lead_source: str,
    record: bool = True,
) -> dict:
    """
    메일 1건의 모든 검증 실행 + guardian_logs 기록.
    최악 결과 1개 = 전체 결과 (blocked > needs_review > passed).
    """
    checks = [
        check_unsubscribe(to_email),
        check_legal(lead_source),
        check_spam(subject, body),
        check_domain_safety(to_email),
        check_hallucination(subject, body),  # 가장 무거움 (Claude 호출) — 마지막
    ]

    # 종합 결정
    priority = {"blocked": 0, "needs_review": 1, "passed": 2}
    worst = min(checks, key=lambda c: priority[c["result"]])

    print(f"\n🛡️ 가디언 검증 — {to_email}")
    for c in checks:
        emoji = {"passed": "✅", "needs_review": "⚠️", "blocked": "🚫"}[c["result"]]
        print(f"  {emoji} {c['check_type']:14s} {c['result']:14s} (신뢰도 {c['confidence']:.2f}) — {c['reasoning'][:80]}")

    overall_emoji = {"passed": "✅ 통과", "needs_review": "⚠️ 검토 필요", "blocked": "🚫 차단"}[worst["result"]]
    print(f"\n  ═══ 종합 결과: {overall_emoji} ═══")

    # 기록
    if record:
        for c in checks:
            supabase.table("guardian_logs").insert({
                "target_type": "email",
                "target_id": email_id,
                "check_type": c["check_type"],
                "result": c["result"],
                "confidence": c["confidence"],
                "reasoning": c["reasoning"],
                "metadata": {"to_email": to_email, "subject": subject[:200]},
            }).execute()

    return {
        "overall": worst["result"],
        "checks": checks,
    }


# ─────────────────────────────────────────────
# 분류 결과 검증 (Classifier 출력 안전망)
# ─────────────────────────────────────────────
def guard_classification(lead_id: str, classification: dict, record: bool = True) -> dict:
    """분류 결과 신뢰도 검증 + guardian_logs 기록.

    룰:
    - confidence ≥ 0.8 → passed
    - 0.5 ≤ confidence < 0.8 → needs_review (영업·마케팅이 한 번 더 검토)
    - confidence < 0.5 → blocked (분류 정확도 매우 낮음 — 수동 분류 권장)
    - 필수 필드 누락 (stakeholder·product_group·service) → needs_review
    """
    conf = classification.get("confidence", 0.0)
    missing = [
        k for k in ("stakeholder", "product_group", "service")
        if not classification.get(k) or classification.get(k) == "기타"
    ]

    if conf < 0.5:
        result, reasoning = "blocked", f"분류 신뢰도 매우 낮음 (conf={conf:.2f}) — 수동 분류 권장"
    elif conf < 0.8 or missing:
        result = "needs_review"
        reasoning = (
            f"분류 신뢰도 보통 (conf={conf:.2f})"
            + (f", 누락·기타 필드: {missing}" if missing else "")
        )
    else:
        result, reasoning = "passed", f"분류 신뢰도 ↑ (conf={conf:.2f})"

    check = {
        "check_type": "classification_confidence",
        "result": result,
        "confidence": conf,
        "reasoning": reasoning,
    }

    if record:
        supabase.table("guardian_logs").insert({
            "target_type": "classification",
            "target_id": lead_id,
            "check_type": "classification_confidence",
            "result": result,
            "confidence": conf,
            "reasoning": reasoning,
            "metadata": {
                "stakeholder": classification.get("stakeholder"),
                "product_group": classification.get("product_group"),
                "service": classification.get("service"),
                "needs": classification.get("needs"),
            },
        }).execute()

    return check


# ─────────────────────────────────────────────
# 라우팅 결과 검증 (Router 출력 안전망)
# ─────────────────────────────────────────────
def guard_routing(lead_id: str, stage: str, team_id: str | None, reasoning_in: str = "", record: bool = True) -> dict:
    """라우팅 결과 검증 + guardian_logs 기록.

    룰:
    - SAL+ 단계인데 영업 팀 배정 → passed
    - SAL+ 인데 sales_unassigned → needs_review (수동 배정 권장)
    - lead·MQL 단계인데 marketing 배정 → passed (정상)
    - lead·MQL 인데 영업 팀 배정 → blocked (원칙 위반)
    - 단계 없음 or 팀 없음 → needs_review
    """
    sales_assignable = stage in ("SAL", "SQL", "customer")
    is_marketing = team_id == "marketing"
    is_unassigned = team_id in (None, "sales_unassigned")

    if sales_assignable and team_id and team_id not in ("marketing", "sales_unassigned"):
        result, reasoning = "passed", f"SAL+ 단계 + 영업 팀 배정 — 정상 (team={team_id})"
    elif sales_assignable and is_unassigned:
        result, reasoning = "needs_review", f"SAL+ 단계인데 미배정 (team={team_id}) — 수동 배정 권장"
    elif not sales_assignable and (is_marketing or team_id is None):
        # lead·MQL·potential → 마케팅 너처링 (team=None or marketing 둘 다 정상)
        result, reasoning = "passed", f"{stage} 단계 → 마케팅 너처링 (영업 미배정 정상)"
    elif not sales_assignable and team_id and team_id != "marketing":
        result, reasoning = "blocked", f"⚠️ {stage} 단계인데 영업 팀 배정 ({team_id}) — 원칙 위반"
    else:
        result, reasoning = "needs_review", f"단계·팀 분기 모호 (stage={stage}, team={team_id})"

    check = {
        "check_type": "routing_consistency",
        "result": result,
        "confidence": 1.0 if result == "passed" else 0.7,
        "reasoning": (reasoning_in + " | " + reasoning) if reasoning_in else reasoning,
    }

    if record:
        supabase.table("guardian_logs").insert({
            "target_type": "routing",
            "target_id": lead_id,
            "check_type": "routing_consistency",
            "result": result,
            "confidence": check["confidence"],
            "reasoning": check["reasoning"],
            "metadata": {"stage": stage, "team_id": team_id},
        }).execute()

    return check


# ─────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────
def guard_recent_email():
    """가장 최근 email_sent_log 1건 검증"""
    res = supabase.table("email_sent_log").select("*").order(
        "sent_at", desc=True
    ).limit(1).execute()

    if not res.data:
        print("❌ 발송 로그 없음")
        return

    email = res.data[0]
    # lead source 가져오기
    lead_res = supabase.table("leads").select("source, persons(email)").eq(
        "id", email["lead_id"]
    ).execute()
    lead_source = lead_res.data[0]["source"] if lead_res.data else "unknown"

    print(f"📨 최근 메일 검증 시작")
    print(f"   To: {email['to_email']}")
    print(f"   Subject: {email['subject'][:80]}")

    guard_email(
        email_id=email["id"],
        to_email=email["to_email"],
        subject=email["subject"],
        body=email["body"],
        lead_source=lead_source,
    )


def guard_recent_classification(limit: int = 10):
    """최근 분류된 리드 N건 검증"""
    res = supabase.table("leads").select(
        "id, metadata, organizations(name)"
    ).order("updated_at", desc=True).limit(limit).execute()

    print(f"🔍 최근 {limit}건 분류 검증\n")
    for lead in res.data or []:
        cls = (lead.get("metadata") or {}).get("classification") or {}
        if not cls:
            continue
        org_name = (lead.get("organizations") or {}).get("name", "?")
        result = guard_classification(lead["id"], cls)
        emoji = {"passed": "✅", "needs_review": "⚠️", "blocked": "🚫"}[result["result"]]
        print(f"  {emoji} {org_name[:30]:30s} {result['result']:14s} — {result['reasoning'][:80]}")


def guard_recent_routing(limit: int = 10):
    """최근 라우팅된 리드 N건 검증"""
    res = supabase.table("leads").select(
        "id, stage, assigned_team_id, organizations(name)"
    ).order("assigned_at", desc=True).limit(limit).execute()

    print(f"🔍 최근 {limit}건 라우팅 검증\n")
    for lead in res.data or []:
        org_name = (lead.get("organizations") or {}).get("name", "?")
        result = guard_routing(lead["id"], lead.get("stage"), lead.get("assigned_team_id"))
        emoji = {"passed": "✅", "needs_review": "⚠️", "blocked": "🚫"}[result["result"]]
        print(f"  {emoji} {org_name[:30]:30s} {result['result']:14s} — {result['reasoning'][:80]}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "--recent":
            guard_recent_email()
        elif sys.argv[1] == "--classification":
            guard_recent_classification(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
        elif sys.argv[1] == "--routing":
            guard_recent_routing(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
        else:
            print(f"알 수 없는 옵션: {sys.argv[1]}")
    else:
        print("사용법:")
        print("  python -m src.agents.guardian --recent             # 최근 발송 메일 검증")
        print("  python -m src.agents.guardian --classification 10  # 최근 N건 분류 검증")
        print("  python -m src.agents.guardian --routing 10         # 최근 N건 라우팅 검증")
        print("  또는 다른 모듈에서 guard_email/classification/routing() 직접 호출")
