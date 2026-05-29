import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv('SUPABASE_URL'), os.getenv('SUPABASE_SERVICE_ROLE_KEY'))

for name in ['Autostore', 'SD BIOSENSOR', 'WELLS BIO']:
    r = sb.table('organizations').select('id, name, domain, created_at').ilike('name', f'%{name}%').execute()
    print(f"\n=== {name} ===")
    for org in r.data or []:
        print(f"  • {org['name']} / {org['domain']} / {org['created_at'][:19]}")
        # 이 회사의 리드
        leads = sb.table('leads').select('id, source, score, stage, created_at, persons(name)').eq('organization_id', org['id']).execute()
        for l in leads.data or []:
            print(f"    └ lead: {l['source']} / {l.get('persons', {}).get('name', '?')} / {l['score']}점 / {l['stage']} / {l['created_at'][:19]}")
