"""콘텐츠 라이브러리 활용 시각화용 — 산업별 인사이트 리포트 (HTML)"""
import os, re
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


INSIGHT_HTML = """<div style="max-width:680px;margin:0 auto;font-family:'Noto Sans KR','Helvetica',sans-serif;color:#222;">
  <!-- 헤더 -->
  <div style="background:linear-gradient(135deg,#196bff 0%,#0044cc 100%);color:#fff;padding:32px 28px;border-radius:8px 8px 0 0;">
    <div style="font-size:13px;opacity:0.85;letter-spacing:1px;">WILLOG · INDUSTRY INSIGHT</div>
    <h1 style="margin:8px 0 0;font-size:26px;font-weight:700;">{산업} 콜드체인 인사이트</h1>
    <p style="margin:6px 0 0;opacity:0.9;font-size:14px;">{담당자}님 ({회사명}) 맞춤 리포트 · {회신_시각}</p>
  </div>

  <!-- 본문 -->
  <div style="padding:28px 28px 8px;background:#fff;">
    <p style="font-size:15px;line-height:1.6;">{담당자}님, 안녕하세요. 윌로그 영업팀입니다.</p>
    <p style="font-size:15px;line-height:1.6;">{회사명}의 {산업} 운영에 도움될 시장 동향·동종업계 사례·신규 기능을 정리해 보내드립니다.</p>
  </div>

  <!-- 트렌드 섹션 -->
  <div style="padding:0 28px;background:#fff;">
    <div style="background:#f0f7ff;border-left:5px solid #196bff;padding:18px 20px;margin:20px 0;border-radius:4px;">
      <div style="font-size:13px;color:#196bff;font-weight:600;letter-spacing:0.5px;">📈 시장 트렌드</div>
      <p style="margin:8px 0 0;font-size:15px;line-height:1.7;">{트렌드}</p>
    </div>
  </div>

  <!-- 사례 섹션 -->
  <div style="padding:0 28px;background:#fff;">
    <div style="background:#fff8f0;border-left:5px solid #ff8c00;padding:18px 20px;margin:20px 0;border-radius:4px;">
      <div style="font-size:13px;color:#cc6600;font-weight:600;letter-spacing:0.5px;">🏢 동종업계 사례</div>
      <p style="margin:8px 0 0;font-size:15px;line-height:1.7;">{사례}</p>
    </div>
  </div>

  <!-- 신규 기능 섹션 -->
  <div style="padding:0 28px;background:#fff;">
    <div style="background:#f0fff4;border-left:5px solid #28a745;padding:18px 20px;margin:20px 0;border-radius:4px;">
      <div style="font-size:13px;color:#1e7e34;font-weight:600;letter-spacing:0.5px;">✨ 윌로그 신규 기능</div>
      <p style="margin:8px 0 0;font-size:15px;line-height:1.7;">{신규기능}</p>
    </div>
  </div>

  <!-- CTA -->
  <div style="padding:28px 28px 32px;background:#fff;text-align:center;">
    <p style="margin:0 0 18px;font-size:15px;color:#555;">위 인사이트 중 {회사명} 운영에 즉시 도움될 부분을 15분 미팅에서 상세히 다뤄드릴 수 있습니다.</p>
    <a href="https://calendly.com/willog-sales-DEMO" style="display:inline-block;background:#196bff;color:#fff;padding:14px 32px;border-radius:50px;text-decoration:none;font-weight:600;font-size:15px;">15분 데모 일정 잡기</a>
  </div>

  <!-- 푸터 -->
  <div style="background:#f5f5f5;color:#999;padding:18px 28px;text-align:center;font-size:11px;border-radius:0 0 8px 8px;">
    이 메일은 {발신자}이(가) {회사명}({담당자})에게 발송한 영업 정보입니다.<br>
    수신을 원치 않으시면 <a href="{unsubscribe_url}" style="color:#999;text-decoration:underline;">여기를 클릭</a>해 주세요.<br>
    © Willog · willog.io
  </div>
</div>"""


name = "insight_report_ko_html"
type_ = "nurturing"
language = "ko"
subject = "[{회사명}] {산업} 콜드체인 인사이트 — {트렌드}"

exist = sb.table("email_templates").select("id").eq("name", name).execute()
if exist.data:
    print(f"↪ {name} 이미 존재 (id={exist.data[0]['id']}) — skip")
else:
    tmpl = sb.table("email_templates").insert({
        "name": name,
        "type": type_,
        "language": language,
        "current_revision": 1,
        "status": "active",
    }).execute()
    tmpl_id = tmpl.data[0]["id"]

    used_vars = list(set(re.findall(r"\{[가-힣A-Za-z_]+\}", subject + INSIGHT_HTML)))

    sb.table("email_template_revisions").insert({
        "template_id": tmpl_id,
        "revision_no": 1,
        "subject": subject,
        "body": INSIGHT_HTML,
        "variables": used_vars,
        "change_reason": "콘텐츠 라이브러리 3종 (트렌드·사례·신규기능) 명시적 인용 영역 — 시연용",
        "ai_suggested": False,
        "metadata": {
            "body_format": "html",
            "purpose": "콘텐츠 라이브러리·템플릿 관계 시각화 시연용",
            "content_sections": ["trend", "case_study", "new_feature"],
        },
    }).execute()
    print(f"✅ {name} (id={tmpl_id}) v1 추가 ({len(used_vars)} 변수)")
