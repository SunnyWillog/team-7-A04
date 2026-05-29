"""
분류 에이전트 (Classifier)
- 리드 4차원 자동 분류:
  1. 이해관계자 (stakeholder): 화주·포워더·선사·인프라사·기타
  2. 상품군 (product_group): 바이오·의약품·식품·소재·부품·장비·반도체·화학·자동차·제지·의류·귀중품·기타
  3. 니즈 (needs): 온도·습도·충격·위치 (다중)
  4. 서비스 (service): 국제운송·차량 관제·창고·SI·기타

- 룰 + Claude hybrid:
  - 자료의 명확한 정보 → 룰
  - 애매하면 Claude (회사명·메모·관심 제품)

- 결과:
  - leads.metadata.classification = {stakeholder, product_group, needs, service, confidence, reasoning}
  - organizations 보강 (industry·product_group·stakeholder_type)
  - guardian_logs 기록 (분류 신뢰도)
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
# 분류 카테고리 정의
# ─────────────────────────────────────────────
STAKEHOLDER_TYPES = ["화주", "포워더", "선사", "인프라사", "기타"]

PRODUCT_GROUPS = [
    "바이오·의약품", "코스메틱", "식품·식자재", "의류", "제지",
    "귀중품·고가화물", "소재·부품·장비", "반도체", "화학", "자동차 부품",
    "기타",
]

NEED_TYPES = [
    # 화물 모니터링
    "온도", "습도", "충격", "위치", "파손", "발열", "진동", "기울어짐", "낙하",
    # 디바이스 선호
    "실시간", "비실시간", "일회용", "다회용",
    # SW 기능
    "일탈알람", "대시보드", "데이터분석", "고객맞춤",
    # 보험
    "보험",
]

SERVICE_TYPES = ["바이오", "차량 관제", "창고 모니터링", "국제운송", "SI·플랫폼 연계", "기타"]


# ─────────────────────────────────────────────
# 룰 기반 분류 (자료 키워드)
# ─────────────────────────────────────────────
STAKEHOLDER_RULES = [
    (["포워더", "forwarder", "물류사", "운송업체", "물류업"], "포워더"),
    (["선사", "shipping line", "해운"], "선사"),
    (["팔레트", "컨테이너사", "테스트사", "인프라", "pallet"], "인프라사"),
    (["제조", "유통", "수입", "수출", "화주"], "화주"),
]

PRODUCT_RULES = [
    (["반도체", "semiconductor", "소부장", "반도체 약품", "반도체 부재료", "반도체 장비"], "반도체"),
    (["의약품", "제약", "바이오", "백신", "pharma", "bio", "kgmp", "gdp", "kfda"], "바이오·의약품"),
    (["화장품", "코스메틱", "cosmetic", "스킨"], "코스메틱"),
    (["식자재", "식품", "유제품", "food", "냉동", "치킨", "패티", "주류", "건강기능식품"], "식품·식자재"),
    (["자동차", "automotive", "전기차", "배터리", "차량 부품"], "자동차 부품"),
    (["제지", "paper", "종이"], "제지"),
    (["의류", "apparel", "섬유"], "의류"),
    (["고가", "민감화물", "귀중품", "valuables", "코일"], "귀중품·고가화물"),
    (["화학", "chemical", "원료", "케미컬"], "화학"),
    (["부품", "장비", "소재", "장치", "기기"], "소재·부품·장비"),
]

NEED_RULES = {
    # 화물 모니터링
    "온도": ["온도", "냉장", "냉동", "콜드체인", "temperature"],
    "습도": ["습도", "humidity", "moisture"],
    "충격": ["충격", "shock", "impact"],
    "위치": ["위치", "tracking", "트래킹", "추적", "라우팅", "gps", "location"],
    "파손": ["파손", "damage", "손상", "깨짐"],
    "발열": ["발열", "thermal runaway", "온도 상승", "배터리 발열", "폭발"],
    "진동": ["진동", "vibration"],
    "기울어짐": ["기울어짐", "tilt", "기울기"],
    "낙하": ["낙하", "fall", "drop"],
    # 디바이스 선호
    "실시간": ["실시간", "real-time", "real time", "live"],
    "비실시간": ["비실시간", "non-real", "post-trip", "사후"],
    "일회용": ["일회용", "1회용", "disposable", "single-use"],
    "다회용": ["다회용", "reusable", "재사용"],
    # SW 기능
    "일탈알람": ["일탈알람", "이탈 알림", "이탈알람", "deviation alert", "임계치 알림", "알람"],
    "대시보드": ["대시보드", "dashboard", "관제", "모니터링 화면"],
    "데이터분석": ["데이터분석", "data analysis", "분석", "리포트", "report", "bi", "인사이트"],
    "고객맞춤": ["고객맞춤", "맞춤 개발", "customization", "커스텀", "맞춤형"],
    # 보험
    "보험": ["보험", "insurance", "claim", "보상", "손해보험"],
}

SERVICE_RULES = [
    (["국제운송", "해상", "항공", "컨테이너", "수출입", "글로벌 물류", "cross-border"], "국제운송"),
    (["차량", "vehicle", "차량 관제", "타코미터", "fleet"], "차량 관제"),
    (["창고", "warehouse", "보관", "물류센터"], "창고 모니터링"),
    (["si", "erp", "tms", "wms", "플랫폼", "api"], "SI·플랫폼 연계"),
    # "바이오" 서비스 = 국내 바이오 콜드체인 SW (산업 + 국내 매칭은 후처리에서)
    (["바이오 콜드체인", "국내 바이오", "kr pharma"], "바이오"),
]


def rule_classify_stakeholder(text: str) -> tuple[str | None, float]:
    t = text.lower()
    for kws, label in STAKEHOLDER_RULES:
        if any(kw.lower() in t for kw in kws):
            return label, 0.85
    return None, 0.0


def rule_classify_product(text: str) -> tuple[str | None, float]:
    t = text.lower()
    for kws, label in PRODUCT_RULES:
        if any(kw.lower() in t for kw in kws):
            return label, 0.85
    return None, 0.0


def rule_classify_needs(text: str) -> list[str]:
    t = text.lower()
    found = set()
    for need, kws in NEED_RULES.items():
        if any(kw.lower() in t for kw in kws):
            found.add(need)
    return sorted(found)


def rule_classify_service(text: str) -> tuple[str | None, float]:
    t = text.lower()
    for kws, label in SERVICE_RULES:
        if any(kw.lower() in t for kw in kws):
            return label, 0.85
    return None, 0.0


# ─────────────────────────────────────────────
# Claude 분류 (룰로 안 잡힐 때)
# ─────────────────────────────────────────────
def claude_classify(company_name: str, industry: str, memo: str, interest: str) -> dict:
    """Claude LLM으로 4차원 분류 (룰로 안 잡힌 경우)"""
    context = "\n".join(filter(None, [
        f"회사명: {company_name}" if company_name else None,
        f"산업: {industry}" if industry else None,
        f"관심 제품: {interest}" if interest else None,
        f"메모·니즈: {memo[:500]}" if memo else None,
    ]))

    prompt = f"""당신은 콜드체인 영업 리드 분류 전문가입니다.
