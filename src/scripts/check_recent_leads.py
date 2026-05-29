"""최근 추가된 리드 확인"""
import os
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))

threshold = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
r = sb.table('leads').select(
    'id, source, created_at, organizations(name), persons(name, email)'
).gte('created_at', threshold).order('created_at', desc=True).limit(20).execute()

print(f"최근 15분 내 신규 리드: {len(r.data or [])}건\n")
for l in r.data or []:
    org_name = (l.get('organizations') or {}).get('name', '?')
    person = l.get('persons') or {}
    print(f"  • {org_name} / {person.get('name', '?')} / {person.get('email', '?')}")
    print(f"    source={l.get('source')}, {l.get('created_at')[:19]}")
