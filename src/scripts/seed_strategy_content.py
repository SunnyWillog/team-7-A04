"""
사업전략 자료 기반 콘텐츠 추가 (2025년 자료)
- PDF "국제운송 리드 정리 및 분석" + xlsx 통계 인사이트 활용
- 회사명·담당자명 직접 사용 X — 통계·니즈 분포·일반화된 케이스만
"""
from __future__ import annotations

import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)


contents = [
    # ─── trend (2025년 자료 기반) ───
    {
        "type": "trend",
        "title": "국제운송 콜드체인 시장 — 화주·포워더·선사 구조 (2025)",
        "body": (
            "윌로그 2025년 국제운송 리드 분석: 화주 48개·포워더 28개·선사 1개·인프라사 10개. "
            "화주의 87% 제조사. 화주 측 니즈는 (1) 규제 준수 (2) 제품 손실 최소화 (3) 책임 소재 회피. "
            "포워더 측은 (1) 책임 회피 (2) 경쟁력 강화. 글로벌 물류는 화주↔포워더↔선사 3-tier."
        ),
        "industries": ["국제운송", "전체"],
        "languages": ["ko"],
    },
    {
        "type": "trend",
        "title": "바이오·코스메틱 콜드체인 — 온도 모니터링 74% 압도 (2025)",
        "body": (
            "윌로그 2025년 리드 분석: 바이오·코스메틱 18개 화주의 운송 니즈 분포 — "
            "**온도 74%·습도 11%·충격 11%·위치 5%**. KGMP·GDP-K 규제 강화로 "
            "온도 일탈 검출이 압도적 우선순위. 의약품 11개 화주 중 다수가 PoC 단계."
        ),
        "industries": ["바이오·코스메틱"],
        "languages": ["ko"],
    },
    {
        "type": "trend",
        "title": "소재·부품·장비 콜드체인 — 균형 분포 (2025)",
        "body": (
            "윌로그 2025년 리드 분석: 소재·부품·장비 31개 화주 운송 니즈 — "
            "**온도 35%·습도 29%·충격 21%·위치 15%**. 반도체·소부장·정밀 장비 운송은 "
            "충격·습도 중요. 바이오 대비 균형 분포. 자동차 부품·화학·반도체 약품 등 다양한 도메인."
        ),
        "industries": ["소재·부품·장비", "반도체"],
        "languages": ["ko"],
    },
    # ─── case_study (실제 자료 기반 일반화) ───
    {
        "type": "case_study",
        "title": "반도체 제조사 — 차량 25대 GW 도입 (위치·속도·온도)",
        "body": (
            "국내 반도체 제조사 사례 (2025): 차량 25대 윌로그 GW 도입. "
            "현 위치·속도 데이터·온도 동시 트레킹. 반도체 운송 특성상 충격 모니터링 추가 옵션. "
            "고객사 요청 시 GMP 영역에 대한 책임 소재 명확화 가능."
        ),
        "industries": ["소재·부품·장비", "반도체"],
        "languages": ["ko"],
    },
    {
        "type": "case_study",
        "title": "제지 유통 — 차량 370대 습도 모니터링 (압도적 니즈)",
        "body": (
            "국내 제지 유통사 사례 (2025): 용차 위주 200대·컨테이너 50대·생활 120대 총 370대 차량. "
            "제지 산업 특성상 **습도 변동이 가장 중요**. App+GW 조합으로 차량 온습도 트레킹 + "
            "이탈 알람. 제지·화학 산업에 동일 패턴 적용 가능."
        ),
        "industries": ["제지", "유통"],
        "languages": ["ko"],
    },
    {
        "type": "case_study",
        "title": "헬스케어 — POC 30대 박스·차량 온도 관제 + 이탈 알람",
        "body": (
            "국내 헬스케어사 사례 (2025): 30대 차량 POC 진행. "
            "(1) 차량 온도 관제 (2) 박스 온도 관제 (3) 이탈 알람 자동. "
            "통제할 차량 16대 + 추가 14대 단계적 확장. App + GW + Realtime 솔루션 조합."
        ),
        "industries": ["바이오·코스메틱"],
        "languages": ["ko"],
    },
    {
        "type": "case_study",
        "title": "식자재 유통 — 차량 50-100대 App·GW 콜드체인",
        "body": (
            "국내 식자재 유통사 다수 사례 (2025): 50-100대 규모 차량 콜드체인 모니터링. "
            "냉동 환경 차량 온도 트레킹·기존 통신사 제품 대비 안정성·다중 차량 동시 관제. "
            "치킨 프랜차이즈·면류·식자재 다양한 식품 도메인 적용."
        ),
        "industries": ["식품", "유통"],
        "languages": ["ko"],
    },
    # ─── company (윌로그 사업 영역 보강) ───
    {
        "type": "company",
        "title": "윌로그 사업 영역 — 창고·국제운송·차량 관제 통합",
        "body": (
            "윌로그(Willog) 사업 영역 (2026년 기준): "
            "**(1) 창고 모니터링** — 3PL 바이오·냉장/냉동 식품 보관, 바이오 의약품 보관소 "
            "**(2) 국제운송** — 화주·포워더·선사 대상 콜드체인 모니터링 "
            "**(3) 차량 관제** — App·GW·Realtime 다양한 모델 (V5C·T70·V2·S2·T1). "
            "인증: KGMP·GDP-K·KOLAS·FDA·EMA·GDP-EU·IATA CEIV Pharma. "
            "100+ 고객사. 한국·미국·일본·싱가포르 4개국."
        ),
        "industries": ["전체"],
        "languages": ["ko", "en"],
    },
]


print(f"📚 사업전략 자료 기반 콘텐츠 {len(contents)}건 삽입 중...\n")

for c in contents:
    res = supabase.table("content_library").insert(c).execute()
    print(f"  ✅ [{c['type']}] {c['title']}")

print(f"\n✅ {len(contents)}건 완료")
print("→ Streamlit 새로고침 후 다음 메일 생성 시 자동으로 인용 가능")
