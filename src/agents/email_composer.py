"""
메일 작성 에이전트
- 리드 정보 + 템플릿 + 콘텐츠 → 콜드메일 작성
- Claude Code Headless 호출
- 결과 → email_sent_log (드래프트)
"""
import os
import json
from dotenv import load_dotenv
from supabase import create_client
from src.agents.claude_helper import call_claude

load_dotenv()

supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


def get_lead_context(lead_id: str) -> dict:
    """리드 + 회사 + 담당자 정보 조회"""
    res = supabase.table("leads").select(
        "*, persons(*), organizations(*)"
    ).eq("id", lead_id).single().execute()
    return res.data


def get_relevant_content(industry: str = None, language: str = "ko", limit: int = 5) -> list:
    """
    content_library에서 관련 콘텐츠 조회 (단순 산업·언어 매칭)
    - 신규 기능·트렌드·case study·회사 소개 골고루
    """
    res = supabase.table("content_library").select("*").eq("is_active", True).execute()
    all_contents = res.data

    # 산업·언어 필터링
    filtered = []
    for c in all_contents:
        industries = c.get("industries", []) or []
        languages = c.get("languages", []) or ["ko"]
        # 산업 = '전체' 또는 일치
        industry_match = (industry is None or "전체" in industries or
                          industry in industries or
                          any(i in industry for i in industries))
        lang_match = language in languages
        if industry_match and lang_match:
            filtered.append(c)

    # 타입별 골고루 (각 타입 최대 2건)
    by_type = {}
    for c in filtered:
        t = c["type"]
        by_type.setdefault(t, []).append(c)

    selected = []
    for t, items in by_type.items():
        selected.extend(items[:2])  # 타입당 최대 2건

    return selected[:limit]


def get_template(template_type: str, language: str) -> dict:
    """템플릿 + 최신 리비전 조회"""
    res = supabase.table("email_templates").select(
        "*, email_template_revisions(*)"
    ).eq("type", template_type).eq("language", language).eq("status", "active").execute()

    if not res.data:
        return None
    template = res.data[0]
    revisions = template.get("email_template_revisions", [])
    if revisions:
        latest = max(revisions, key=lambda r: r["revision_no"])
        template["latest_revision"] = latest
    return template


def determine_email_type(lead: dict) -> str:
    """
    출처·단계에 따라 메일 타입 자동 결정

    - tavily·hunter (외부 발굴) → cold (처음 보내는 콜드메일)
    - email (CX 들어온 문의) → cx_response (Re: 응대)
    - exhibition·webform·pipedrive·manual:
      - stage SAL·SQL → meeting_proposal (미팅 제안)
      - stage lead·MQL → nurturing (너처링 follow-up)
      - stage potential → cold (예외 처리)
    """
    source = lead.get("source", "")
    stage = lead.get("stage", "")

    if source in ("tavily", "hunter"):
        return "cold"
    if source == "email":
        return "cx_response"
    # exhibition·webform·pipedrive·manual = 이미 접점 있음
    if stage in ("SAL", "SQL"):
        return "meeting_proposal"
    if stage in ("lead", "MQL"):
        return "nurturing"
    return "cold"


