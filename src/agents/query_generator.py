"""
쿼리 생성 에이전트 (Query Generator) — Claude Sonnet
- 입력: 의도 파악 결과 (파라미터)
- 출력: Tavily 검색 쿼리 N개 (다양화)
- 효과: 한 쿼리 ≠ 충분. 5-10개로 결과 폭 ↑.
"""
from __future__ import annotations

import json
import re

from src.agents.claude_helper import call_claude


def generate_queries(intent: dict, n: int = 5) -> dict:
    """
    파라미터 → Tavily 쿼리 N개 자동 변형.

    Args:
        intent: 의도 파악 결과
        n: 생성할 쿼리 수 (3-10)

    Returns:
        {
          "queries": ["쿼리1", "쿼리2", ...],
          "primary": "주 쿼리 (가장 정확한)",
          "method": "rule_plus_claude" or "claude_only",
          "reasoning": "..."
        }
    """
    n = max(3, min(n, 10))

    industry = intent.get("industry", "")
    country = intent.get("country", "")
    size = intent.get("size", "")
    stakeholder = intent.get("stakeholder", "")
    service = intent.get("service", "")
    cold_chain = intent.get("cold_chain")
    summary = intent.get("intent_summary") or intent.get("raw_query", "")

    # 룰 기반 1차 변형 (Claude 호출 전 보조)
    rule_queries = _rule_generate(intent)

    prompt = f"""당신은 B2B 영업 리드 발굴을 위한 Tavily 검색 쿼리 생성 전문가입니다.
영업팀이 자연어로 원하는 리드 풀을 입력하면, 당신은 Tavily가 좋은 결과를 줄 수 있는 다양한 검색 쿼리 {n}개를 생성합니다.

# 의도 파악 결과 (파라미터)
- 산업: {industry or '(미지정)'}
- 국가: {country or '(미지정)'}
- 규모: {size or '(미지정)'}
- 이해관계자: {stakeholder or '(미지정)'}
- 서비스 영역: {service or '(미지정)'}
- 콜드체인 여부: {cold_chain if cold_chain is not None else '(미지정)'}
- 의도 요약: {summary}

# 쿼리 생성 규칙
- 영어 우선 (Tavily는 영문 결과 더 풍부)
- 다양화: 같은 의도를 다른 키워드 조합으로 (industry + region / industry + service / industry + certification 등)
- 인증·기준 키워드 활용 가능 (KGMP·GDP·FDA·CEIV Pharma·KISA 등)
- 시장 리포트·뉴스 매체 검색 회피 (회사 자체 발견 목적)
- 회사 이름이 아닌 일반 검색 (회사명 직접 검색은 사용자 의도 X)

# 응답 형식 (JSON only)
{{
  "queries": [
    "Korea bio pharmaceutical cold chain shippers",
    "한국 바이오 의약품 화주 대기업",
    "Korean biotech KGMP compliance enterprises",
    ...
  ],
  "primary": "Korea bio pharmaceutical cold chain shippers",
  "reasoning": "왜 이 쿼리 조합이 좋은지 한 줄"
}}

총 {n}개 쿼리. JSON만."""

    try:
        response_text = call_claude(prompt, timeout=45)
        m = re.search(r"\{.*\}", response_text, re.DOTALL)
        if not m:
            return {
                "queries": rule_queries,
                "primary": rule_queries[0] if rule_queries else "",
                "method": "rule_only",
                "reasoning": "Claude 응답 파싱 실패 — 룰 기반 쿼리 사용",
            }
        data = json.loads(m.group(0))
        queries = data.get("queries", [])
        if not queries:
            queries = rule_queries
        return {
            "queries": queries[:n],
            "primary": data.get("primary") or (queries[0] if queries else ""),
            "method": "rule_plus_claude",
            "reasoning": data.get("reasoning", ""),
        }
    except Exception as e:
        return {
            "queries": rule_queries,
            "primary": rule_queries[0] if rule_queries else "",
            "method": "rule_fallback",
            "reasoning": f"Claude 호출 실패 → 룰 기반: {str(e)[:100]}",
        }


def _rule_generate(intent: dict) -> list[str]:
    """룰 기반 쿼리 생성 (Claude 호출 안 될 때 fallback)"""
    industry = intent.get("industry", "")
    country = intent.get("country", "")
    size = intent.get("size", "")
    stakeholder = intent.get("stakeholder", "")
    cold_chain = intent.get("cold_chain", False)

    # 국가 영어 매핑
    country_en = {
        "KR": "Korea Korean",
        "JP": "Japan Japanese",
        "US": "United States America",
        "SG": "Singapore",
        "CN": "China Chinese",
        "VN": "Vietnam",
        "DE": "Germany German",
    }.get(country, country or "")

    industry_en = {
        "바이오·의약품": "bio pharmaceutical",
        "코스메틱": "cosmetic",
        "식품·식자재": "food",
        "반도체": "semiconductor",
        "자동차 부품": "automotive parts",
        "화학": "chemical",
        "제지": "paper",
        "의류": "apparel",
        "소재·부품·장비": "materials parts equipment",
        "물류": "logistics forwarder",
    }.get(industry, industry or "")

    stakeholder_en = {
        "화주": "shipper manufacturer",
        "포워더": "forwarder 3PL",
        "선사": "shipping line carrier",
        "인프라사": "infrastructure",
    }.get(stakeholder, "")

    chain = "cold chain" if cold_chain else ""

    base = " ".join(filter(None, [country_en, industry_en, stakeholder_en, chain])).strip()
    if not base:
        base = intent.get("raw_query", "logistics companies")

    return [
        base,
        f"{base} companies enterprise",
        f"{base} certification compliance",
        f"{base} {size}" if size else f"{base} large",
        f"{country_en} {industry_en} export import" if country_en and industry_en else f"{base} export",
    ]


if __name__ == "__main__":
    import sys
    sample_intent = {
        "industry": "바이오·의약품",
        "country": "KR",
        "size": "대기업",
        "stakeholder": "화주",
        "cold_chain": True,
        "count": 5,
        "raw_query": " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "한국 바이오 대기업",
    }
    result = generate_queries(sample_intent, n=5)
    print(json.dumps(result, ensure_ascii=False, indent=2))
