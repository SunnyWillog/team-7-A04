"""시드된 6 템플릿의 revision v1·v2 보강 (현재 누락)"""
import os
from dotenv import load_dotenv
from supabase import create_client
load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


REVISIONS = [
    # 한국 콜드 소개 — v1, v2 (AI 개선)
    {"name": "한국 콜드 소개", "revision_no": 1, "subject": "[{회사명}] 콜드체인 모니터링 IoT 솔루션 소개", "body": """안녕하세요, {담당자}님.

윌로그 영업팀입니다. {회사명}와 같이 {산업} 영역에서 콜드체인을 운영하시는 분께 도움될 만한 솔루션을 소개드리고자 메일 드립니다.

윌로그는 KGMP·GDP-K·KOLAS·FDA·EMA 인증 IoT 디바이스(V5C·T70)로 100+ 고객사에 콜드체인 실시간 모니터링 솔루션을 제공하고 있습니다.

15분 정도 간단히 소개드릴 기회를 가질 수 있을지 여쭙고 싶습니다.

감사합니다.
윌로그 영업팀 드림

---
수신거부: {unsubscribe_url}""",
     "change_reason": "초기 버전",
     "metadata": {"body_format": "plain"}},
    {"name": "한국 콜드 소개", "revision_no": 2, "subject": "[{회사명}] {트렌드} — 콜드체인 모니터링 제안", "body": """안녕하세요, {담당자}님.

최근 {트렌드}로 콜드체인 일탈 위험이 커지고 있어 {회사명}의 {산업} 영역 운영 효율화를 위한 솔루션을 제안드립니다.

윌로그는 {사례}와 같은 사례를 보유한 IoT 콜드체인 전문기업으로, {신규기능}을 포함한 최신 디바이스를 운영 중입니다.

15분 데모 일정 회신 부탁드립니다.

감사합니다.
{발신자}

---
수신거부: {unsubscribe_url}""",
     "change_reason": "AI 개선 — 위고비·홍해 사태 트렌드 반영, RAG 콘텐츠 활용",
     "ai_suggested": True,
     "metadata": {"body_format": "plain"}},

    # 영어 콜드 소개
    {"name": "영어 콜드 소개", "revision_no": 1, "subject": "[{회사명_en}] Real-time visibility for global cold-chain shipments", "body": """Hi {담당자},

I'm reaching out from Willog, an IoT cold-chain monitoring partner with FDA, EMA, GDP-EU, and IATA CEIV Pharma certified devices (V5C, T70).

100+ customers including Celltrion, CJ, and HMM rely on us for end-to-end visibility on cross-border shipments.

Worth a 20-min call next week to compare notes on your routes?

Best,
{발신자}

---
Unsubscribe: {unsubscribe_url}""",
     "change_reason": "초기 버전",
     "metadata": {"body_format": "plain"}},

    # 한국 너처링 Day 7
    {"name": "한국 너처링 Day 7", "revision_no": 1, "subject": "[{회사명}] 신규 기능 안내 — {신규기능}", "body": """{담당자}님, 안녕하세요.

지난 인사 이후 1주일이 지났습니다. 그동안 {회사명}의 {산업} 영역에 도움될 만한 신규 정보를 정리해 보내드립니다.

📌 이번 주 주요 업데이트
- {신규기능}
- 동종업계 사례: {사례}

추가로 궁금하신 점 있으시면 언제든 회신 부탁드립니다.

감사합니다.
{발신자}

---
수신거부: {unsubscribe_url}""",
     "change_reason": "초기 버전",
     "metadata": {"body_format": "plain"}},
    {"name": "한국 너처링 Day 7", "revision_no": 2, "subject": "[{회사명}] {산업} 동향 + 사례 공유 (Day 7)", "body": """{담당자}님,

지난 인사 후 1주일 째 너처링 메일입니다.

🌍 시장 동향
{트렌드}

🏢 동종업계 사례
{사례}

✨ 신규 기능
{신규기능}

이메일이 도움이 되셨다면 회신 또는 캘린더 일정 잡아 주세요.

{발신자}

---
{unsubscribe_url}""",
     "change_reason": "콘텐츠 RAG 활용 강화 — 트렌드·사례·신규기능 분리",
     "ai_suggested": True,
     "metadata": {"body_format": "plain"}},

    # 영어 너처링 Day 7
    {"name": "영어 너처링 Day 7", "revision_no": 1, "subject": "[{회사명_en}] Day 7 follow-up — {신규기능}", "body": """Hi {담당자},

A week since our last note. Sharing relevant updates for your {산업} operations:

📌 This week
- New feature: {신규기능}
- Case study: {사례}

Worth a 20-min call to discuss?

Best,
{발신자}

---
Unsubscribe: {unsubscribe_url}""",
     "change_reason": "초기 버전",
     "metadata": {"body_format": "plain"}},

    # 미팅 제안
    {"name": "미팅 제안", "revision_no": 1, "subject": "[{회사명}] 15분 데모 일정 제안 — {신규기능}", "body": """{담당자} {직책}님, 안녕하세요.

윌로그 영업팀입니다. {회사명}의 {산업} 운영에 대한 15분 온라인 데모를 제안드립니다.

**미팅 Agenda (15분)**
1. {사례} — 동종업계 도입 사례
2. {신규기능} — 신규 솔루션
3. 시장 트렌드: {트렌드}

**후보 일정 (KST)**
- 회신 주시면 가능한 일정 공유드리겠습니다

감사합니다.
{발신자}

---
수신거부: {unsubscribe_url}""",
     "change_reason": "초기 버전",
     "metadata": {"body_format": "plain"}},
    {"name": "미팅 제안", "revision_no": 2, "subject": "[{회사명}] 데모 일정 — {산업} 콜드체인 솔루션", "body": """{담당자}님, 안녕하세요.

{회사명}의 {산업} 운영을 위한 데모 미팅을 제안드립니다.

**핵심 어젠다 (15분)**
- {사례}
- {신규기능} 시연
- Q&A

**시장 컨텍스트**: {트렌드}

회신 시 일정 후보 드리겠습니다.

{발신자}

---
{unsubscribe_url}""",
     "change_reason": "A/B 테스트 v2 — 간결화",
     "ai_suggested": True,
     "metadata": {"body_format": "plain"}},

    # CX 인바운드 응대
    {"name": "CX 인바운드 응대", "revision_no": 1, "subject": "Re: {회사명} 콜드체인 문의 — 윌로그 답변", "body": """{담당자}님, 문의 주셔서 감사합니다.

{회사명}의 {산업} 영역 콜드체인 모니터링 문의에 대해 영업팀에서 검토 후 답변 드립니다.

윌로그는 KGMP·GDP-K·KOLAS 인증 디바이스(V5C·T70)로 {서비스} 전 구간 실시간 모니터링을 제공합니다.

참고 사례: {사례}
시장 동향: {트렌드}

30분 미팅으로 상세 제안서 드릴 수 있을지 회신 부탁드립니다.

감사합니다.
{발신자}

---
수신거부: {unsubscribe_url}""",
     "change_reason": "초기 버전",
     "metadata": {"body_format": "plain"}},
]