def build_prompt(lead: dict, template_type: str = None) -> str:
    """리드 정보 → Claude 프롬프트 생성"""
    person = lead.get("persons", {})
    org = lead.get("organizations", {})
    language = person.get("language", "ko")
    country = org.get("country", "KR")

    # 메일 타입 자동 결정 (지정 안 했을 때)
    if template_type is None:
        template_type = determine_email_type(lead)

    # 타입별 컨텍스트
    type_context = {
        "cold": {
            "label": "콜드메일 (Cold Outreach)",
            "desc": "사전 접점이 없는 신규 회사에 처음 보내는 영업 소개 메일",
            "subject_format": "[회사명] [솔루션] 협업/소개/제안",
            "opening": "안녕하세요. 윌로그 ○○입니다. 처음 인사드립니다.",
            "key_point": "회사·산업 컨텍스트 인용 + 윌로그 가치 제안 + 짧은 CTA",
        },
        "nurturing": {
            "label": "너처링 메일 (Nurturing Follow-up)",
            "desc": "박람회·웹폼에서 만난 리드에게 보내는 후속 follow-up (이미 접점 있음)",
            "subject_format": "[회사명] 콜드체인 사례 — [N차 follow-up 또는 자료 공유]",
            "opening": "MAT 2026 부스에서 뵀던 ○○ 매니저님, 다시 인사드립니다.",
            "key_point": "이미 알고 있다는 친숙함 + case study·자료 공유 + 가벼운 다음 액션",
        },
        "meeting_proposal": {
            "label": "미팅 제안 메일 (Meeting Proposal)",
            "desc": "관심을 확인한 리드 (SAL/SQL)에게 보내는 미팅 제안",
            "subject_format": "[회사명] 15분 데모 일정 제안",
            "opening": "○○ 매니저님, 윌로그 ○○입니다.",
            "key_point": "구체 일정 제안 + 미팅 agenda 명시 + 캘린더 링크 또는 후보 날짜 2-3개",
        },
        "cx_response": {
            "label": "CX 응대 메일 (Inbound Response)",
            "desc": "들어온 문의에 대한 답변 메일",
            "subject_format": "Re: [원본 제목] — 윌로그 답변",
            "opening": "○○님, 문의 주셔서 감사합니다.",
            "key_point": "질문에 정확히 답변 + 다음 단계 제안",
        },
    }
    ctx = type_context.get(template_type, type_context["cold"])

    # 한국 vs 영어 분기
    if language == "ko" or country == "KR":
        lang_label = "한국어"
        tone_label = "격식 있는 한국 비즈니스 톤"
        cert_keywords = "KGMP·GDP-K·KOLAS"
    else:
        lang_label = "영어"
        tone_label = "짧고 직설적인 영어 비즈니스 톤 (Hi [name], quick question:)"
        cert_keywords = "FDA·EMA·GDP-EU·IATA"

    # 이해관계자별 가치 제안
    stakeholder = org.get("stakeholder_type", "화주")
    stakeholder_value = {
        "화주": "규제 준수 + 손실 최소화 + 책임 소재 명확화",
        "포워더": "고객 요구 응답 + 경쟁우위",
        "선사": "민감화물·고가 화물 책임 관리",
        "인프라사": "디바이스 편입·시스템 PoC",
    }.get(stakeholder, "콜드체인 모니터링")

    # 최신 컨텐츠 RAG 조회 (신규 기능·트렌드·case study·회사 소개)
    industry = org.get("product_group") or org.get("industry") or "전체"
    relevant_contents = get_relevant_content(industry=industry, language=language, limit=5)

    contents_block = ""
    if relevant_contents:
        contents_block = "\n# 📚 활용 가능한 최신 콘텐츠 (적절히 1-2개 인용 권장)\n"
        for c in relevant_contents:
            contents_block += f"\n## [{c['type']}] {c['title']}\n{c['body']}\n"

    prompt = f"""당신은 윌로그(Willog) 영업담당입니다.
다음 리드에게 보낼 **{ctx['label']} 1통**을 작성해주세요.

# 메일 타입: {ctx['label']}
{ctx['desc']}

# 리드 정보
- 회사: {org.get('name', '')} ({org.get('name_en', '')})
- 산업: {org.get('industry', '')}
- 국가: {country}
- 이해관계자: {stakeholder}
- 상품군: {org.get('product_group', '')}
- 서비스 관심: {org.get('service_inquiry_type', '')}
- 담당자: {person.get('name', '')} ({person.get('title', '')})
- 이메일: {person.get('email', '')}
- 점수: {lead.get('score', 0)}점 ({lead.get('stage', '')})
- 출처: {lead.get('source', '')} ({lead.get('source_detail', '')})

# 작성 규칙
- 언어: {lang_label}
- 톤: {tone_label}
- 핵심 키워드: {cert_keywords}
- 가치 제안: {stakeholder_value}
- 길이: 한국어 150-250자 / 영어 80-150 단어
- 메일 하단에 수신거부 안내 포함 (정통망법 50조)

# 이 메일 타입의 핵심 (반드시 반영)
- 제목 형식: {ctx['subject_format']}
- 시작 톤: {ctx['opening']}
- 핵심 포인트: {ctx['key_point']}
{contents_block}
# 📌 콘텐츠 활용 규칙
- 위 콘텐츠에서 **이 회사·산업에 가장 관련 있는 1-2개 인용**
- 일반 문구 X. 구체적인 신규 기능·트렌드·case study·수치 활용
- 예: "위고비 한국 도입 → 콜드체인 수요 ↑", "셀트리온 폐기 0건 사례", "V5C V2 진동 모니터링"

# 출력 형식 (정확히 이 형식)
SUBJECT: <메일 제목>

BODY:
<메일 본문>

---
이 메일은 윌로그(Willog)에서 {org.get('name', '')}에 보내는 영업 정보입니다.
수신거부: https://willog.io/unsubscribe?token=DEMO_TOKEN
"""
    return prompt


