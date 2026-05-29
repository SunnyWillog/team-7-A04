"""잘못된 organization (숫자만·헤더·짧은 것) 삭제"""
import os, re
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

res = sb.table("organizations").select("id, name").execute()
bad = []
for o in res.data:
    n = (o.get("name") or "").strip()
    if not n:
        bad.append(o); continue
    if re.match(r"^\d+$", n):
        bad.append(o); continue
    if n.lower() in ("no", "_", "-", "?", "??", "???", "회사명", "이름", "기업명", "업체명",
                      "회사", "성함", "nan", "none", "필수 입력사항", "관여도", "관여도 분류"):
        bad.append(o); continue
    if len(n) < 2:
        bad.append(o); continue
    if any(kw in n for kw in ["기존 리드", "샘플", "필수 입력", "하기 샘플"]):
        bad.append(o); continue

print(f"🗑️ 잘못된 회사 {len(bad)}건 삭제")
for o in bad:
    sb.table("organizations").delete().eq("id", o["id"]).execute()

remain = sb.table("organizations").select("id").execute()
leads_remain = sb.table("leads").select("id").execute()
print(f"✅ 회사 {len(remain.data)}건 / 리드 {len(leads_remain.data)}건 남음")
