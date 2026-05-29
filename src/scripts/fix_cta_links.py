"""기존 템플릿의 더미 CTA 링크 안전 처리"""
import os, re
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

# 더미 willog.io 링크 → Calendly 가짜 (보류 표기)
OLD = "https://willog.io/meet/sales"
NEW = "https://calendly.com/willog-sales-DEMO"  # 보류 — 실제 가입 시 교체

res = sb.table("email_template_revisions").select("id, body, subject").execute()
fixed = 0
for r in res.data or []:
    body = r.get("body") or ""
    subject = r.get("subject") or ""
    if OLD in body or OLD in subject:
        new_body = body.replace(OLD, NEW)
        new_subject = subject.replace(OLD, NEW)
        sb.table("email_template_revisions").update({
            "body": new_body,
            "subject": new_subject,
        }).eq("id", r["id"]).execute()
        fixed += 1
        print(f"  ✅ revision {r['id'][:8]}... 수정")

# 발송 이력도 수정
res2 = sb.table("email_sent_log").select("id, body, subject").execute()
fixed2 = 0
for r in res2.data or []:
    body = r.get("body") or ""
    subject = r.get("subject") or ""
    if OLD in body or OLD in subject:
        new_body = body.replace(OLD, NEW)
        new_subject = subject.replace(OLD, NEW)
        sb.table("email_sent_log").update({
            "body": new_body,
            "subject": new_subject,
        }).eq("id", r["id"]).execute()
        fixed2 += 1

print(f"\n✅ 리비전 {fixed}건 / 발송 이력 {fixed2}건 수정")
print(f"   {OLD} → {NEW}")
print("   (Calendly 가입 시 실제 링크로 교체)")