def parse_response(response: str) -> dict:
    """Claude 응답에서 subject·body 분리"""
    lines = response.strip().split("\n")
    subject = ""
    body_lines = []
    in_body = False

    for line in lines:
        if line.upper().startswith("SUBJECT:"):
            subject = line.split(":", 1)[1].strip()
        elif line.upper().startswith("BODY:"):
            in_body = True
        elif in_body:
            body_lines.append(line)

    body = "\n".join(body_lines).strip()

    if not subject or not body:
        # 형식 안 맞으면 전체를 body로
        return {"subject": "(제목 없음)", "body": response}

    return {"subject": subject, "body": body}


def compose_email(
    lead_id: str,
    template_type: str = None,
    mode: str = "claude",
    template_id: int = None,
) -> dict:
    """
    리드 1건 → 메일 자동 작성 → DB 저장

    Args:
        lead_id: 리드 ID
        template_type: 메일 타입 (자동 결정 기본)
        mode: "claude" (default — Claude 자유 생성 + 변수 치환)
              "template" (템플릿 body 그대로 변수 치환, Claude 호출 X)
        template_id: mode="template" 시 사용할 템플릿 ID (None이면 type별 자동)

    Returns:
        {"subject", "body", "sent_log_id", "type", "mode"}
    """
    # 1. 리드 컨텍스트 조회
    lead = get_lead_context(lead_id)
    if not lead:
        raise ValueError(f"리드 없음: {lead_id}")

    person = lead.get("persons", {})
    org = lead.get("organizations", {})

    # 메일 타입 자동 결정
    if template_type is None:
        template_type = determine_email_type(lead)

    type_label = {
        "cold": "콜드메일",
        "nurturing": "너처링",
        "meeting_proposal": "미팅 제안",
        "cx_response": "CX 응대",
    }.get(template_type, template_type)

    print(f"📧 메일 작성 중: {org.get('name')} - {person.get('name')}")
    print(f"📨 타입: {type_label} (출처: {lead.get('source')}, 단계: {lead.get('stage')})")
    print(f"🎛 모드: {mode}")

    # ─────────────────────────────────────────────
    # mode == "template": 템플릿 그대로 + 변수만 치환 (Claude 호출 X)
    # ─────────────────────────────────────────────
    if mode == "template":
        from src.agents.template_renderer import build_variables, render, html_to_plain

        # 템플릿 결정 — template_id 우선, 없으면 type+lang 자동
        if template_id:
            tmpl_q = supabase.table("email_templates").select("*").eq("id", template_id).execute()
        else:
            tmpl_q = supabase.table("email_templates").select("*").eq(
                "type", template_type
            ).eq("language", person.get("language", "ko")).eq("status", "active").execute()

        if not tmpl_q.data:
            raise ValueError(f"템플릿 없음 (type={template_type}, id={template_id})")
        tmpl = tmpl_q.data[0]

        # 현재 revision
        rev_q = supabase.table("email_template_revisions").select("*").eq(
            "template_id", tmpl["id"]
        ).eq("revision_no", tmpl["current_revision"]).execute()
        if not rev_q.data:
            raise ValueError(f"리비전 없음 (template {tmpl['id']} v{tmpl['current_revision']})")
        rev = rev_q.data[0]

        # 변수 치환
        contents = get_relevant_content(
            org.get("industry"), person.get("language", "ko"), limit=5
        )
        variables = build_variables(lead, contents)
        subject_rendered = render(rev["subject"], variables)
        body_rendered = render(rev["body"], variables)
        is_html = (rev.get("metadata") or {}).get("body_format") == "html"
        plain_version = html_to_plain(body_rendered) if is_html else body_rendered

        cited_tmpl_contents = [
            {"id": c.get("id"), "type": c.get("type"), "title": c.get("title")}
            for c in (contents or [])
        ]

        sent_log = {
            "lead_id": lead_id,
            "template_id": tmpl["id"],
            "revision_no": tmpl["current_revision"],
            "to_email": person.get("email"),
            "subject": subject_rendered,
            "body": body_rendered,
            "status": "draft",
            "sender_id": "template_direct",
            "metadata": {
                "mode": "template",
                "language": person.get("language", "ko"),
                "country": org.get("country"),
                "body_format": "html" if is_html else "plain",
                "plain_version": plain_version if is_html else None,
                "variables_used": list(variables.keys()),
                "cited_contents": cited_tmpl_contents,
            },
        }
        res = supabase.table("email_sent_log").insert(sent_log).execute()

        print(f"✅ 템플릿 직접 발송 드래프트 저장: {res.data[0]['id']}")
        print(f"\n제목: {subject_rendered}")
        print(f"\n본문:\n{body_rendered[:300]}{'...' if len(body_rendered) > 300 else ''}")

        return {
            "subject": subject_rendered,
            "body": body_rendered,
            "sent_log_id": res.data[0]["id"],
            "type": template_type,
            "mode": "template",
        }

    # ─────────────────────────────────────────────
    # mode == "claude" (default): Claude 자유 생성 + 변수 치환
    # ─────────────────────────────────────────────

    # 2. 프롬프트 생성 (타입 명시)
    prompt = build_prompt(lead, template_type=template_type)

    # 3. Claude 호출
    print(f"🤖 Claude Code 호출...")
    response = call_claude(prompt, timeout=120)

    # 4. 응답 파싱
    parsed = parse_response(response)

    # 4-1. 변수 치환 ({회사명}·{담당자} 등 → 실제 값) + 인용 콘텐츠 추적
    cited_contents: list = []
    try:
        from src.agents.template_renderer import build_variables, render, html_to_plain
        contents_for_vars = get_relevant_content(
            org.get("industry"), person.get("language", "ko"), limit=5
        )
        variables = build_variables(lead, contents_for_vars)
        parsed["subject"] = render(parsed["subject"], variables)
        parsed["body"] = render(parsed["body"], variables)

        # 인용된 콘텐츠 추적 (RAG 활용 메트릭)
        cited_contents = [
            {"id": c.get("id"), "type": c.get("type"), "title": c.get("title")}
            for c in (contents_for_vars or [])
        ]

        # HTML 본문이면 plain text도 생성
        is_html_body = bool(
            "<table" in parsed["body"].lower() or "<div" in parsed["body"].lower() or "<html" in parsed["body"].lower()
        )
        plain_version = html_to_plain(parsed["body"]) if is_html_body else parsed["body"]
    except Exception as e:
        print(f"⚠️ 변수 치환 실패 (그대로 사용): {e}")
        is_html_body = False
        plain_version = parsed["body"]

    # 5. DB 저장 (email_sent_log = 드래프트)
    template = get_template(template_type, person.get("language", "ko"))
    template_id = template["id"] if template else None
    revision_no = template["current_revision"] if template else 1

    sent_log = {
        "lead_id": lead_id,
        "template_id": template_id,
        "revision_no": revision_no,
        "to_email": person.get("email"),
        "subject": parsed["subject"],
        "body": parsed["body"],
        "status": "draft",
        "sender_id": "ai_composer",
        "metadata": {
            "mode": "claude",
            "language": person.get("language", "ko"),
            "country": org.get("country"),
            "stakeholder": org.get("stakeholder_type"),
            "body_format": "html" if is_html_body else "plain",
            "plain_version": plain_version if is_html_body else None,
            "cited_contents": cited_contents,
        },
    }

    res = supabase.table("email_sent_log").insert(sent_log).execute()

    print(f"✅ 드래프트 저장: {res.data[0]['id']}")
    print(f"\n제목: {parsed['subject']}")
    print(f"\n본문:\n{parsed['body']}")

    return {
        "subject": parsed["subject"],
        "body": parsed["body"],
        "sent_log_id": res.data[0]["id"],
    }


if __name__ == "__main__":
    # 테스트: SQL 단계 첫 리드 1건
    res = supabase.table("leads").select("id").eq("stage", "SQL").limit(1).execute()
    if res.data:
        lead_id = res.data[0]["id"]
        compose_email(lead_id)
    else:
        print("SQL 리드 없음")
