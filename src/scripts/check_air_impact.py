"""항공 키워드 추가 시 영향 분석 (재분류 필요한 건수)"""
import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))

AIR_KEYWORDS = ["항공", "air freight", "airline", "airport", "air cargo", "aviation"]

r = sb.table('leads').select('id, metadata, organizations(name, country, industry)').execute()

affected_bio = []
all_affected = []
for l in r.data or []:
    meta = l.get('metadata') or {}
    cls = meta.get('classification') or {}
    org = l.get('organizations') or {}
    product_group = cls.get('product_group')
    current_service = cls.get('service')

    text = ' '.join([
        org.get('name', '') or '',
        org.get('industry', '') or '',
        meta.get('memo', '') or '',
        meta.get('need_detail', '') or '',
        meta.get('purpose', '') or '',
        meta.get('interest_product', '') or '',
    ]).lower()
    if any(kw in text for kw in AIR_KEYWORDS):
        all_affected.append((org.get('name', '?'), product_group, current_service))
        if product_group == '바이오·의약품' and current_service != '국제운송':
            affected_bio.append((org.get('name', '?'), current_service))

print(f"=== 항공 키워드 매칭 회사 (전체): {len(all_affected)}건")
for name, pg, cur in all_affected[:20]:
    print(f"  - {name} (상품군: {pg}, 현재 서비스: {cur})")

print(f"\n=== 바이오·의약품 중 service 변경 필요: {len(affected_bio)}건")
for name, cur in affected_bio:
    print(f"  - {name} ({cur} → 국제운송)")
