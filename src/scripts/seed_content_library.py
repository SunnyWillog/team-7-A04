"""
content_library 시드 데이터 (10건)
- 신규 기능 / 물류 트렌드 / case study / 회사 소개
"""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

contents = [
    # ─── 신규 기능 ───
    {
        "type": "new_feature",
        "title": "V5C V2 — 진동 모니터링 추가",
        "body": "윌로그 V5C V2가 2026년 5월 출시. 기존 온도·습도·충격·위치에 더해 **진동 모니터링** 추가. 자동차 부품·정밀 장비 운송에 최적. 1초 단위 가속도 측정·이상 패턴 자동 감지.",
        "industries": ["전체", "자동차", "소부장", "정밀장비"],
        "languages": ["ko", "en"],
    },
    {
        "type": "new_feature",
        "title": "T70 통합 게이트웨이",
        "body": "T70 신모델: 셀룰러·LTE-M·위성 통신 통합 + 다중 센서 허브. 글로벌 어디서나 실시간 데이터 전송. GDP-EU·IATA CEIV Pharma 인증.",
        "industries": ["전체", "바이오·코스메틱", "글로벌 물류"],
        "languages": ["ko", "en"],
    },
    {
        "type": "new_feature",
        "title": "API v3 — Pipedrive·SAP·OKTA 연동",
        "body": "Willog API v3 출시. Pipedrive/SAP/OKTA SSO 표준 연동 30분 안 설정. SI 도입 기간 단축 (기존 6개월 → 2개월).",
        "industries": ["전체"],
        "languages": ["ko", "en"],
    },

    # ─── 물류 트렌드 ───
    {
        "type": "trend",
        "title": "위고비·마운자로 한국 도입 — 콜드체인 수요 ↑",
        "body": "비만치료제 위고비(Wegovy)·마운자로(Mounjaro)의 한국 정식 출시 임박 (KFDA 심사 중). 인슐린 계열로 콜드체인 운송 필수. 국내 제약·유통 화주 수요 폭증 예상.",
        "industries": ["바이오·코스메틱"],
        "languages": ["ko"],
    },
    {
        "type": "trend",
        "title": "홍해 사태 지속 — 국제운송 운임 ↑",
        "body": "홍해 후티 공격 영향 지속 (4개월차). 컨테이너 운임 평균 30-40% ↑. 노선 변경·운송 기간 연장으로 콜드체인 모니터링·일탈 위험 ↑. 국제운송 화주들의 위치·온도 실시간 가시성 요구 증가.",
        "industries": ["국제운송", "전체"],
        "languages": ["ko", "en"],
    },
    {
        "type": "trend",
        "title": "KFDA GDP 인증 강화 — 2026년 의약품 유통",
        "body": "KFDA 의약품유통관리기준(GDP-K) 강화. 2026년 하반기부터 콜드체인 전 구간 데이터 보관 의무화. 윌로그는 GDP-K·KOLAS 인증 디바이스 + 자동 감사 리포트 제공.",
        "industries": ["바이오·코스메틱"],
        "languages": ["ko"],
    },

    # ─── case study ───
    {
        "type": "case_study",
        "title": "셀트리온 — 백신 운송 폐기 0건 달성",
        "body": "셀트리온 백신 글로벌 수출(한국→베트남) V5C 도입 후 6개월. 온도 일탈 3건 즉시 감지·조치. **폐기 0건 / 분기 5천만 원 손실 → 0 절감**.",
        "industries": ["바이오·코스메틱"],
        "languages": ["ko", "en"],
    },
    {
        "type": "case_study",
        "title": "CJ대한통운 — 컨테이너 위치 추적 실시간화",
        "body": "CJ대한통운 컨테이너 단위 수출입 모니터링에 T70 도입. 통관 지연 평균 2.3일 → 0.8일 (65% 단축). 화주 만족도 ↑.",
        "industries": ["국제운송", "식품"],
        "languages": ["ko"],
    },
    {
        "type": "case_study",
        "title": "Cellwa — 한국→베트남 콜드체인 모니터링",
        "body": "Cellwa(의약품 포워더) 한국-방글라데시-베트남 노선 V5C 적용. 월 60개 컨테이너 실시간 모니터링. API 연동으로 자사 ERP 통합.",
        "industries": ["국제운송", "바이오·코스메틱"],
        "languages": ["ko", "en"],
    },

    # ─── 회사 소개 ───
    {
        "type": "company",
        "title": "윌로그 소개",
        "body": "윌로그(Willog)는 IoT 기반 콜드체인 모니터링 전문기업입니다. KGMP·GDP-K·KOLAS·FDA·EMA·GDP-EU·IATA CEIV Pharma 인증 디바이스(V5C·T70·V2·S2·T1) 제공. 셀트리온·CJ·HMM 등 100+ 고객사. 한국·미국·일본·싱가포르 4개국 운영.",
        "industries": ["전체"],
        "languages": ["ko", "en"],
    },
]

print(f"📚 content_library에 {len(contents)}건 삽입 중...")
for c in contents:
    res = supabase.table("content_library").insert(c).execute()
    print(f"  ✅ [{c['type']}] {c['title']}")

print("\n✅ 시드 완료")
print(f"  신규 기능: 3건 / 트렌드: 3건 / case study: 3건 / 회사 소개: 1건")