아래 리드 정보를 4차원으로 분류하세요.

# 리드 정보
{context}

# 분류 차원

## 1. 이해관계자 (1개 선택)
- 화주 (Shipper): 화물 소유자, 제조사·유통사
- 포워더 (Forwarder): 수출입 중개·물류사
- 선사 (Shipping Line): 자체 선박 운항 (예: HMM)
- 인프라사 (Infra): 팔레트·컨테이너·테스트사
- 기타

## 2. 상품군 (1개 선택)
- 바이오·의약품 / 코스메틱 / 식품·식자재 / 의류 / 제지
- 귀중품·고가화물 / 소재·부품·장비 / 반도체 / 화학 / 자동차 부품 / 기타

## 3. 니즈 (다중 선택)
- 온도 / 습도 / 충격 / 위치

## 4. 서비스 (1개 선택) — 윌로그 SW 플랫폼 종류
- 바이오 (국내 바이오·의약품 콜드체인 SW)
- 차량 관제
- 창고 모니터링
- 국제운송 (해외 국가간 배송)
- SI·플랫폼 연계
- 기타

⚠️ 서비스 분류 룰:
- 국내(KR) 바이오·의약품 → "바이오"
- 해외 바이오·의약품 → "국제운송"
- 그 외는 키워드 매칭

