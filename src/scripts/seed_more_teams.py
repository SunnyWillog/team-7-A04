"""사용자 정의 팀 추가 — 펄스부서·연구기팀·디바이스부서"""
import os
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

NEW_TEAMS = [
    {"name": "펄스부서", "metadata": {"role": "비-콜드체인 영업·국내 해외확장 펄스"}},
    {"name": "연구기팀", "metadata": {"role": "국책 연구과제·R&D 대응"}},
    {"name": "디바이스부서", "metadata": {"role": "디바이스·센서 (온도/습도/조도/GPS/충격)"}},
]

added = 0
for t in NEW_TEAMS:
    exist = sb.table("teams").select("id").eq("name", t["name"]).execute()
    if exist.data:
        print(f"  ↪ {t['name']} 이미 존재 — skip")
        continue
    sb.table("teams").insert(t).execute()
    print(f"  ✅ {t['name']} 추가")
    added += 1

print(f"\n✅ {added}건 추가")
