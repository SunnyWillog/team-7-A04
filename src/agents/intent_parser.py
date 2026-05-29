"""
의도 파악 에이전트 (Intent Parser) — Claude Haiku
- 입력: 자연어 쿼리 ("한국 바이오 대기업 50개 / Japan logistics companies")
- 출력: 구조화 파라미터 (industry·country·size·count·stakeholder·service 등)
- 호출: 대시보드 비정기 수집 → 쿼리 생성 → 수집 → 정제 흐름의 첫 단계
"""
from __future__ import annotations

import os
import re
import json
from dotenv import load_dotenv

from src.agents.claude_helper import call_claude

load_dotenv()


# ─────────────────────────────────────────────
# 룰 기반 파라미터 추출 (Claude 호출 전 보조)
# ─────────────────────────────────────────────
COUNTRY_KEYWORDS = {
    "KR": ["한국", "korea", "korean", "국내", "kr"],
    "JP": ["일본", "japan", "japanese", "jp"],
    "US": ["미국", "usa", "us", "america", "american"],
    "SG": ["싱가포르", "싱가폴", "singapore", "sg"],
    "CN": ["중국", "china", "chinese", "cn"],
    "VN": ["베트남", "vietnam", "vn"],
    "DE": ["독일", "germany", "german", "de"],
}

INDUSTRY_KEYWORDS = {
    "바이오·의약품": ["바이오", "의약품", "제약", "pharma", "bio", "biotech", "vaccine", "백신"],
    "코스메틱": ["화장품", "코스메틱", "cosmetic"],
    "식품·식자재": ["식품", "식자재", "냉동", "냉장", "food"],
    "반도체": ["반도체", "semiconductor", "소부장"],
    "자동차 부품": ["자동차", "automotive", "전기차"],
    "화학": ["화학", "chemical", "원료"],
    "제지": ["제지", "paper"],
    "의류": ["의류", "apparel"],
    "소재·부품·장비": ["소재", "부품", "장비", "materials"],
    "물류": ["물류", "logistics", "포워더", "forwarder", "운송"],
}

SIZE_KEYWORDS = {
    "대기업": ["대기업", "large", "enterprise"],
    "중견": ["중견", "midmarket"],
    "SMB": ["smb", "small", "스타트업", "startup"],
}

STAKEHOLDER_KEYWORDS = {
    "화주": ["화주", "shipper", "제조사", "유통사"],
    "포워더": ["포워더", "forwarder", "물류사", "3pl"],
    "선사": ["선사", "shipping line", "해운"],
    "인프라사": ["인프라", "팔레트", "컨테이너사"],
}


def rule_extract(query: str) -> dict:
    """룰 기반 1차 추출 (저비용)"""
    q = query.lower()
    result: dict = {}

    # 국가
    for code, kws in COUNTRY_KEYWORDS.items():
        if any(kw in q for kw in kws):
            result["country"] = code
            break

    # 산업
    for ind, kws in INDUSTRY_KEYWORDS.items():
        if any(kw in q for kw in kws):
            result["industry"] = ind
            break

    # 규모
    for size, kws in SIZE_KEYWORDS.items():
        if any(kw in q for kw in kws):
            result["size"] = size
            break

    # 이해관계자
    for stake, kws in STAKEHOLDER_KEYWORDS.items():
        if any(kw in q for kw in kws):
            result["stakeholder"] = stake
            break

    # 건수 (숫자 + "개" 또는 단순 정수)
    m = re.search(r"(\d+)\s*(?:개|companies|곳)?", query)
    if m:
        try:
            count = int(m.group(1))
            if 1 <= count <= 1000:
                result["count"] = count
        except ValueError:
            pass

    # 콜드체인 키워드
    if any(kw in q for kw in ["콜드체인", "cold chain", "콜드", "온도", "냉동", "냉장"]):
        result["cold_chain"] = True

    return result


# ─────────────────────────────────────────────
# Claude 보강 (룰로 못 잡힌 차원)
# ─────────────────────────────────────────────
def claude_extract(query: str, rule_result: dict) -> dict:
    """Claude로 의도 파악 보강 — 룰 미스 또는 모호 시"""
    prompt = f"""당신은 영업 리드 발굴 쿼리의 의도 파악 전문가입니다.

# 사용자 자연어 쿼리
"{query}"

# 룰 기반 1차 추출 결과
{json.dumps(rule_result, ensure_ascii=False)}

# 보강할 차원 (모르면 null)
- industry: 바이오·의약품 / 코스메틱 / 식품·식자재 / 의류 / 제지 / 귀중품·고가화물 / 소재·부품·장비 / 반도체 / 화학 / 자동차 부품 / 물류 / 기타
- country: KR / JP / US / SG / CN / VN / DE 등 ISO 2자리
- size: 대기업 / 중견 / SMB / null
- count: 1-1000 사이 정수 / null (명시 안 했으면 기본 5)
- stakeholder: 화주 / 포워더 / 선사 / 인프라사 / null
- service: 국제운송 / 차량 관제 / 창고 모니터링 / SI·플랫폼 연계 / 기타 / null
- cold_chain: true / false / null
- intent_summary: 한 줄 요약 (영업 입장)

# 응답 형식 (JSON only)
{{
  "industry": "...",
  "country": "...",
  "size": "...",
  "count": 5,
  "stakeholder": "...",
  "service": "...",
  "cold_chain": true,
  "intent_summary": "..."
}}

JSON만."""

    try:
        response_text = call_claude(prompt, timeout=45)
        m = re.search(r"\{.*\}", response_text, re.DOTALL)
        if not m:
            return rule_result
        data = json.loads(m.group(0))
        # 룰 결과를 우선시 + Claude 보강
        for k, v in data.items():
            if v not in (None, "", "null") and not rule_result.get(k):
                rule_result[k] = v
        return rule_result
    except Exception:
        return rule_result


# ─────────────────────────────────────────────
# 메인 — 의도 파악
# ─────────────────────────────────────────────
def parse_intent(query: str, use_claude: bool = True) -> dict:
    """
    자연어 쿼리 → 구조화 파라미터.
    1) 룰 기반 1차 추출 (빠름)
    2) Claude 보강 (룰 미스 시)

    Returns:
        {
          "industry": "...",
          "country": "...",
          "size": "...",
          "count": 5,
          "stakeholder": "...",
          "service": "...",
          "cold_chain": true,
          "intent_summary": "...",
          "method": "rule_only" or "rule_plus_claude",
          "raw_query": "...",
        }
    """
    rule_result = rule_extract(query)

    # 핵심 차원이 안 잡혔으면 Claude 보강
    needs_claude = (
        use_claude and (
            "industry" not in rule_result
            or "country" not in rule_result
            or len(rule_result) < 3
        )
    )

    if needs_claude:
        result = claude_extract(query, rule_result)
        result["method"] = "rule_plus_claude"
    else:
        result = rule_result
        result["method"] = "rule_only"

    # 기본값 보강
    result.setdefault("count", 5)
    result["raw_query"] = query

    return result


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "한국 바이오 대기업 10개"
    print(f"입력: {q}\n")
    result = parse_intent(q)
    print(json.dumps(result, ensure_ascii=False, indent=2))
