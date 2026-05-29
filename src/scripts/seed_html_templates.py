"""HTML 메일 템플릿 2종 시드 — 뉴스레터·자료 발송"""
import os
from datetime import datetime
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))

NEWSLETTER_HTML = """<div style="max-width:600px; margin:0 auto; font-family:'Noto Sans KR', sans-serif; color:#333;">
  <div style="background:#196bff; color:#fff; padding:30px; text-align:center;">
    <h1 style="margin:0; font-size:28px;">윌로그 Spotlight</h1>
    <p style="margin:8px 0 0; opacity:0.9;">{호 / 발행월}</p>
  </div>
  <div style="padding:24px;">
    <p>{담당자}님, 안녕하세요.</p>
    <p>{회사명}와 같이 {산업} 영역에서 콜드체인을 운영하는 분들께 도움이 될 만한 인사이트를 전해드립니다.</p>
    <h2 style="color:#196bff; margin-top:24px;">📌 이번 호 주요 토픽</h2>
    <ul>
      <li><strong>{트렌드}</strong></li>
      <li><strong>{사례}</strong></li>
      <li><strong>{신규기능}</strong></li>
    </ul>
    <div style="text-align:center; margin:30px 0;">
      <a href="{unsubscribe_url}" style="background:#196bff; color:#fff; padding:14px 28px; border-radius:50px; text-decoration:none; font-weight:bold;">자세히 보기</a>
    </div>
  </div>
  <div style="background:#f5f5f5; padding:16px; text-align:center; font-size:12px; color:#666;">
    <p>이 메일은 {발신자}에서 {회사명}({담당자})에게 발송되었습니다.</p>
    <p><a href="{unsubscribe_url}" style="color:#999;">수신거부</a></p>
  </div>
</div>"""

CATALOG_HTML = """<div style="max-width:600px; margin:0 auto; font-family:'Noto Sans KR', sans-serif;">
  <div style="background:#fff; border:1px solid #e0e0e0;">
    <div style="padding:30px; border-bottom:3px solid #196bff;">
      <h1 style="color:#196bff; margin:0;">윌로그 콜드체인 자료</h1>
      <p style="color:#666;">{담당자}님 요청 자료 — {회사명}</p>
    </div>
    <div style="padding:24px;">
      <p>안녕하세요, {담당자}님.</p>
      <p>{직책}으로서 {산업} 영역에서 콜드체인 모니터링 관련 자료를 검토하고 계시리라 생각합니다.</p>
      <h3 style="color:#333; margin-top:24px;">📄 첨부 자료</h3>
      <div style="background:#f9f9f9; padding:16px; border-left:4px solid #196bff; margin:16px 0;">
        <strong>{신규기능}</strong><br>
        <span style="color:#666;">{서비스} 영역 적합도 검토 자료</span>
      </div>
      <h3 style="color:#333; margin-top:24px;">🏢 참고 사례</h3>
      <p>{사례} — 동종 업계의 도입 효과 사례입니다.</p>
      <div style="text-align:center; margin:30px 0;">
        <a href="https://willog.io/catalog" style="background:#196bff; color:#fff; padding:14px 28px; border-radius:8px; text-decoration:none; font-weight:bold; display:inline-block;">전체 자료 다운로드</a>
      </div>
      <p style="color:#666; font-size:13px;">추가 문의는 회신 부탁드립니다. {발신자} 드림.</p>
    </div>
    <div style="background:#196bff; color:#fff; padding:16px; text-align:center; font-size:12px;">
      <a href="{unsubscribe_url}" style="color:#fff;">수신거부</a> · willog.io
    </div>
  </div>
</div>"""


templates_to_seed = [
    {
        "name": "newsletter_ko_html",
        "type": "nurturing",
        "language": "ko",
        "subject": "[윌로그 Spotlight] {담당자}님, 이번 호 주요 토픽 — {트렌드}",
        "body": NEWSLETTER_HTML,
    },
    {
        "name": "catalog_ko_html",
        "type": "meeting_proposal",
        "language": "ko",
        "subject": "[{회사명}] 요청 자료 송부 — {신규기능}",
        "body": CATALOG_HTML,
    },
]

added = 0
for t in templates_to_seed:
    exist = sb.table("email_templates").select("id").eq("name", t["name"]).execute()
    if exist.data:
        print(f"  ↪ {t['name']} 이미 존재 — skip")
        continue

    tmpl = sb.table("email_templates").insert({
        "name": t["name"],
        "type": t["type"],
        "language": t["language"],
        "current_revision": 1,
        "status": "active",
    }).execute()
    tmpl_id = tmpl.data[0]["id"]

    # 사용 변수 추출
    import re
    used_vars = list(set(re.findall(r"\{[가-힣A-Za-z_]+\}", t["subject"] + t["body"])))

    sb.table("email_template_revisions").insert({
        "template_id": tmpl_id,
        "revision_no": 1,
        "subject": t["subject"],
        "body": t["body"],
        "variables": used_vars,
        "ai_suggested": False,
        "metadata": {"body_format": "html"},
    }).execute()

    print(f"  ✅ {t['name']} 추가 (id={tmpl_id}, 변수 {len(used_vars)}개)")
    added += 1

print(f"\n✅ {added}건 추가")