# 템플릿 이름 → id 매핑
tmpl_q = sb.table("email_templates").select("id, name, current_revision").execute()
name_to_id = {t["name"]: t["id"] for t in (tmpl_q.data or [])}

import re

added = 0
for r in REVISIONS:
    tmpl_id = name_to_id.get(r["name"])
    if not tmpl_id:
        print(f"⚠️ 템플릿 없음: {r['name']}")
        continue

    # 이미 존재하면 skip
    exist = sb.table("email_template_revisions").select("id").eq(
        "template_id", tmpl_id
    ).eq("revision_no", r["revision_no"]).execute()
    if exist.data:
        print(f"  ↪ {r['name']} v{r['revision_no']} 이미 존재 — skip")
        continue

    # 사용 변수 추출
    used_vars = list(set(re.findall(r"\{[가-힣A-Za-z_]+\}", r["subject"] + r["body"])))

    sb.table("email_template_revisions").insert({
        "template_id": tmpl_id,
        "revision_no": r["revision_no"],
        "subject": r["subject"],
        "body": r["body"],
        "variables": used_vars,
        "change_reason": r.get("change_reason"),
        "ai_suggested": r.get("ai_suggested", False),
        "metadata": r.get("metadata") or {},
    }).execute()

    # 가장 최신 revision을 current_revision으로
    sb.table("email_templates").update({
        "current_revision": r["revision_no"],
    }).eq("id", tmpl_id).execute()

    print(f"  ✅ {r['name']} v{r['revision_no']} 추가 ({len(used_vars)} 변수)")
    added += 1

print(f"\n✅ {added}건 추가")
