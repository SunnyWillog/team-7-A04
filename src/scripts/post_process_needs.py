"""자료 메모·니즈에서 확장된 니즈 추출 + DB 업데이트.

기존 4종 (온도·습도·충격·위치) → 18종으로 확장.
화물 모니터링·디바이스 선호·SW 기능·보험 카테고리.
"""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))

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


def extract_needs(text: str) -> list[str]:
    t = (text or "").lower()
    found = []
    for need, kws in NEED_RULES.items():
        if any(kw.lower() in t for kw in kws):
            found.append(need)
    return found


r = sb.table('leads').select('id, metadata, organizations(name, industry)').execute()

updated = 0
new_categories = {}

for l in r.data or []:
    meta = l.get('metadata') or {}
    cls = meta.get('classification') or {}
    org = l.get('organizations') or {}

    text = ' '.join([
        org.get('name', '') or '',
        org.get('industry', '') or '',
        meta.get('memo', '') or '',
        meta.get('need_detail', '') or '',
        meta.get('purpose', '') or '',
        meta.get('interest_product', '') or '',
        meta.get('customer_trait', '') or '',
    ])

    extracted = extract_needs(text)
    current_needs = cls.get('needs') or []

    # 기존에 있는 거 + 새로 발견된 거 합침 (중복 제거)
    merged = sorted(set(list(current_needs) + extracted))

    if set(merged) != set(current_needs):
        cls['needs'] = merged
        meta['classification'] = cls
        sb.table('leads').update({'metadata': meta}).eq('id', l['id']).execute()
        updated += 1
        # 새로 추가된 니즈 카운트
        for n in extracted:
            if n not in current_needs:
                new_categories[n] = new_categories.get(n, 0) + 1

print(f"✅ 갱신된 리드: {updated}건")
print(f"\n📊 새로 추가된 니즈 카테고리 분포:")
for n, c in sorted(new_categories.items(), key=lambda x: -x[1]):
    print(f"  {n}: {c}건")

# 최종 니즈 분포
print(f"\n📊 최종 니즈 분포 (모든 리드):")
r2 = sb.table('leads').select('id, metadata').execute()
need_counts = {}
for l in r2.data or []:
    needs = ((l.get('metadata') or {}).get('classification') or {}).get('needs') or []
    for n in needs:
        need_counts[n] = need_counts.get(n, 0) + 1
for n, c in sorted(need_counts.items(), key=lambda x: -x[1]):
    print(f"  {n}: {c}건")
