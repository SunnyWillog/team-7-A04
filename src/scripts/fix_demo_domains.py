"""
시연 데이터 도메인 안전화
- 진짜 회사 도메인 → willogtest- 접두 가짜 도메인
- 회사명은 유지 (식별 용이)
"""
import os
import re
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
supabase = create_client(
    os.getenv("SUPABASE_URL"),
    os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
)

# ─────────────────────────────────────────────
# organizations.domain 수정
# ─────────────────────────────────────────────
print("📦 organizations 도메인 변경 중...")
orgs = supabase.table("organizations").select("id, name, domain").execute().data

for org in orgs:
    if org["domain"] and not org["domain"].startswith("willogtest-"):
        new_domain = f"willogtest-{org['domain']}"
        supabase.table("organizations").update({
            "domain": new_domain
        }).eq("id", org["id"]).execute()
        print(f"  ✅ {org['name']}: {org['domain']} → {new_domain}")

# ─────────────────────────────────────────────
# persons.email 수정
# ─────────────────────────────────────────────
print("\n👤 persons 이메일 변경 중...")
persons = supabase.table("persons").select("id, name, email").execute().data

for p in persons:
    if p["email"] and "willogtest-" not in p["email"]:
        # email 형식: local@domain.tld
        # 변경: local@willogtest-domain.tld
        new_email = re.sub(r"@([^@]+)$", r"@willogtest-\1", p["email"])
        supabase.table("persons").update({
            "email": new_email
        }).eq("id", p["id"]).execute()
        print(f"  ✅ {p['name']}: {p['email']} → {new_email}")

print("\n✅ 도메인 안전화 완료. 시연 시 외부 발송 위험 0.")
