"""
템플릿 변수 치환 (Template Renderer)
- {변수} → 리드 정보 자동 치환
- HTML → plain text 변환 (multipart/alternative 호환)

변수 사전:
- {회사명}·{회사명_en}·{도메인}
- {담당자}·{담당자_이름}·{직책}·{부서}
- {산업}·{국가}·{이해관계자}·{서비스}·{상품군}
- {신규기능}·{사례}·{트렌드}·{서비스} — RAG 인용에서 동적 추출
- {발신자}·{회신_시각}·{unsubscribe_url}
- {호 / 발행월}·{현재 점수}·{단계}
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

try:
    import html2text
    _h2t = html2text.HTML2Text()
    _h2t.body_width = 0  # wrap 끄기
    _h2t.ignore_images = False
    _h2t.protect_links = True
except ImportError:
    _h2t = None


def build_variables(lead: dict, contents: list[dict] | None = None) -> dict:
    """리드 정보 → 변수 사전"""
    org = lead.get("organizations") or {}
    person = lead.get("persons") or {}
    meta = lead.get("metadata") or {}
    classification = meta.get("classification") or {}

    # RAG 콘텐츠에서 인용할 변수 추출
    case_titles = [c["title"] for c in (contents or []) if c.get("type") == "case_study"][:2]
    trend_titles = [c["title"] for c in (contents or []) if c.get("type") == "trend"][:2]
    feature_titles = [c["title"] for c in (contents or []) if c.get("type") == "new_feature"][:2]

    now = datetime.now(timezone.utc)
    return {
        # 회사
        "{회사명}": org.get("name") or "{회사명}",
        "{회사명_en}": org.get("name_en") or org.get("name") or "",
        "{도메인}": org.get("domain", ""),
        # 담당자
        "{담당자}": person.get("name", "") or "고객",
        "{담당자_이름}": person.get("name", "") or "고객",
        "{직책}": person.get("title", "") or "담당자",
        "{부서}": person.get("department", "") or "",
        # 분류
        "{산업}": classification.get("product_group") or org.get("industry") or "",
        "{상품군}": classification.get("product_group") or org.get("product_group") or "",
        "{국가}": org.get("country", ""),
        "{이해관계자}": classification.get("stakeholder") or org.get("stakeholder_type") or "",
        "{서비스}": classification.get("service") or org.get("service_inquiry_type") or "",
        # 콘텐츠 인용
        "{사례}": " / ".join(case_titles) if case_titles else "동종업계 사례",
        "{트렌드}": " / ".join(trend_titles) if trend_titles else "시장 동향",
        "{신규기능}": " / ".join(feature_titles) if feature_titles else "주요 기능",
        # 메타
        "{발신자}": "윌로그 영업팀",
        "{회신_시각}": now.strftime("%Y-%m-%d"),
        "{unsubscribe_url}": f"https://willog.io/unsubscribe?token=DEMO_{lead.get('id', '')[:8]}",
        # 영업
        "{현재_점수}": str(lead.get("score", "")),
        "{단계}": lead.get("stage", ""),
        # 호 (뉴스레터용)
        "{호 / 발행월}": f"vol.{now.month} / {now.strftime('%Y.%m')}",
    }


def render(template_text: str, variables: dict) -> str:
    """{변수} 치환. 매칭 안 되면 그대로 둠 (디버깅 가능)."""
    if not template_text:
        return ""
    rendered = template_text
    for var, value in variables.items():
        rendered = rendered.replace(var, str(value) if value is not None else "")
    return rendered


def html_to_plain(html: str) -> str:
    """HTML → plain text (수신 메일 클라이언트 호환용)"""
    if not html:
        return ""
    if _h2t:
        return _h2t.handle(html).strip()
    # fallback: 단순 태그 제거
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def render_with_preview(template_text: str, lead: dict, contents: list[dict] | None = None) -> dict:
    """
    템플릿 렌더링 + plain text 변환.

    Returns:
        {
          "rendered_html": "...",     # 변수 치환된 본문
          "rendered_plain": "...",    # plain text (multipart용)
          "is_html": True/False,
          "variables_used": ["{회사명}", "{담당자}", ...],
          "variables_missing": [],
        }
    """
    variables = build_variables(lead, contents)
    rendered = render(template_text, variables)

    # 본문이 HTML인지 판단
    is_html = bool(re.search(r"<(table|div|p|html|body|h\d)\b", rendered, re.IGNORECASE))

    plain_text = html_to_plain(rendered) if is_html else rendered

    # 사용된·누락된 변수
    all_vars_in_template = set(re.findall(r"\{[가-힣A-Za-z_/\s]+\}", template_text))
    matched_vars = [v for v in all_vars_in_template if v in variables]
    unmatched_vars = list(all_vars_in_template - set(matched_vars))

    return {
        "rendered_html": rendered if is_html else None,
        "rendered_plain": plain_text,
        "is_html": is_html,
        "variables_used": matched_vars,
        "variables_missing": unmatched_vars,
    }


if __name__ == "__main__":
    sample_lead = {
        "id": "abc12345-...",
        "score": 90,
        "stage": "SQL",
        "organizations": {"name": "셀트리온", "industry": "바이오·의약품", "country": "KR"},
        "persons": {"name": "김철수", "title": "물류팀장"},
        "metadata": {
            "classification": {
                "stakeholder": "화주",
                "product_group": "바이오·의약품",
                "service": "국제운송",
            }
        },
    }
    sample_contents = [
        {"type": "case_study", "title": "셀트리온 폐기 0건"},
        {"type": "trend", "title": "위고비 한국 도입"},
        {"type": "new_feature", "title": "V5C V2 진동 모니터링"},
    ]
    template = "{담당자}님, 안녕하세요. {회사명}의 {산업} 운영에 도움될 자료입니다. {사례} 사례 / {트렌드} / {신규기능}."
    result = render_with_preview(template, sample_lead, sample_contents)
    print("=== Rendered ===")
    print(result["rendered_plain"])
    print("\n=== Variables used ===", result["variables_used"])
    print("=== Missing ===", result["variables_missing"])
