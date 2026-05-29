"""바이오·의약품 리드 서비스 분류 후처리.

룰:
- 바이오·의약품 기본 → service = "바이오"
- 국가 간 거래 키워드 (수출입·해상·forwarder international) 시 → "국제운송"
- ※ country 본사 위치로만 가르지 않음 (한국→일본 거래도 국제운송)
"""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))

INTERNATIONAL_KEYWORDS = [
    "수출", "수입", "export", "import",
    "해상", "선적", "컨테이너", "container",
    "항공", "air freight", "airline", "air cargo", "aviation",
    "국제운송", "cross-border", "global logistics",
    "international shipping", "글로벌 물류", "해외 배송",
    "forwarder", "freight forwarder",
]


def is_international(lead, org):
    """리드·회사 정보에서 국제 거래 시그널 있는지"""
    meta = lead.get('metadata') or {}
    text_parts = [
        org.get('name', '') or '',
        org.get('industry', '') or '',
        meta.get('memo', '') or '',
        meta.get('need_detail', '') or '',
        meta.get('purpose', '') or '',
        meta.get('interest_product', '') or '',
    ]
    text = ' '.join(text_parts).lower()
    return any(kw.lower() in text for kw in INTERNATIONAL_KEYWORDS)


r = sb.table('leads').select('id, metadata, organizations(country, industry, name)').execute()
leads = r.data or []

bio_updated = 0
intl_updated = 0
unchanged = 0

for l in leads:
    meta = l.get('metadata') or {}
    cls = meta.get('classification') or {}
    org = l.get('organizations') or {}
    product_group = cls.get('product_group')
    current_service = cls.get('service')

    if product_group != '바이오·의약품':
        continue

    if is_international(l, org):
        new_service = '국제운송'
    else:
        new_service = '바이오'

    if new_service != current_service:
        cls['service'] = new_service
        cls['_post_process_note'] = (
            f'product_group=바이오·의약품, '
            f'국제거래={"yes" if new_service == "국제운송" else "no"} → {new_service}'
        )
        # 이전 잘못된 note 제거
        meta['classification'] = cls
        sb.table('leads').update({'metadata': meta}).eq('id', l['id']).execute()
        if new_service == '바이오':
            bio_updated += 1
            print(f"  ✅ {org.get('name', '?')} → 바이오")
        else:
            intl_updated += 1
            print(f"  ✅ {org.get('name', '?')} → 국제운송 (국제 거래 시그널)")
    else:
        unchanged += 1

print(f"\n📊 결과:")
print(f"  바이오 갱신: {bio_updated}건")
print(f"  국제운송 갱신: {intl_updated}건")
print(f"  변경 없음 (이미 정확): {unchanged}건")

# 최종 카운트
r2 = sb.table('leads').select('id, metadata').execute()
service_counts = {}
for l in r2.data or []:
    s = ((l.get('metadata') or {}).get('classification') or {}).get('service')
    if s:
        service_counts[s] = service_counts.get(s, 0) + 1
print(f"\n📊 최종 서비스 분포:")
for s, c in sorted(service_counts.items(), key=lambda x: -x[1]):
    print(f"  {s}: {c}건")