# 응답 형식 (JSON only, 다른 텍스트 X)
{{
  "stakeholder": "화주",
  "product_group": "바이오·의약품",
  "needs": ["온도", "위치"],
  "service": "국제운송",
  "confidence": 0.85,
  "reasoning": "회사명·메모로 판단 — 한 줄 사유"
}}

확실하지 않으면 confidence 낮춤. JSON만."""

    try:
        response_text = call_claude(prompt, timeout=60)
        m = re.search(r"\{.*\}", response_text, re.DOTALL)
        if not m:
            return {}
        data = json.loads(m.group(0))
        return data
    except Exception as e:
        return {"error": str(e)[:200]}


# ─────────────────────────────────────────────
# 메인 — 리드 1건 분류
# ─────────────────────────────────────────────
def classify_lead(lead_id: str, verbose: bool = True, record: bool = True) -> dict:
    """리드 1건 4차원 분류 + DB 업데이트 + guardian_logs 기록"""
    res = supabase.table("leads").select(
        "*, persons(*), organizations(*)"
    ).eq("id", lead_id).execute()

    if not res.data:
        return {"error": "lead not found"}

    lead = res.data[0]
    org = lead.get("organizations") or {}
    meta = lead.get("metadata") or {}

    # 분류 입력 텍스트 모음 (룰 + Claude 둘 다 활용)
    text_for_rule = " ".join(filter(None, [
        org.get("name"),
        org.get("industry"),
        org.get("product_group"),
        org.get("stakeholder_type"),
        org.get("service_inquiry_type"),
        meta.get("memo"),
        meta.get("need_detail"),
        meta.get("interest_product"),
        meta.get("purpose"),
        meta.get("customer_type"),
        meta.get("trade_item"),
        meta.get("customer_trait"),
        meta.get("needs_text"),
        " ".join(meta.get("needs", []) or []),
    ]))

    # 1) 룰 기반 1차 분류
    stakeholder, stakeholder_conf = rule_classify_stakeholder(text_for_rule)
    product_group, product_conf = rule_classify_product(text_for_rule)
    needs = rule_classify_needs(text_for_rule)
    service, service_conf = rule_classify_service(text_for_rule)

    # 2) 룰로 못 잡힌 차원 = Claude 보강
    used_claude = False
    claude_result = {}
    if not stakeholder or not product_group or not service:
        claude_result = claude_classify(
            company_name=org.get("name", ""),
            industry=org.get("industry", ""),
            memo=meta.get("memo", "") or meta.get("need_detail", ""),
            interest=meta.get("interest_product", ""),
        )
        used_claude = True

        if not stakeholder and claude_result.get("stakeholder"):
            stakeholder = claude_result["stakeholder"]
            stakeholder_conf = claude_result.get("confidence", 0.7)
        if not product_group and claude_result.get("product_group"):
            product_group = claude_result["product_group"]
            product_conf = claude_result.get("confidence", 0.7)
        if not needs and claude_result.get("needs"):
            needs = claude_result["needs"]
        if not service and claude_result.get("service"):
            service = claude_result["service"]
            service_conf = claude_result.get("confidence", 0.7)

    # 3) 기본값
    stakeholder = stakeholder or "기타"
    product_group = product_group or "기타"
    service = service or "기타"

    # 3-1) 서비스 후처리 — 윌로그 SW 플랫폼 매핑
    # 바이오·의약품 기본 = "바이오" 서비스. 단 국가 간 거래(수출입·해상) 시그널 시 = "국제운송"
    # ※ country 본사 위치로만 가르지 않음 (한국 회사도 일본 거래하면 국제운송)
    if product_group == "바이오·의약품":
        international_keywords = [
            "수출", "수입", "export", "import",
            "해상", "선적", "컨테이너", "container",
            "항공", "air freight", "airline", "air cargo", "aviation",
            "국제운송", "cross-border", "global logistics",
            "international shipping", "글로벌 물류", "해외 배송",
            "forwarder", "freight forwarder",
        ]
        text_lower = (text_for_rule or "").lower()
        is_international = any(kw.lower() in text_lower for kw in international_keywords)
        if is_international:
            service = "국제운송"
            service_conf = max(service_conf, 0.85)
        else:
            service = "바이오"
            service_conf = max(service_conf, 0.9)

    # 종합 신뢰도 (룰 vs Claude 가중)
    confidences = [c for c in [stakeholder_conf, product_conf, service_conf] if c > 0]
    overall_confidence = sum(confidences) / len(confidences) if confidences else 0.5

    reasoning = claude_result.get("reasoning", "") if used_claude else \
                f"룰 기반 — '{text_for_rule[:80]}...' 키워드 매칭"

    # 4) DB 업데이트 — leads.metadata.classification
    classification = {
        "stakeholder": stakeholder,
        "product_group": product_group,
        "needs": needs,
        "service": service,
        "confidence": round(overall_confidence, 2),
        "reasoning": reasoning[:300],
        "method": "claude_hybrid" if used_claude else "rule_only",
    }

    new_meta = {**meta, "classification": classification, "needs": needs or meta.get("needs", [])}
    supabase.table("leads").update({"metadata": new_meta}).eq("id", lead_id).execute()

    # 5) organizations 보강 (산업·상품군·이해관계자)
    org_updates = {}
    if stakeholder != "기타" and not org.get("stakeholder_type"):
        org_updates["stakeholder_type"] = stakeholder
    if product_group != "기타" and not org.get("product_group"):
        org_updates["product_group"] = product_group
    if org_updates:
        supabase.table("organizations").update(org_updates).eq("id", org["id"]).execute()

    # 6) 검증 에이전트 자동 호출 — 분류 신뢰도 안전망
    if record:
        from src.agents.guardian import guard_classification
        guard_classification(lead_id, classification, record=True)

    if verbose:
        person_name = (lead.get("persons") or {}).get("name", "?")
        print(f"📋 {org.get('name', '?')} - {person_name}")
        print(f"   이해관계자: {stakeholder} (신뢰도 {stakeholder_conf:.2f})")
        print(f"   상품군: {product_group} (신뢰도 {product_conf:.2f})")
        print(f"   니즈: {' · '.join(needs) if needs else '미분류'}")
        print(f"   서비스: {service} (신뢰도 {service_conf:.2f})")
        print(f"   방법: {classification['method']} / 종합 신뢰도: {overall_confidence:.2f}")
        if used_claude and reasoning:
            print(f"   사유: {reasoning[:120]}")
        print()

    return classification


# ─────────────────────────────────────────────
# 일괄 분류
# ─────────────────────────────────────────────
def classify_all(limit: int | None = None, force: bool = False):
    """모든 리드 분류 (force=False면 이미 분류된 건 skip)"""
    res = supabase.table("leads").select("id, metadata").execute()
    all_leads = res.data or []
    if limit:
        all_leads = all_leads[:limit]

    print(f"📋 총 {len(all_leads)}건 분류 시작\n")

    summary = {"new": 0, "skipped": 0, "claude_calls": 0}
    for ld in all_leads:
        if not force and (ld.get("metadata") or {}).get("classification"):
            summary["skipped"] += 1
            continue
        result = classify_lead(ld["id"], verbose=True, record=True)
        if result.get("method") == "claude_hybrid":
            summary["claude_calls"] += 1
        summary["new"] += 1

    print("=" * 50)
    print(f"✅ 완료 — 신규 분류 {summary['new']}건 / 스킵 {summary['skipped']}건 / Claude 호출 {summary['claude_calls']}건")


def classify_by_name(query: str):
    """회사명·담당자명으로 검색해서 분류"""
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
        classify_lead(m["id"])


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--all":
        force = "--force" in args
        classify_all(force=force)
    elif args and args[0] == "--limit":
        limit = int(args[1]) if len(args) > 1 else 10
        classify_all(limit=limit)
    elif args:
        # 회사명·이름 검색
        classify_by_name(args[0])
    else:
        print("사용법:")
        print("  python -m src.agents.classifier --all          # 미분류 리드만 (skip)")
        print("  python -m src.agents.classifier --all --force  # 전체 재분류")
        print("  python -m src.agents.classifier --limit 10     # 처음 10건만")
        print("  python -m src.agents.classifier '셀트리온'     # 이름 검색")
