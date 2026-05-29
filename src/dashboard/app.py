"""
A-04 콜드메일 대시보드 (Streamlit)
- 메인: funnel·통계·분포
- 리드 목록
- (단계별 추가)
"""
import os
import sys
import json

# Streamlit 실행 시 프로젝트 루트가 sys.path에 없어 src 모듈 import 실패
# → 명시적으로 추가 (app.py 위치 = src/dashboard, 상위 2단계 = 프로젝트 루트)
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import streamlit as st
import pandas as pd
import plotly.express as px
from dotenv import load_dotenv
from supabase import create_client
from datetime import datetime

# ─────────────────────────────────────────────
# 설정·연결
# ─────────────────────────────────────────────
load_dotenv()

st.set_page_config(
    page_title="A-04 콜드메일 대시보드",
    page_icon="📧",
    layout="wide",
)

@st.cache_resource
def get_supabase():
    return create_client(
        os.getenv("SUPABASE_URL"),
        os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
    )

supabase = get_supabase()

# ─────────────────────────────────────────────
# 데이터 로드
# ─────────────────────────────────────────────
@st.cache_data(ttl=30)
def load_leads():
    res = supabase.table("leads").select(
        "id, source, source_detail, score, stage, sla_deadline, assigned_to, assigned_team_id, created_at, metadata, "
        "persons(name, email, title, language, organization_id, metadata), "
        "organizations(name, name_kr, name_en, country, industry, product_group, stakeholder_type, service_inquiry_type)"
    ).order("score", desc=True).execute()
    return res.data


@st.cache_data(ttl=60)
def load_teams_map():
    res = supabase.table("teams").select("id, name").execute()
    return {t["id"]: t["name"] for t in (res.data or [])}

@st.cache_data(ttl=30)
def load_organizations():
    res = supabase.table("organizations").select("*").execute()
    return res.data

@st.cache_data(ttl=30)
def load_email_events():
    res = supabase.table("email_events").select("*").execute()
    return res.data

@st.cache_data(ttl=30)
def load_guardian_logs():
    res = supabase.table("guardian_logs").select("*").order("occurred_at", desc=True).execute()
    return res.data

@st.cache_data(ttl=30)
def load_hunter_usage():
    month = datetime.now().strftime("%Y-%m")
    res = supabase.table("hunter_usage_log").select("*").eq("month", month).execute()
    return res.data[0] if res.data else {"credits_used": 0, "credits_remaining": 50}

# ─────────────────────────────────────────────
# 검증 종류 메타 (검증 로그 화면용)
# ─────────────────────────────────────────────
CHECK_TYPE_INFO = {
    "hallucination": {
        "label": "할루시네이션 (사실 검증)",
        "category": "🛡 가디언 (AI)",
        "desc": "AI 생성 메일 본문이 공식 콘텐츠 라이브러리에 있는 사실만 인용했는지 **Claude가 직접 판단**. 가짜 통계·없는 인증·과장 수치 차단.",
    },
    "unsubscribe": {
        "label": "수신거부",
        "category": "📋 룰",
        "desc": "`unsubscribes` 테이블 매칭 시 발송 차단. CAN-SPAM·GDPR 준수.",
    },
    "legal": {
        "label": "법적 동의",
        "category": "📋 룰",
        "desc": "외부 발굴 리드 (tavily·hunter) = `needs_review`. 인입 (exhibition·webform 등) = 묵시적 동의 → 통과.",
    },
    "spam": {
        "label": "스팸 패턴",
        "category": "📋 룰",
        "desc": "스팸 키워드·과도한 대문자·링크 5개+ 자동 감지.",
    },
    "domain_safety": {
        "label": "도메인 안전망",
        "category": "📋 룰",
        "desc": "`willogtest-` 도메인이 아니면 차단. 실제 발송 위험 0 보장.",
    },
    "routing": {
        "label": "라우팅",
        "category": "📋 룰",
        "desc": "리드 → 영업 담당 배정 룰 검증.",
    },
    "classification_confidence": {
        "label": "분류 신뢰도",
        "category": "📋 룰 (분류 안전망)",
        "desc": "Classifier 출력 신뢰도 검증. conf<0.5=blocked, 0.5-0.8=needs_review, ≥0.8=passed. 누락·기타 필드 시 검토 권장.",
    },
    "routing_consistency": {
        "label": "라우팅 일관성",
        "category": "📋 룰 (라우팅 안전망)",
        "desc": "리드 단계-팀 배정 일관성 검증. lead·MQL인데 영업 팀 배정 = 원칙 위반 차단. SAL+ 미배정 = 검토 권장.",
    },
}

def info_for(check_type: str) -> dict:
    return CHECK_TYPE_INFO.get(check_type, {
        "label": check_type, "category": "기타", "desc": "정의되지 않은 검증 종류"
    })


# ─────────────────────────────────────────────
# Lead Stage 가이드 — 각 단계의 의미·너처링 관계·다음 액션
# ─────────────────────────────────────────────
STAGE_GUIDE = {
    "potential": {
        "name": "potential (잠재)",
        "score_range": "0-29",
        "meaning": "점수 너무 낮아 너처링 진입 조건 미달. 정보 부족 또는 적합도 낮음.",
        "nurturing": "❌ 보류",
        "actions": [
            "데이터 보강 (Hunter Domain Search·LinkedIn·웹 추가 조사)",
            "외부 발굴 출처 검증",
            "적합도 재평가 → 점수 30 이상 도달 시 lead로 자동 전환",
        ],
    },
    "lead": {
        "name": "lead (리드)",
        "score_range": "30-49",
        "meaning": "기본 적합도 확인됨. 자동 너처링 시작 단계.",
        "nurturing": "✅ 진입 — Step 1 (case_study) 발송 시작",
        "actions": [
            "너처링 시퀀스 자동 진행 (Day 0/3/7/14/21)",
            "행동 시그널 (open/click/reply) 누적 모니터링",
            "점수 50 이상 도달 시 MQL 자동 전환",
        ],
    },
    "MQL": {
        "name": "MQL — Marketing Qualified Lead",
        "score_range": "50-64",
        "meaning": "마케팅 적격. 너처링 캠페인이 가장 활발한 단계.",
        "nurturing": "✅ 진행 중 — SAL로 키우는 자동 캠페인",
        "actions": [
            "너처링 5단계 자동 진행",
            "Step 5 (Day 21)에서 미팅 제안 메일 자동 발송",
            "답장 받으면 자동 SAL 전환·시퀀스 종료",
            "점수 65 이상 도달 시 SAL 자동 전환",
        ],
    },
    "SAL": {
        "name": "SAL — Sales Accepted Lead",
        "score_range": "65-79",
        "meaning": "영업이 직접 검토하기 시작하는 단계. 자동 캠페인 졸업.",
        "nurturing": "🎓 졸업 — 자동 캠페인 종료",
        "actions": [
            "영업 담당이 직접 검토",
            "맞춤 자료 발송 / 첫 통화·이메일 시도",
            "BANT (Budget·Authority·Need·Timeline) 사전 확인",
            "※ 영업 액션 추적은 Pipedrive·CRM에서 관리 (시스템 외)",
        ],
    },
    "SQL": {
        "name": "SQL — Sales Qualified Lead",
        "score_range": "80+",
        "meaning": "구매 의향 확인됨. 즉시 영업 접촉 후보.",
        "nurturing": "🎓 졸업 — 즉시 영업 접촉 단계",
        "actions": [
            "영업 담당 즉시 접촉 (전화·이메일)",
            "미팅 일정 잡기 (Pipedrive·캘린더)",
            "BANT 확정 후 제안서 준비",
            "※ 실제 미팅·통화·계약은 시스템 외 영역. 우리 시스템엔 기록 X",
        ],
    },
    "opp": {
        "name": "Opportunity (기회)",
        "score_range": "-",
        "meaning": "딜 진행 단계. 제안서·협상.",
        "nurturing": "🎓 졸업",
        "actions": [
            "제안서·견적서 발송",
            "협상 진행",
            "Pipedrive 딜 페이지에서 트래킹",
        ],
    },
    "win": {
        "name": "Win (성공)",
        "score_range": "-",
        "meaning": "계약 체결.",
        "nurturing": "🎓 졸업",
        "actions": [
            "계약 발효 / 온보딩",
            "CS팀 인계",
            "고객사 케이스 → content_library 후보",
        ],
    },
    "lost": {
        "name": "Lost (영업 포기)",
        "score_range": "-",
        "meaning": "영업 시도 실패 또는 영업 판단상 포기. 이력은 보존됨.",
        "nurturing": "🚫 종료",
        "actions": [
            "이력 보존 (재시도용)",
            "6개월·1년 후 재너처링 트랙 검토 가능",
            "loss 사유 분석 → 다음 영업 룰 개선",
        ],
    },
}


def stage_info(stage: str) -> dict:
    return STAGE_GUIDE.get(stage, {
        "name": stage, "score_range": "-", "meaning": "정의되지 않은 단계",
        "nurturing": "-", "actions": [],
    })


# ─────────────────────────────────────────────
# 운영 트랙 3분류 — stage 기반
# ─────────────────────────────────────────────
TRACK_COLD = "🧊 콜드 대상"
TRACK_CAMPAIGN = "🌱 캠페인 대상"
TRACK_SALES = "🎯 영업 대상"

def get_track(stage: str, source: str) -> str:
    """리드 운영 트랙 (3분류) — source + stage 결합 룰
    - 영업: stage SAL+ (출처 무관)
    - 콜드: 외부 발굴 (tavily/hunter) + 아직 영업 진입 X
    - 캠페인: 인입 출처 (exhibition/webform/email/pipedrive/manual) + lead/MQL
    """
    if stage in {"SAL", "SQL", "opp", "win"}:
        return TRACK_SALES
    if source in {"tavily", "hunter"}:
        return TRACK_COLD
    if stage in {"lead", "MQL"}:
        return TRACK_CAMPAIGN
    return TRACK_COLD  # potential 등


# ─────────────────────────────────────────────
# 사이드바 — 그룹별 LNB (윌로그 스타일, 외곽선 없음)
# ─────────────────────────────────────────────
NAV_GROUPS = {
    "📋 운영": [
        ("📊 대시보드", "funnel·산업·국가"),
        ("🎯 리드 목록", "리드 CRUD·편집"),
        ("📤 발송 큐", "메일 큐·가디언·발송"),
        ("⏱ SLA 모니터", "응답 임박·초과"),
    ],
    "🔍 수집·분석": [
        ("🔍 비정기 수집", "자연어→Tavily"),
        ("📥 수집 통계", "출처·추세·API"),
        ("📈 콜드메일 메트릭", "오픈·클릭·답장"),
        ("📋 검증 로그", "가디언·룰 검증"),
    ],
    "📚 콘텐츠": [
        ("🗂 템플릿 관리", "메일 형식·리비전"),
        ("📚 콘텐츠 라이브러리", "RAG 인용 자료"),
    ],
}

# 사이드바 button 외곽선 제거 + 들여쓰기 스타일
st.markdown(
    """
    <style>
    section[data-testid="stSidebar"] button {
        border: none !important;
        background-color: transparent !important;
        text-align: left !important;
        font-weight: normal !important;
        padding-left: 0.5rem !important;
        border-radius: 6px !important;
    }
    section[data-testid="stSidebar"] button:hover {
        background-color: rgba(0, 0, 0, 0.05) !important;
    }
    section[data-testid="stSidebar"] button[kind="primary"] {
        background-color: rgba(0, 0, 0, 0.08) !important;
        color: inherit !important;
        font-weight: 600 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "page" not in st.session_state:
    st.session_state.page = "📊 대시보드"

st.sidebar.title("📧 A-04")
st.sidebar.markdown("---")

for group_name, items in NAV_GROUPS.items():
    group_key = f"grp_open_{group_name}"
    if group_key not in st.session_state:
        st.session_state[group_key] = any(st.session_state.page == it[0] for it in items)

    is_open = st.session_state[group_key]
    arrow = "︿" if is_open else "﹀"
    # 그룹 헤더 button (toggle)
    if st.sidebar.button(
        f"**{group_name}**　{arrow}",
        use_container_width=True,
        key=f"hdr_{group_name}",
    ):
        st.session_state[group_key] = not is_open
        st.rerun()

    if is_open:
        for item_name, item_caption in items:
            is_active = (st.session_state.page == item_name)
            if st.sidebar.button(
                f"　　{item_name}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
                key=f"nav_{item_name}",
                help=item_caption,
            ):
                st.session_state.page = item_name
                st.rerun()

page = st.session_state.page

st.sidebar.markdown("---")
if st.sidebar.button("🔄 새로고침", key="refresh_btn"):
    st.cache_data.clear()
    st.rerun()

# ─────────────────────────────────────────────
# 화면 1: 메인 대시보드
# ─────────────────────────────────────────────
if page == "📊 대시보드":
    st.title("📊 A-04 콜드메일 & 리드 수집 대시보드")
    st.caption("Pipedrive 대체 — 영업 funnel·산업·국가 메트릭")

    leads = load_leads()
    orgs = load_organizations()
    events = load_email_events()
    hunter = load_hunter_usage()

    # ── 📖 업무 흐름 위젯 (8단계) ──
    with st.expander("📖 업무 흐름 — 8단계", expanded=True):
        # 단계별 카운트
        cnt_total = len(leads)
        cnt_classified = sum(1 for l in leads if (l.get("metadata") or {}).get("classification"))
        cnt_scored = sum(1 for l in leads if (l.get("score") or 0) > 0)
        cnt_nurture = sum(1 for l in leads if l.get("stage") in ("lead", "MQL"))
        cnt_assigned = sum(1 for l in leads if l.get("stage") in ("SAL", "SQL") and l.get("assigned_team_id"))
        try:
            cnt_draft = supabase.table("email_sent_log").select("id", count="exact").eq("status", "draft").execute().count or 0
        except Exception:
            cnt_draft = 0
        try:
            cnt_validated = supabase.table("guardian_logs").select("id", count="exact").execute().count or 0
        except Exception:
            cnt_validated = 0
        try:
            cnt_sent = supabase.table("email_sent_log").select("id", count="exact").eq("status", "sent").execute().count or 0
        except Exception:
            cnt_sent = 0
        cnt_events = len(events)

        flow_steps = [
            ("① 외부 발굴·박람회·자료 → 리드 수집", "🔍 비정기 수집", cnt_total, "건"),
            ("② Classifier 4차원 자동 분류 (자동)", "🎯 리드 목록", cnt_classified, "건"),
            ("③ Scorer + Lifecycle 점수·단계 (자동)", "🎯 리드 상세", cnt_scored, "건"),
            ("④ lead/MQL → 마케팅 너처링 · SAL+ → 영업 배정", "📤 발송 큐 / 🎯 리드", f"{cnt_nurture}/{cnt_assigned}", "건"),
            ("⑤ Composer 메일 본문 + RAG 인용", "🎯 리드 → 메일 생성", cnt_draft, "draft"),
            ("⑥ 할루시네이션 방지·수신거부·법적·스팸·도메인 안전 (5종 검증)", "📋 검증 로그", cnt_validated, "건"),
            ("⑦ 마케팅 승인 (콜드·너처링) · 영업 승인 (미팅 제안) → 발송 (모킹)", "📤 발송 큐", cnt_sent, "발송"),
            ("⑧ 행동 시그널 누적 → 점수 재계산 → 단계 자동 전환", "📈 콜드메일 메트릭", cnt_events, "이벤트"),
        ]

        for idx, (label, menu, count, unit) in enumerate(flow_steps):
            cols = st.columns([7, 3, 2])
            cols[0].markdown(f"**{label}**")
            cols[1].caption(f"📍 {menu}")
            cols[2].caption(f"• {count} {unit}")
            if idx < len(flow_steps) - 1:
                st.markdown("<div style='color:#888;margin-left:1rem;line-height:0.8'>↓</div>", unsafe_allow_html=True)

        st.markdown("")
        st.caption("📚 지원: 🗂 템플릿 관리 · 📚 콘텐츠 라이브러리　|　📊 모니터링: ⏱ SLA 모니터 · 📥 수집 통계")

    st.markdown("---")

    # ── 핵심 카운트 ──
    col1, col2, col3, col4, col5 = st.columns(5)
    stages = {
        "potential": "잠재",
        "lead": "리드",
        "MQL": "MQL",
        "SAL": "SAL",
        "SQL": "SQL",
    }
    counts = {s: sum(1 for l in leads if l["stage"] == s) for s in stages}

    col1.metric("잠재", counts["potential"])
    col2.metric("리드", counts["lead"])
    col3.metric("MQL", counts["MQL"])
    col4.metric("SAL", counts["SAL"])
    col5.metric("SQL", counts["SQL"])

    st.markdown("---")

    # ── funnel 깔때기 ──
    funnel_data = pd.DataFrame({
        "단계": ["잠재", "리드", "MQL", "SAL", "SQL"],
        "건수": [counts[s] for s in stages],
    })
    fig = px.funnel(funnel_data, x="건수", y="단계",
                    title="영업 funnel (잠재 → SQL)",
                    color="단계")
    st.plotly_chart(fig, use_container_width=True)

    # ── 산업·국가 분포 ──
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("산업 분포")
        if orgs:
            df_orgs = pd.DataFrame(orgs)
            ind_count = df_orgs["industry"].value_counts().reset_index()
            ind_count.columns = ["산업", "회사 수"]
            fig_ind = px.pie(ind_count, values="회사 수", names="산업", hole=0.4)
            st.plotly_chart(fig_ind, use_container_width=True)

    with col_b:
        st.subheader("국가 분포")
        if orgs:
            country_count = df_orgs["country"].value_counts().reset_index()
            country_count.columns = ["국가", "회사 수"]
            fig_cty = px.bar(country_count, x="국가", y="회사 수",
                            color="국가", text="회사 수")
            st.plotly_chart(fig_cty, use_container_width=True)

    # ── 이메일 이벤트 ──
    st.markdown("---")
    st.subheader("📧 이메일 이벤트 (오픈·클릭·답장)")
    if events:
        df_ev = pd.DataFrame(events)
        ev_count = df_ev["event_type"].value_counts().reset_index()
        ev_count.columns = ["이벤트", "건수"]
        col_ev1, col_ev2 = st.columns([2, 1])
        with col_ev1:
            fig_ev = px.bar(ev_count, x="이벤트", y="건수",
                            color="이벤트", text="건수")
            st.plotly_chart(fig_ev, use_container_width=True)
        with col_ev2:
            st.metric("총 이벤트", len(events))
            opens = sum(1 for e in events if e["event_type"] == "open")
            replies = sum(1 for e in events if e["event_type"] == "reply")
            sent_total = max(opens, 1)
            st.metric("오픈율", f"{opens / sent_total * 100:.0f}%")
            st.metric("답장 수", replies)

    # ── 외부 API 사용량 ──
    st.markdown("---")
    st.subheader("🔧 외부 API 사용량")
    col_t, col_h = st.columns(2)
    with col_t:
        # Tavily는 별도 트래킹 없으니 가짜 값
        st.metric("Tavily 사용량 (월)", "0 / 1,000", "0%")
        st.progress(0.0)
    with col_h:
        st.metric(
            "Hunter 사용량 (월)",
            f"{hunter['credits_used']} / 50",
            f"{hunter['credits_used'] / 50 * 100:.0f}%"
        )
        st.progress(hunter['credits_used'] / 50)

# ─────────────────────────────────────────────
# 화면 2: 리드 목록
# ─────────────────────────────────────────────
elif page == "🎯 리드 목록":
    st.title("🎯 리드 목록")

    leads = load_leads()
    events = load_email_events()

    # 리드별 이벤트 집계
    events_by_lead = {}
    for e in events:
        lid = e.get("lead_id")
        if not lid:
            continue
        if lid not in events_by_lead:
            events_by_lead[lid] = {"open": 0, "click": 0, "reply": 0, "last": None, "last_type": None}
        et = e["event_type"]
        if et in events_by_lead[lid]:
            events_by_lead[lid][et] += 1
        if not events_by_lead[lid]["last"] or e["occurred_at"] > events_by_lead[lid]["last"]:
            events_by_lead[lid]["last"] = e["occurred_at"]
            events_by_lead[lid]["last_type"] = et

    TYPE_EMOJI = {"open": "📧 오픈", "click": "🖱 클릭", "reply": "💬 답장", "bounce": "❌ 반송", "unsubscribe": "🚫 구독해지"}

    teams_map = load_teams_map()

    if not leads:
        st.warning("리드 없음")
    else:
        rows = []
        for l in leads:
            p = l.get("persons", {}) or {}
            o = l.get("organizations", {}) or {}
            ev = events_by_lead.get(l["id"], {"open": 0, "click": 0, "reply": 0, "last": None, "last_type": None})
            if ev["last"]:
                last_str = f"{TYPE_EMOJI.get(ev['last_type'], ev['last_type'])} · {ev['last'][:10]}"
            else:
                last_str = "-"
            # 뉴스레터 구독 여부
            person_meta = p.get("metadata") or {}
            newsletter_info = person_meta.get("newsletter") or {}
            is_subscriber = bool(newsletter_info.get("subscribed"))

            # 너처링 상태 (lead.metadata.nurturing 기반)
            lead_meta = l.get("metadata") or {}
            nurt = lead_meta.get("nurturing") or {}
            nurt_step = nurt.get("step", 0)
            nurt_terminated = nurt.get("terminated", False)
            nurt_reason = nurt.get("reason")

            track_now = get_track(l["stage"], l["source"])
            if track_now != "🌱 캠페인 대상":
                nurt_label = "대상 외"
            elif nurt_terminated:
                rmap = {
                    "replied": "🛑 종료 (답장)",
                    "unsubscribed": "🛑 종료 (수신거부)",
                    "stage_up": "🛑 종료 (stage↑)",
                    "sequence_completed": "🛑 종료 (완주)",
                    "lost": "❌ Lost",
                    "paused": "⏸ 비활성",
                }
                nurt_label = rmap.get(nurt_reason, "🛑 종료")
            elif nurt_step == 0:
                nurt_label = "⏸ 시작 전"
            else:
                nurt_label = f"🔄 Step {nurt_step}/5"

            # 분류·라우팅 결과
            classification = lead_meta.get("classification") or {}
            cl_stakeholder = classification.get("stakeholder") or o.get("stakeholder_type") or "-"
            cl_product = classification.get("product_group") or o.get("product_group") or "-"
            cl_needs = classification.get("needs") or lead_meta.get("needs") or []
            cl_needs_str = " · ".join(cl_needs) if cl_needs else "-"
            cl_service = classification.get("service") or o.get("service_inquiry_type") or "-"

            # 배정 팀
            tid_assigned = l.get("assigned_team_id")
            if tid_assigned:
                team_label = teams_map.get(tid_assigned, "?")
            elif l["stage"] in ("potential", "lead", "MQL"):
                team_label = "📭 너처링 단계"
            else:
                team_label = "⚠️ 분류미정"

            rows.append({
                "lead_id": l["id"],  # 행 선택 시 사용 — UI에는 숨김
                "트랙": track_now,
                "단계": l["stage"],
                "점수": l["score"],
                "🌱 너처링": nurt_label,
                "📬 뉴스레터": "구독" if is_subscriber else "-",
                "회사": o.get("name", "-"),
                "담당자": p.get("name", "-"),
                "🏷 이해관계자": cl_stakeholder,
                "🏷 상품군": cl_product,
                "🏷 니즈": cl_needs_str,
                "🏷 서비스": cl_service,
                "🎯 배정 팀": team_label,
                "이메일": p.get("email", "-"),
                "국가": o.get("country", "-"),
                "출처": l["source"],
                "출처 상세": l.get("source_detail", "-"),
                "산업 (raw)": o.get("industry", "-"),  # 참고용 — 표 우측 끝
            })
        df = pd.DataFrame(rows)

        # 필터 — 빈 선택 = 모두 통과
        # 1행: 트랙·단계·너처링·배정 팀
        col1, col2, col5, col_t = st.columns(4)
        # 2행: 국가·이해관계자·상품군·산업 (선택)
        col3, col_st, col_pg, col4 = st.columns(4)
        track_filter = col1.multiselect(
            "트랙",
            df["트랙"].unique().tolist(),
            default=df["트랙"].unique().tolist(),
            placeholder="비우면 모든 트랙",
            help="비우면 모든 트랙",
        )
        stage_filter = col2.multiselect(
            "단계",
            df["단계"].unique().tolist(),
            default=df["단계"].unique().tolist(),
            placeholder="비우면 모든 단계",
            help="비우면 모든 단계",
        )
        country_filter = col3.multiselect(
            "국가",
            df["국가"].unique().tolist(),
            default=df["국가"].unique().tolist(),
            placeholder="비우면 모든 국가",
            help="비우면 모든 국가",
        )
        # 산업 raw 필터는 제거 (상품군 = 표준 분류로 대체)
        # 산업 raw는 리드 상세 "자료 기반 상세 정보" 섹션에서만 확인 가능
        nurturing_filter = col5.multiselect(
            "🌱 너처링",
            df["🌱 너처링"].unique().tolist(),
            default=[],
            placeholder="비우면 모든 너처링 상태",
            help="시작 전 / 진행 중 / 종료 / 대상 외",
        )
        team_filter = col_t.multiselect(
            "🎯 배정 팀",
            df["🎯 배정 팀"].unique().tolist(),
            default=[],
            placeholder="비우면 모든 팀",
            help="Router 자동 배정 결과",
        )
        stakeholder_filter = col_st.multiselect(
            "🏷 이해관계자",
            df["🏷 이해관계자"].unique().tolist(),
            default=[],
            placeholder="비우면 모든 이해관계자",
            help="화주 / 포워더 / 선사 / 인프라사",
        )
        product_filter = col_pg.multiselect(
            "🏷 상품군",
            df["🏷 상품군"].unique().tolist(),
            default=[],
            placeholder="비우면 모든 상품군",
            help="Classifier 분류 결과",
        )

        # 니즈 필터 (다중 — 1개 이상 매칭 시 통과)
        ALL_NEEDS_OPTS = [
            "온도", "습도", "충격", "위치", "파손", "발열", "진동", "기울어짐", "낙하",
            "실시간", "비실시간", "일회용", "다회용",
            "일탈알람", "대시보드", "데이터분석", "고객맞춤", "보험",
        ]
        needs_filter = st.multiselect(
            "🏷 니즈 (다중 매칭 — 선택 니즈 1개 이상 있는 리드)",
            ALL_NEEDS_OPTS,
            default=[],
            placeholder="비우면 모든 니즈 · 화물 모니터링·디바이스·SW 기능·보험",
            help="화물(온도/습도/충격/위치/파손/발열/진동/기울어짐/낙하) · 디바이스(실시간/비실시간/일회용/다회용) · SW(일탈알람/대시보드/데이터분석/고객맞춤) · 보험",
        )

        # 검색 박스 (필터 아래)
        search_query = st.text_input(
            "🔎 검색 (회사·담당자·이메일)",
            placeholder="예: 셀트리온 / 김철수 / @willogtest-",
            help="공백으로 여러 키워드 AND 검색",
        )

        # 필터 적용 — 빈 배열은 모두 통과 (필터 X)
        df_filtered = df.copy()
        if track_filter:
            df_filtered = df_filtered[df_filtered["트랙"].isin(track_filter)]
        if stage_filter:
            df_filtered = df_filtered[df_filtered["단계"].isin(stage_filter)]
        if country_filter:
            df_filtered = df_filtered[df_filtered["국가"].isin(country_filter)]
        # 산업 raw 필터 제거 (상품군 = 표준)
        if nurturing_filter:
            df_filtered = df_filtered[df_filtered["🌱 너처링"].isin(nurturing_filter)]
        if team_filter:
            df_filtered = df_filtered[df_filtered["🎯 배정 팀"].isin(team_filter)]
        if stakeholder_filter:
            df_filtered = df_filtered[df_filtered["🏷 이해관계자"].isin(stakeholder_filter)]
        if product_filter:
            df_filtered = df_filtered[df_filtered["🏷 상품군"].isin(product_filter)]

        # 니즈 필터 (다중 매칭 — 선택한 니즈 1개 이상 있는 리드)
        if needs_filter:
            def _needs_match(needs_str):
                if not needs_str or needs_str == "-":
                    return False
                row_needs = [n.strip() for n in needs_str.split("·")]
                return any(nf in row_needs for nf in needs_filter)
            df_filtered = df_filtered[df_filtered["🏷 니즈"].apply(_needs_match)]

        # 텍스트 검색 (AND 매칭, 회사·담당자·이메일에 포함 여부)
        if search_query and search_query.strip():
            keywords = [k.strip() for k in search_query.split() if k.strip()]
            for kw in keywords:
                kw_lower = kw.lower()
                mask = (
                    df_filtered["회사"].str.lower().str.contains(kw_lower, na=False) |
                    df_filtered["담당자"].str.lower().str.contains(kw_lower, na=False) |
                    df_filtered["이메일"].str.lower().str.contains(kw_lower, na=False)
                )
                df_filtered = df_filtered[mask]

        # ➕ 리드 추가 (수동 등록)
        # 표준 옵션 (편집 폼과 동일)
        _STAKE_OPTS = ["화주", "포워더", "선사", "인프라사", "기타"]
        _PROD_OPTS = [
            "바이오·의약품", "코스메틱", "식품·식자재", "의류", "제지",
            "귀중품·고가화물", "소재·부품·장비", "반도체", "화학", "자동차 부품", "기타",
        ]
        _SVC_OPTS = ["바이오", "차량 관제", "창고 모니터링", "국제운송", "SI·플랫폼 연계", "기타"]

        # 팀 옵션
        _add_teams_res = supabase.table("teams").select("id, name").execute()
        _team_add_choices = [(None, "— 자동 배정 (Router)")] + [
            (t["id"], t["name"]) for t in (_add_teams_res.data or [])
        ]
        _add_team_name_to_id = {label: tid for tid, label in _team_add_choices}

        with st.expander("➕ 새 리드 추가 (수동 등록)", expanded=False):
            with st.form("add_lead_form"):
                auto_classify = st.checkbox(
                    "🤖 자동 분류·배정 (Classifier + Router 호출)",
                    value=False,
                    help="체크 시 아래 분류·배정 필드는 무시되고 저장 후 자동으로 채워짐. 미체크 시 입력값 그대로 저장.",
                )

                st.markdown("**회사 정보**")
                col_a1, col_a2, col_a3 = st.columns(3)
                new_company = col_a1.text_input("회사명 *", placeholder="예: 셀트리온")
                new_domain_input = col_a2.text_input(
                    "도메인 (선택)",
                    placeholder="예: celltrion.com — 자동으로 willogtest- 접두 적용",
                )
                new_country = col_a3.selectbox("국가", ["KR", "US", "JP", "SG", "CN", "VN", "DE", "기타"], index=0)

                st.markdown("**분류 (표준)**")
                col_x1, col_x2 = st.columns(2)
                with col_x1:
                    new_stakeholder = st.selectbox(
                        "🏷 이해관계자",
                        _STAKE_OPTS,
                        index=0,
                    )
                    new_product = st.selectbox(
                        "🏷 상품군",
                        _PROD_OPTS,
                        index=0,
                    )
                with col_x2:
                    new_service = st.selectbox(
                        "🏷 서비스",
                        _SVC_OPTS,
                        index=0,
                    )
                    new_industry = st.text_input(
                        "산업 (raw, 자유)",
                        placeholder="예: 바이오·코스메틱 (자료 원본 텍스트)",
                    )

                st.markdown("**담당자 정보**")
                col_b1, col_b2, col_b3 = st.columns(3)
                new_person_name = col_b1.text_input("담당자명 *", placeholder="예: 김철수")
                new_title = col_b2.text_input("직책", placeholder="예: 물류팀 매니저")
                new_phone = col_b3.text_input("전화", placeholder="010-XXXX-XXXX")

                col_b4, col_b5 = st.columns(2)
                new_email_local = col_b4.text_input("이메일 local part", placeholder="예: chulsoo.kim")
                new_language = col_b5.selectbox("언어", ["ko", "en", "ja", "zh"], index=0)

                st.markdown("**리드 정보**")
                col_c1, col_c2, col_c3 = st.columns(3)
                new_source = col_c1.selectbox(
                    "출처",
                    ["exhibition", "webform", "email", "pipedrive", "tavily", "hunter", "manual"],
                    index=6,
                )
                new_source_detail = col_c2.text_input("출처 상세", placeholder="예: MAT 2026 / 영업팀 직접")
                new_stage = col_c3.selectbox(
                    "초기 단계",
                    ["potential", "lead", "MQL", "SAL", "SQL"],
                    index=1,
                )

                col_c4, col_c5 = st.columns(2)
                new_needs = col_c4.multiselect(
                    "🏷 니즈 (다중)",
                    [
                        "온도", "습도", "충격", "위치", "파손", "발열", "진동", "기울어짐", "낙하",
                        "실시간", "비실시간", "일회용", "다회용",
                        "일탈알람", "대시보드", "데이터분석", "고객맞춤",
                        "보험", "기타",
                    ],
                )
                new_team_label_add = col_c5.selectbox(
                    "🎯 배정 팀",
                    [label for _, label in _team_add_choices],
                    index=0,
                    help="기본 = 자동 배정 (단계 SAL+ 시). 수동 지정 가능.",
                )

                new_memo = st.text_area("메모·니즈 상세", placeholder="고객 니즈·예상 PoC 일정 등", height=80)
                new_newsletter = st.checkbox("📬 뉴스레터 구독자로 등록", value=False)

                submitted = st.form_submit_button("➕ 리드 추가", type="primary")

                if submitted:
                    if not new_company or not new_person_name:
                        st.error("⚠️ 회사명·담당자명은 필수입니다")
                    else:
                        # 도메인 처리 — willogtest- 자동 변환
                        if new_domain_input:
                            dom = new_domain_input.strip()
                            if not dom.startswith("willogtest-"):
                                dom = f"willogtest-{dom}"
                        else:
                            slug = "".join(c for c in new_company.lower() if c.isalnum())[:20] or "manual"
                            dom = f"willogtest-{slug}.kr"

                        # 이메일 처리
                        if new_email_local:
                            email = f"{new_email_local}@{dom}"
                        else:
                            email = f"user@{dom}"

                        try:
                            # 1) organization 생성 — auto_classify면 분류 필드 비움
                            org_payload = {
                                "name": new_company,
                                "domain": dom,
                                "industry": new_industry or None,
                                "country": new_country,
                                "metadata": {"source": "manual_dashboard"},
                            }
                            if not auto_classify:
                                org_payload.update({
                                    "product_group": new_product if new_product != "기타" else None,
                                    "stakeholder_type": new_stakeholder if new_stakeholder != "기타" else None,
                                    "service_inquiry_type": new_service if new_service != "기타" else None,
                                })
                            org_res = supabase.table("organizations").insert(org_payload).execute()
                            org_id = org_res.data[0]["id"]

                            # 2) person 생성
                            person_meta = {"newsletter": {"subscribed": new_newsletter}}
                            person_res = supabase.table("persons").insert({
                                "organization_id": org_id,
                                "name": new_person_name,
                                "email": email,
                                "title": new_title or "담당자",
                                "language": new_language,
                                "phone": new_phone or None,
                                "is_official_email": new_email_local in ("info", "sales", "contact", "hello"),
                                "metadata": person_meta,
                            }).execute()
                            person_id = person_res.data[0]["id"]

                            # 3) lead 생성
                            score_init = {"potential": 25, "lead": 40, "MQL": 55, "SAL": 70, "SQL": 85}.get(new_stage, 40)
                            lead_payload: dict = {
                                "person_id": person_id,
                                "organization_id": org_id,
                                "source": new_source,
                                "source_detail": new_source_detail or "수동 등록",
                                "stage": new_stage,
                                "score": score_init,
                            }
                            if auto_classify:
                                lead_payload["metadata"] = {
                                    "need_detail": new_memo,
                                    "memo": new_memo,
                                    "source": "manual_dashboard",
                                }
                                lead_payload["assigned_team_id"] = None
                            else:
                                manual_classification = {
                                    "stakeholder": new_stakeholder,
                                    "product_group": new_product,
                                    "service": new_service,
                                    "needs": new_needs,
                                    "method": "manual_dashboard",
                                    "confidence": 1.0,
                                    "reasoning": "사용자가 수동 등록 시 직접 입력",
                                }
                                lead_payload["metadata"] = {
                                    "needs": new_needs,
                                    "need_detail": new_memo,
                                    "memo": new_memo,
                                    "source": "manual_dashboard",
                                    "classification": manual_classification,
                                }
                                lead_payload["assigned_team_id"] = _add_team_name_to_id.get(new_team_label_add)

                            lead_insert_res = supabase.table("leads").insert(lead_payload).execute()
                            new_lead_id = lead_insert_res.data[0]["id"]

                            # 4) 자동 분류·배정 (체크 시)
                            auto_msg = ""
                            if auto_classify:
                                from src.agents.classifier import classify_lead as _classify
                                cls = _classify(new_lead_id, verbose=False, record=True)
                                cls_summary = (
                                    f"{cls.get('stakeholder', '?')}·"
                                    f"{cls.get('product_group', '?')}·"
                                    f"{cls.get('service', '?')}"
                                )
                                if new_stage in ("SAL", "SQL", "opp", "win"):
                                    from src.agents.router import route_lead as _route
                                    rt = _route(new_lead_id, verbose=False, record=True)
                                    auto_msg = (
                                        f"\n\n🤖 자동 분류·배정 완료\n"
                                        f"- 분류: {cls_summary}\n"
                                        f"- 배정 팀: {rt.get('team') or '⚠️ 분류미정'}"
                                    )
                                else:
                                    auto_msg = (
                                        f"\n\n🤖 자동 분류 완료\n"
                                        f"- 분류: {cls_summary}\n"
                                        f"- 배정: 단계 `{new_stage}` = 너처링 영역 (라우팅 X, SAL 진입 시 자동)"
                                    )

                            st.cache_data.clear()
                            st.success(f"✅ 리드 추가됨: **{new_company} - {new_person_name}** ({new_stage} · {score_init}점){auto_msg}")
                            st.info(f"이메일: {email} / 도메인: {dom}")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ 추가 실패: {e}")

        st.caption(f"{len(df_filtered)} 건 — 행을 클릭하면 하단에 상세가 표시됨")

        selection = st.dataframe(
            df_filtered,
            use_container_width=True,
            height=500,
            selection_mode="single-row",
            on_select="rerun",
            column_config={"lead_id": None},  # lead_id 컬럼 숨김
            key="lead_table",
        )

        # ─────────────────────────────────────────────
        # 선택 리드 상세 패널
        # ─────────────────────────────────────────────
        st.markdown("---")
        st.subheader("🔍 선택 리드 상세")

        from src.agents.lead_scorer import compute_only

        # 행 선택됨 → 그 lead_id / 안 됨 → 첫 행 (기본)
        if selection.selection.rows:
            idx = selection.selection.rows[0]
            selected_row = df_filtered.iloc[idx]
            selected_id = selected_row["lead_id"]
            st.success(f"선택됨: **{selected_row['회사']} - {selected_row['담당자']}** ({selected_row['점수']}점 · {selected_row['단계']})")
        elif len(df_filtered) > 0:
            selected_id = df_filtered.iloc[0]["lead_id"]
            st.info("👆 위 표에서 행을 클릭하면 다른 리드 상세 표시. (현재 = 첫 행 기준)")
        else:
            selected_id = None

        result = compute_only(selected_id) if selected_id else {}

        if result:
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"#### 📊 Fit 점수 ({result['fit_score']}/70)")
                for line in result["fit_breakdown"]:
                    st.markdown(f"- {line}")
            with col_b:
                st.markdown(f"#### 🎯 행동 점수 ({result['behavior_score']}/30)")
                for line in result["behavior_breakdown"]:
                    st.markdown(f"- {line}")
            st.markdown(f"### 총점 {result['total']} → stage **{result['stage']}**")

        # 행동 이벤트 타임라인
        st.markdown("#### 📜 행동 이벤트 타임라인")
        my_events = [e for e in events if e.get("lead_id") == selected_id]
        my_events.sort(key=lambda e: e["occurred_at"], reverse=True)
        if my_events:
            ev_df = pd.DataFrame([
                {
                    "시각": e["occurred_at"][:19].replace("T", " "),
                    "종류": TYPE_EMOJI.get(e["event_type"], e["event_type"]),
                }
                for e in my_events[:20]
            ])
            st.dataframe(ev_df, use_container_width=True, hide_index=True)
        else:
            st.info("이벤트 없음")

        # ─────────────────────────────────────────────
        # 현재 단계 안내 (왜 이 단계인지 + 다음 액션)
        # ─────────────────────────────────────────────
        st.markdown("#### 📍 현재 단계 안내")

        current_stage_for_guide = None
        # selected_lead 정보에서 stage·score 가져오기
        stage_meta_res = supabase.table("leads").select("stage, score").eq("id", selected_id).execute()
        if stage_meta_res.data:
            current_stage_for_guide = stage_meta_res.data[0]["stage"]
            cur_score = stage_meta_res.data[0]["score"]

        sg = stage_info(current_stage_for_guide) if current_stage_for_guide else {}
        if sg:
            col_g1, col_g2 = st.columns([1, 1])
            with col_g1:
                st.markdown(f"##### {sg['name']}")
                st.caption(f"점수 범위 **{sg['score_range']}** · 현재 점수 **{cur_score}점**")
                st.markdown(f"**의미**: {sg.get('meaning', '-')}")
                st.markdown(f"**너처링 상태**: {sg.get('nurturing', '-')}")
            with col_g2:
                st.markdown("**🎯 다음에 해야 할 액션**")
                for action in sg.get("actions", []):
                    st.markdown(f"- {action}")

        # 전체 단계 가이드
        with st.expander("📚 전체 단계·너처링 가이드 (참고용 펼치기)", expanded=False):
            st.markdown(
                "**Stage 흐름:**\n"
                "`potential` → `lead` → `MQL` → `SAL` → `SQL` → `opp` → `win`\n\n"
                "**스코어링** = 점수 기반 단계 자동 분류 (이 시스템)\n"
                "**너처링** = `lead`·`MQL`만 자동 캠페인 (이 시스템)\n"
                "**SAL+** = 영업 사람 액션 (Pipedrive·CRM·캘린더 — 시스템 외)"
            )
            st.markdown("---")
            for stage_key, info in STAGE_GUIDE.items():
                st.markdown(f"**{info['name']}** · 점수 {info['score_range']}")
                st.markdown(f"&nbsp;&nbsp;&nbsp;**의미**: {info['meaning']}")
                st.markdown(f"&nbsp;&nbsp;&nbsp;**너처링**: {info['nurturing']}")
                st.markdown(f"&nbsp;&nbsp;&nbsp;**액션**:")
                for a in info["actions"]:
                    st.markdown(f"&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;- {a}")
                st.markdown("")

        # 너처링 시퀀스 상태
        st.markdown("#### 📅 너처링 시퀀스 상태")

        SEQUENCE_DEF = [
            ("Step 1", "Day 0",  "case_study (동종업계 사례)"),
            ("Step 2", "Day 3",  "trend (시장 인사이트)"),
            ("Step 3", "Day 7",  "new_feature (신규 기능)"),
            ("Step 4", "Day 14", "case_study (사회적 증명)"),
            ("Step 5", "Day 21", "meeting_proposal (미팅 제안)"),
        ]

        meta_res = supabase.table("leads").select("metadata, stage").eq("id", selected_id).execute()
        if meta_res.data:
            meta = meta_res.data[0].get("metadata") or {}
            nurturing = meta.get("nurturing") or {}
            current_stage = meta_res.data[0].get("stage")

            current_step = nurturing.get("step", 0)
            last_sent = nurturing.get("last_sent_at")
            terminated = nurturing.get("terminated", False)
            reason = nurturing.get("reason")

            is_target_stage = current_stage in {"lead", "MQL"}
            has_been_in_sequence = current_step > 0  # 한 번이라도 시퀀스 진입한 적 있나

            # ─── 케이스별 표시 분기 ───
            if not is_target_stage and not has_been_in_sequence:
                # 케이스 A: 너처링 대상 외 + 한 번도 진입 안 함
                # → 표 숨김. 명확한 안내만.
                st.info(
                    f"**이 리드는 자동 너처링 캠페인 대상이 아닙니다.**\n\n"
                    f"- 현재 stage = `{current_stage}` (점수 기반 자동 분류 결과)\n"
                    f"- 자동 너처링 캠페인 대상 = `lead`·`MQL` 단계만\n"
                    f"- `{current_stage}` 단계는 영업이 직접 접촉하는 단계 → 위 **현재 단계 안내**의 액션 참고"
                )
                with st.expander("📅 (참고) 너처링 시퀀스 5단계 구조 펼치기", expanded=False):
                    st.caption("이 리드는 이 시퀀스 대상이 아니지만 구조 참고용.")
                    ref_rows = [
                        {"단계": name, "일정": day, "콘텐츠": desc}
                        for name, day, desc in SEQUENCE_DEF
                    ]
                    st.dataframe(pd.DataFrame(ref_rows), use_container_width=True, hide_index=True)

            else:
                # 케이스 B/C: 너처링 대상 OR 과거에 진입한 적 있음 → 표 정상 표시
                col_n1, col_n2, col_n3 = st.columns(3)
                with col_n1:
                    if terminated:
                        reason_label = {
                            "replied": "💬 답장 받음",
                            "unsubscribed": "🚫 수신거부",
                            "stage_up": "📈 stage 상승",
                            "sequence_completed": "✅ 시퀀스 완료",
                        }.get(reason, reason or "-")
                        st.metric("상태", "종료", reason_label)
                    elif has_been_in_sequence and not is_target_stage:
                        st.metric("상태", "졸업 (대상 외)", f"현재 stage = {current_stage}")
                    else:
                        st.metric("상태", "진행 중" if current_step > 0 else "시작 전")

                with col_n2:
                    st.metric("현재 Step", f"{current_step} / {len(SEQUENCE_DEF)}")

                with col_n3:
                    if last_sent:
                        st.metric("마지막 발송", last_sent[:10])
                    else:
                        st.metric("마지막 발송", "-")

                # 시퀀스 진행도 표
                seq_rows = []
                for i, (name, day, desc) in enumerate(SEQUENCE_DEF):
                    step_no = i + 1
                    if terminated and step_no > current_step:
                        status = "⏹ 종료됨"
                    elif step_no <= current_step:
                        status = "✅ 완료"
                    elif step_no == current_step + 1 and not terminated and is_target_stage:
                        status = "🔜 다음"
                    else:
                        status = "⏸ 대기"
                    seq_rows.append({"단계": name, "일정": day, "콘텐츠": desc, "상태": status})

                st.dataframe(pd.DataFrame(seq_rows), use_container_width=True, hide_index=True)

                if terminated and reason:
                    reason_msg = {
                        "replied": "답장 받음 → 자동 SAL 전환 권장. 영업 즉시 검토.",
                        "unsubscribed": "수신거부 → 발송 영구 중단.",
                        "stage_up": "점수 상승으로 SAL/SQL 자동 전환 → 너처링 졸업.",
                        "sequence_completed": "5단계 모두 발송 완료. 효과 없을 시 6개월 후 재시도 또는 archive.",
                    }.get(reason, "")
                    st.info(f"📝 종료 사유: **{reason}** — {reason_msg}")
        else:
            st.caption("너처링 상태 없음")

        # ─────────────────────────────────────────────
        # 📋 자료 기반 상세 정보 (read 표시)
        # ─────────────────────────────────────────────
        st.markdown("---")
        st.markdown("#### 📋 자료 기반 상세 정보")

        meta_for_display_res = supabase.table("leads").select(
            "metadata, organizations(industry, product_group, stakeholder_type, hs_code, country)"
        ).eq("id", selected_id).execute()
        _meta = (meta_for_display_res.data[0].get("metadata") if meta_for_display_res.data else {}) or {}
        _org = (meta_for_display_res.data[0].get("organizations") if meta_for_display_res.data else {}) or {}

        # 회사·산업 (organizations 기반)
        col_d1, col_d2, col_d3 = st.columns(3)
        col_d1.markdown(f"**산업**: {_org.get('industry') or '-'}")
        col_d2.markdown(f"**상품군**: {_org.get('product_group') or _meta.get('product_group_main') or '-'}")
        col_d3.markdown(f"**이해관계자**: {_org.get('stakeholder_type') or '-'}")

        col_d4, col_d5, col_d6 = st.columns(3)
        col_d4.markdown(f"**HS CODE**: {_org.get('hs_code') or '-'}")
        col_d5.markdown(f"**고객 종류**: {_meta.get('customer_type') or '-'}")
        col_d6.markdown(f"**수출입 취급물**: {_meta.get('trade_item') or '-'}")

        # 자료 메타
        if _meta.get("purpose"):
            st.markdown(f"**🎯 목적**: {_meta['purpose']}")
        if _meta.get("interest_product"):
            st.markdown(f"**🔍 관심 제품**: {_meta['interest_product']}")
        if _meta.get("involvement_level"):
            st.markdown(f"**🌡 관여도**: {_meta['involvement_level']}")
        if _meta.get("customer_trait"):
            st.markdown(f"**📌 고객 특징**: {_meta['customer_trait']}")
        if _meta.get("additional_request"):
            st.markdown(f"**📨 추가 요청 사항**: {_meta['additional_request']}")
        if _meta.get("source_sheet"):
            st.caption(f"📂 자료 출처 시트: `{_meta['source_sheet']}`")

        # 영업 진행 정보 (영업 파이프라인 시트 기반)
        if _meta.get("in_pipeline") or _meta.get("probability") or _meta.get("deal_value"):
            st.markdown("##### 💼 영업 진행 정보")
            col_p1, col_p2, col_p3 = st.columns(3)
            col_p1.metric("가능성", f"{_meta.get('probability') or '-'}%" if _meta.get("probability") else "-")
            col_p2.metric("예상 수주", _meta.get("deal_value") or "-")
            col_p3.metric("계약 월", _meta.get("expected_close_month") or "-")

            col_p4, col_p5, col_p6 = st.columns(3)
            col_p4.markdown(f"**진행 현황**: {_meta.get('deal_status') or '-'}")
            col_p5.markdown(f"**영업 담당 배정**: {'✅' if _meta.get('sales_owner_assigned') else '-'}")
            col_p6.markdown(f"**SQL 전환**: {_meta.get('sql_converted') or '-'}")

            if _meta.get("biz_division"):
                st.markdown(f"**영업 구분**: {_meta['biz_division']}")

        # 회의록
        if _meta.get("has_meeting_notes"):
            st.markdown(f"**📓 미팅 회의록**: [내부 링크]({_meta.get('meeting_notes_url', '#')})")

        # 🎯 영업팀 배정 (Router 결과)
        route_res = supabase.table("leads").select(
            "assigned_team_id, assigned_at, stage"
        ).eq("id", selected_id).execute()
        if route_res.data:
            tid_assigned = route_res.data[0].get("assigned_team_id")
            assigned_at = route_res.data[0].get("assigned_at")
            current_stage_r = route_res.data[0].get("stage", "")

            if tid_assigned:
                tres = supabase.table("teams").select("name, metadata").eq("id", tid_assigned).execute()
                team_name_assigned = tres.data[0]["name"] if tres.data else "?"
                team_role = (tres.data[0].get("metadata") or {}).get("role", "") if tres.data else ""
            elif assigned_at:
                # 미배정 — stage로 구분
                if current_stage_r in ("potential", "lead", "MQL"):
                    team_name_assigned = "📭 영업 배정 대상 외"
                    team_role = f"너처링·캠페인 영역 (stage `{current_stage_r}`) — SAL 진입 시 자동 배정"
                else:
                    team_name_assigned = "⚠️ 분류미정 (수동 검토)"
                    team_role = "Router 자동 배정 불가 — SI·다중 니즈 등"
            else:
                team_name_assigned = None
                team_role = ""

            # 라우팅 사유 (최근 guardian_log routing)
            rt_log = supabase.table("guardian_logs").select("reasoning, confidence").eq(
                "target_type", "routing"
            ).eq("target_id", selected_id).order("occurred_at", desc=True).limit(1).execute()
            rt_reason = rt_log.data[0].get("reasoning") if rt_log.data else ""
            rt_conf = rt_log.data[0].get("confidence") if rt_log.data else None

            if team_name_assigned:
                st.markdown("---")
                st.markdown("##### 🎯 영업팀 배정 (Router 에이전트)")
                col_rt1, col_rt2 = st.columns(2)
                col_rt1.markdown(f"**배정 팀**\n\n{team_name_assigned}")
                col_rt2.markdown(f"**배정 시각**\n\n{assigned_at[:19].replace('T', ' ') if assigned_at else '-'}")
                if team_role:
                    st.caption(f"역할: {team_role}")
                if rt_reason:
                    conf_str = f" (신뢰도 {rt_conf:.2f})" if rt_conf else ""
                    st.caption(f"💭 사유: {rt_reason}{conf_str}")

        # 🏷 자동 분류 (Classifier 결과)
        classification = _meta.get("classification") or {}
        if classification:
            st.markdown("---")
            st.markdown("##### 🏷 자동 분류 (Classifier 에이전트 결과)")
            col_cl1, col_cl2, col_cl3, col_cl4 = st.columns(4)
            col_cl1.markdown(f"**이해관계자**\n\n{classification.get('stakeholder', '-')}")
            col_cl2.markdown(f"**상품군**\n\n{classification.get('product_group', '-')}")
            col_cl3.markdown(f"**니즈**\n\n{' · '.join(classification.get('needs', [])) or '-'}")
            col_cl4.markdown(f"**서비스**\n\n{classification.get('service', '-')}")

            conf = classification.get("confidence", 0)
            method_label = {"claude_hybrid": "🤖 룰 + Claude", "rule_only": "📐 룰만"}.get(
                classification.get("method"), classification.get("method", "-")
            )
            conf_emoji = "🟢" if conf >= 0.8 else ("🟡" if conf >= 0.6 else "🔴")
            st.caption(f"{conf_emoji} 신뢰도 {conf:.2f} · 분류 방법: {method_label}")
            if classification.get("reasoning"):
                st.caption(f"💭 사유: {classification['reasoning'][:200]}")

        # ─────────────────────────────────────────────
        # 📝 메모·니즈 편집 (CRM-like)
        # ─────────────────────────────────────────────
        st.markdown("---")
        st.markdown("#### 📝 메모·니즈 편집")

        lead_full_res = supabase.table("leads").select(
            "metadata, stage, persons(metadata)"
        ).eq("id", selected_id).execute()
        current_meta = (lead_full_res.data[0].get("metadata") if lead_full_res.data else {}) or {}
        current_stage = lead_full_res.data[0].get("stage") if lead_full_res.data else "lead"
        person_meta = ((lead_full_res.data[0].get("persons") or {}).get("metadata") if lead_full_res.data else {}) or {}

        NEEDS_OPTIONS = [
            # 화물 모니터링
            "온도", "습도", "충격", "위치", "파손", "발열", "진동", "기울어짐", "낙하",
            # 디바이스 선호
            "실시간", "비실시간", "일회용", "다회용",
            # SW 기능
            "일탈알람", "대시보드", "데이터분석", "고객맞춤",
            # 보험
            "보험",
            "기타",
        ]
        STAGE_OPTIONS = ["potential", "lead", "MQL", "SAL", "SQL", "opp", "win", "lost"]
        STAKEHOLDER_OPTIONS = ["화주", "포워더", "선사", "인프라사", "기타"]
        PRODUCT_OPTIONS = [
            "바이오·의약품", "코스메틱", "식품·식자재", "의류", "제지",
            "귀중품·고가화물", "소재·부품·장비", "반도체", "화학", "자동차 부품", "기타",
        ]
        SERVICE_OPTIONS = ["바이오", "차량 관제", "창고 모니터링", "국제운송", "SI·플랫폼 연계", "기타"]

        # organization·classification 현재 값 가져오기
        org_full_res = supabase.table("leads").select(
            "organization_id, organizations(industry, product_group, stakeholder_type, service_inquiry_type)"
        ).eq("id", selected_id).execute()
        org_now = (org_full_res.data[0].get("organizations") if org_full_res.data else {}) or {}
        org_id_now = org_full_res.data[0].get("organization_id") if org_full_res.data else None
        classification_now = current_meta.get("classification") or {}

        # 팀 옵션 (None 포함)
        all_teams_res = supabase.table("teams").select("id, name").execute()
        team_choices = [(None, "— 미배정 (분류미정)")] + [
            (t["id"], t["name"]) for t in (all_teams_res.data or [])
        ]
        team_name_to_id = {label: tid for tid, label in team_choices}
        team_id_to_label = {tid: label for tid, label in team_choices}

        # 현재 배정 팀
        current_team_id = supabase.table("leads").select("assigned_team_id").eq(
            "id", selected_id
        ).execute().data[0].get("assigned_team_id")
        current_team_label = team_id_to_label.get(current_team_id, "— 미배정 (분류미정)")

        with st.form(f"edit_lead_form_{selected_id}"):
            st.markdown("**기본 정보**")
            new_memo = st.text_area(
                "메모·니즈 상세",
                value=current_meta.get("memo") or current_meta.get("need_detail", ""),
                height=120,
                help="자료에서 가져온 메모. 수정·추가 가능.",
            )
            new_next_action = st.text_input(
                "다음 액션",
                value=current_meta.get("next_action", ""),
                help="예: 6월 3일 PoC 시작 / 영업 담당 미팅 잡기 / 자료 발송",
            )

            st.markdown("**분류 (Classifier 결과 — 수동 덮어쓰기 가능)**")
            col_e1, col_e2 = st.columns(2)
            with col_e1:
                cur_stake = classification_now.get("stakeholder") or org_now.get("stakeholder_type") or "기타"
                new_stakeholder = st.selectbox(
                    "🏷 이해관계자",
                    STAKEHOLDER_OPTIONS,
                    index=STAKEHOLDER_OPTIONS.index(cur_stake) if cur_stake in STAKEHOLDER_OPTIONS else 4,
                )
                cur_product = classification_now.get("product_group") or org_now.get("product_group") or "기타"
                new_product = st.selectbox(
                    "🏷 상품군",
                    PRODUCT_OPTIONS,
                    index=PRODUCT_OPTIONS.index(cur_product) if cur_product in PRODUCT_OPTIONS else 10,
                )
            with col_e2:
                cur_service = classification_now.get("service") or org_now.get("service_inquiry_type") or "기타"
                new_service = st.selectbox(
                    "🏷 서비스",
                    SERVICE_OPTIONS,
                    index=SERVICE_OPTIONS.index(cur_service) if cur_service in SERVICE_OPTIONS else 4,
                )
                new_industry_raw = st.text_input(
                    "산업 (raw, 자유 텍스트)",
                    value=org_now.get("industry", ""),
                    help="자료 원본 값. 자유 텍스트.",
                )
            new_needs = st.multiselect(
                "🏷 니즈 (다중 선택)",
                NEEDS_OPTIONS,
                default=[n for n in (classification_now.get("needs") or current_meta.get("needs") or []) if n in NEEDS_OPTIONS],
            )

            st.markdown("**단계·배정·뉴스레터**")
            col_f1, col_f2 = st.columns(2)
            with col_f1:
                new_stage = st.selectbox(
                    "단계 수동 변경",
                    STAGE_OPTIONS,
                    index=STAGE_OPTIONS.index(current_stage) if current_stage in STAGE_OPTIONS else 1,
                    help="자동 계산 결과를 수동으로 덮어쓸 수 있음",
                )
                new_team_label = st.selectbox(
                    "🎯 배정 팀",
                    [label for _, label in team_choices],
                    index=[label for _, label in team_choices].index(current_team_label)
                    if current_team_label in [label for _, label in team_choices] else 0,
                    help="Router 자동 배정 결과. 수동 변경 가능.",
                )
            with col_f2:
                newsletter_default = bool((person_meta.get("newsletter") or {}).get("subscribed"))
                new_newsletter = st.checkbox(
                    "📬 뉴스레터 구독",
                    value=newsletter_default,
                )

            save_btn = st.form_submit_button("💾 저장", type="primary")

            if save_btn:
                # 1) leads.metadata 갱신 (memo·next_action·needs·classification)
                updated_classification = {
                    **(current_meta.get("classification") or {}),
                    "stakeholder": new_stakeholder,
                    "product_group": new_product,
                    "service": new_service,
                    "needs": new_needs,
                    "method": "manual_override",
                    "reasoning": "사용자 수동 편집",
                }
                updated_meta = {
                    **current_meta,
                    "memo": new_memo,
                    "needs": new_needs,
                    "next_action": new_next_action,
                    "classification": updated_classification,
                }
                lead_update = {
                    "metadata": updated_meta,
                    "stage": new_stage,
                    "assigned_team_id": team_name_to_id.get(new_team_label),
                }
                supabase.table("leads").update(lead_update).eq("id", selected_id).execute()

                # 2) organizations 갱신 (industry·product_group·stakeholder_type·service)
                if org_id_now:
                    supabase.table("organizations").update({
                        "industry": new_industry_raw or None,
                        "product_group": new_product if new_product != "기타" else None,
                        "stakeholder_type": new_stakeholder if new_stakeholder != "기타" else None,
                        "service_inquiry_type": new_service if new_service != "기타" else None,
                    }).eq("id", org_id_now).execute()

                # 3) persons.metadata.newsletter 갱신
                lead_for_pid = supabase.table("leads").select("person_id").eq("id", selected_id).execute()
                if lead_for_pid.data:
                    pid = lead_for_pid.data[0]["person_id"]
                    p_res = supabase.table("persons").select("metadata").eq("id", pid).execute()
                    p_meta = (p_res.data[0].get("metadata") if p_res.data else {}) or {}
                    p_meta["newsletter"] = {
                        "subscribed": new_newsletter,
                        "subscribed_at": (p_meta.get("newsletter") or {}).get("subscribed_at"),
                    }
                    supabase.table("persons").update({"metadata": p_meta}).eq("id", pid).execute()

                st.cache_data.clear()
                st.success("✅ 저장됨 (분류·배정·메모 모두 반영)")
                st.rerun()

        # 📨 메일 생성 (Claude / 템플릿 직접)
        st.markdown("---")
        st.markdown("##### 📨 메일 생성")
        col_g1, col_g2 = st.columns([2, 3])
        with col_g1:
            compose_mode = st.radio(
                "생성 방식",
                ["🤖 Claude (자동 생성)", "🗂 템플릿 직접 (변수만 치환)"],
                horizontal=False,
                key=f"compose_mode_{selected_id}",
                help="Claude = 매번 새 본문 / 템플릿 직접 = 디자인 일관성 (뉴스레터·자료)",
            )
            mode_value = "template" if compose_mode.startswith("🗂") else "claude"
        with col_g2:
            template_id_pick = None
            if mode_value == "template":
                all_tmpls = supabase.table("email_templates").select(
                    "id, name, type, language"
                ).eq("status", "active").execute().data or []
                tmpl_choices = [(t["id"], f"#{t['id']} {t['name']} ({t['type']}·{t['language']})") for t in all_tmpls]
                if tmpl_choices:
                    pick_idx = st.selectbox(
                        "템플릿 선택",
                        options=range(len(tmpl_choices)),
                        format_func=lambda i: tmpl_choices[i][1],
                        key=f"tmpl_pick_{selected_id}",
                    )
                    template_id_pick = tmpl_choices[pick_idx][0]
            else:
                st.caption(
                    "🤖 Claude가 리드 정보·콘텐츠 라이브러리·템플릿 참고해서 새 본문 작성. "
                    "1:1 맞춤화 우선."
                )

        if st.button("📨 메일 생성", key=f"compose_btn_{selected_id}", type="primary", use_container_width=True):
            try:
                from src.agents.email_composer import compose_email as _compose
                with st.spinner(f"메일 생성 중 ({mode_value})..."):
                    result = _compose(selected_id, mode=mode_value, template_id=template_id_pick)
                st.cache_data.clear()
                st.success(f"✅ 메일 드래프트 저장됨 — `{mode_value}` 모드")
                st.info(f"📤 발송 큐 메뉴에서 가디언 검증·승인·발송 진행")
                with st.expander("📄 본문 미리보기", expanded=True):
                    st.markdown(f"**제목**: {result['subject']}")
                    if "<table" in result["body"].lower() or "<div" in result["body"].lower():
                        import streamlit.components.v1 as components
                        components.html(result["body"], height=500, scrolling=True)
                    else:
                        st.text(result["body"])
            except Exception as e:
                st.error(f"❌ 생성 실패: {e}")

        # 너처링 종료 / 비활성화 (영업이 사람으로 결정)
        st.markdown("---")
        st.markdown("##### 너처링 종료·비활성화")
        col_lost, col_pause = st.columns(2)
        with col_lost:
            if st.button("❌ Lost (영업 포기)", key=f"lost_{selected_id}", use_container_width=True):
                nurt_state = current_meta.get("nurturing", {}) or {}
                nurt_state["terminated"] = True
                nurt_state["reason"] = "lost"
                updated_meta = {**current_meta, "nurturing": nurt_state}
                supabase.table("leads").update({
                    "metadata": updated_meta,
                    "stage": "lost",
                }).eq("id", selected_id).execute()
                st.cache_data.clear()
                st.success("❌ Lost 처리됨")
                st.rerun()
        with col_pause:
            if st.button("⏸ 비활성화 (보류)", key=f"pause_{selected_id}", use_container_width=True):
                nurt_state = current_meta.get("nurturing", {}) or {}
                nurt_state["terminated"] = True
                nurt_state["reason"] = "paused"
                updated_meta = {**current_meta, "nurturing": nurt_state}
                supabase.table("leads").update({
                    "metadata": updated_meta,
                }).eq("id", selected_id).execute()
                st.cache_data.clear()
                st.success("⏸ 비활성화됨")
                st.rerun()

        st.caption("Lost·비활성화 = 너처링·캠페인 즉시 중단. 데이터는 보존됨 (이력·재시도 가능)")

        # 삭제 버튼 (영구 삭제, 위험)
        with st.expander("🗑️ 리드 영구 삭제 (위험·관리자용)"):
            st.warning("⚠️ 이 리드를 영구 삭제합니다. 이력·메모 모두 사라지고 복구 불가.")
            st.caption("일반 영업 액션은 Loss·비활성화를 사용하세요.")
            confirm = st.checkbox("정말 영구 삭제할까요?", key=f"del_confirm_{selected_id}")
            if st.button("🗑️ 영구 삭제 실행", disabled=not confirm, key=f"del_btn_{selected_id}"):
                supabase.table("leads").delete().eq("id", selected_id).execute()
                st.cache_data.clear()
                st.success("🗑️ 리드 영구 삭제됨")
                st.rerun()

        # 점수 변화 이력
        st.markdown("---")
        st.markdown("#### 📈 점수 변화 이력")
        history_res = supabase.table("lead_score_history").select("*").eq(
            "lead_id", selected_id
        ).order("scored_at", desc=True).limit(10).execute()
        if history_res.data:
            hist_df = pd.DataFrame([
                {
                    "시각": h["scored_at"][:19].replace("T", " "),
                    "delta": h["delta"],
                    "새 점수": h["new_score"],
                    "사유": (h["reason"] or "-")[:150],
                }
                for h in history_res.data
            ])
            st.dataframe(hist_df, use_container_width=True, hide_index=True)
        else:
            st.info("점수 변화 이력 없음")

# ─────────────────────────────────────────────
# 화면: 비정기 수집 (Tavily + Hunter)
# ─────────────────────────────────────────────
elif page == "🔍 비정기 수집":
    st.title("🔍 비정기 리드 수집")
    st.caption("자연어 한 줄로 Tavily 검색 + Claude 분석 + Hunter 이메일 추출 → DB 자동 저장")

    # API 사용량 (상단)
    hunter = load_hunter_usage()
    col_h1, col_h2, col_h3 = st.columns(3)
    col_h1.metric("Tavily (월)", "1,000 무료", "잔여 별도 추적 X")
    col_h2.metric(
        "Hunter (월)",
        f"{hunter['credits_used']} / 25",
        f"잔여 {hunter['credits_remaining']}",
        delta_color="inverse",
    )
    col_h3.metric("Claude", "Team 플랜", "subprocess Headless")

    st.markdown("---")

    # 수집 폼
    with st.form("collect_form"):
        st.markdown("#### 발굴 조건")

        query = st.text_input(
            "🔎 검색 쿼리 (자연어)",
            placeholder="예: Korea bio cold chain pharmaceutical companies / Japan logistics forwarders",
            help="영문이 Tavily 정확도 ↑. Claude가 결과에서 회사·산업·국가 자동 추출",
        )

        col_a, col_b, col_c = st.columns(3)
        max_companies = col_a.number_input(
            "최대 회사 수", 1, 5, 3,
            help="Hunter credit 보호 위해 최대 5",
        )
        emails_per_company = col_b.number_input(
            "회사당 이메일 수", 1, 5, 2,
            help="Hunter Domain Search limit",
        )
        use_hunter = col_c.checkbox(
            "Hunter 이메일 추출",
            value=False,
            help=(
                "⚠️ Hunter Domain Search 1 credit/회사 소비\n\n"
                "⚖️ 법적 이슈 주의:\n"
                "- 외부 발굴로 자동 추출한 이메일은 본인 동의 없이 수집된 정보\n"
                "- GDPR (EU) · CAN-SPAM (US) · KISA 정보통신망법 (KR) 위반 위험\n"
                "- 실제 발송 전 영업 담당이 사람 검토 권장 (가디언 `legal` 룰이 needs_review 표시)\n"
                "- willogtest- 변환으로 안전 처리, 실제 운영 시 동의 절차 필수"
            ),
        )

        submitted = st.form_submit_button("🚀 발굴 시작", type="primary", use_container_width=True)

    # 발굴 실행 — 5 에이전트 협력 파이프라인
    if submitted:
        if not query or not query.strip():
            st.error("⚠️ 검색 쿼리를 입력하세요")
        else:
            with st.spinner(
                "🤖 5 에이전트 협력 진행 중... "
                "(의도 파악 → 쿼리 생성 → 수집 → 정제 → DB 저장)"
            ):
                try:
                    from src.agents.lead_collector import collect_pipeline
                    epc = int(emails_per_company) if use_hunter else 0
                    pipeline_result = collect_pipeline(
                        query.strip(),
                        max_companies=int(max_companies),
                        emails_per_company=epc,
                        n_queries=5,
                    )

                    st.cache_data.clear()

                    # 결과 종합 메시지
                    saved = pipeline_result.get("saved", {})
                    new_orgs = saved.get("organizations", 0)
                    new_leads_cnt = saved.get("leads", 0)
                    hunter_used = saved.get("hunter_credits_used", 0)

                    if new_orgs > 0:
                        st.success(
                            f"✅ 5 에이전트 협력 완료 — "
                            f"신규 회사 **{new_orgs}건** / 신규 리드 **{new_leads_cnt}건**"
                            + (f" (Hunter {hunter_used} credit 소비)" if hunter_used else "")
                        )
                    else:
                        st.warning("⚠️ 신규 추가 0건 — 이미 존재하는 회사거나 정제에서 걸러짐")

                    # 각 단계 결과 시각화
                    st.markdown("---")
                    st.markdown("#### 🤖 5 에이전트 협력 흐름")

                    for step in pipeline_result.get("steps", []):
                        with st.expander(
                            f"**Step {step['step']} — {step['name']}** ({step.get('agent', '')})",
                            expanded=(step["step"] in (1, 2, 4, 5)),
                        ):
                            if step["step"] == 1:
                                st.markdown(f"**입력**: `{step['input']}`")
                                st.markdown("**추출 파라미터**:")
                                for k, v in (step.get("output") or {}).items():
                                    if v is not None:
                                        st.markdown(f"- {k}: `{v}`")
                                if step.get("summary"):
                                    st.caption(f"💭 요약: {step['summary']}")
                                st.caption(f"방법: {step.get('method', '-')}")

                            elif step["step"] == 2:
                                st.markdown(f"**주 쿼리**: `{step['primary']}`")
                                st.markdown(f"**생성된 쿼리 {len(step.get('output', []))}개**:")
                                for i, q in enumerate(step.get("output", []), 1):
                                    st.markdown(f"{i}. `{q}`")
                                if step.get("reasoning"):
                                    st.caption(f"💭 이유: {step['reasoning']}")

                            elif step["step"] == 3:
                                st.markdown(f"**Tavily 검색 결과**: {step.get('tavily_results_count', 0)}건")
                                st.markdown(f"**Claude 회사 추출**: {step.get('extracted_companies_count', 0)}건")
                                for c in step.get("output", []):
                                    st.markdown(
                                        f"- **{c.get('name', '?')}** "
                                        f"(`{c.get('domain') or 'domain X'}`, {c.get('industry') or '-'})"
                                    )

                            elif step["step"] == 4:
                                col_norm1, col_norm2, col_norm3 = st.columns(3)
                                col_norm1.metric("입력", step.get("input_count", 0))
                                col_norm2.metric("✅ 유효·신규", step.get("output_count", 0))
                                col_norm3.metric(
                                    "🔁 중복·무효",
                                    step.get("duplicates_count", 0) + step.get("invalid_count", 0),
                                )
                                for n in step.get("output", []):
                                    if n.get("issues"):
                                        st.caption(f"⚠️ {n['name']}: {n['issues']}")

                            elif step["step"] == 5:
                                out = step.get("output", {})
                                col_s1, col_s2, col_s3, col_s4 = st.columns(4)
                                col_s1.metric("회사", out.get("new_organizations", 0))
                                col_s2.metric("담당자", out.get("new_persons", 0))
                                col_s3.metric("리드", out.get("new_leads", 0))
                                col_s4.metric("Hunter credit", out.get("hunter_credits_used", 0))

                    # 신규 리드 카드
                    if new_orgs > 0:
                        st.markdown("---")
                        st.markdown("#### 📋 신규 발굴 리드")
                        new_leads_data = (
                            supabase.table("leads")
                            .select(
                                "id, score, stage, organizations(name, domain, industry), persons(name, email, title)"
                            )
                            .order("created_at", desc=True)
                            .limit(max(new_orgs * 2, 5))
                            .execute()
                            .data
                            or []
                        )
                        for ld in new_leads_data[: max(new_orgs * 2, 3)]:
                            org_d = ld.get("organizations") or {}
                            person_d = ld.get("persons") or {}
                            with st.container():
                                cc1, cc2, cc3 = st.columns([2, 2, 1])
                                cc1.markdown(f"**{org_d.get('name', '?')}**")
                                cc1.caption(f"{org_d.get('domain', '-')} · {org_d.get('industry', '-')}")
                                cc2.markdown(
                                    f"{person_d.get('name', '?')} "
                                    f"({person_d.get('title') or '담당자'})"
                                )
                                cc2.caption(person_d.get("email", "-"))
                                cc3.metric("점수·단계", f"{ld['score']}", ld["stage"])
                                st.markdown("---")

                        st.info("👉 좌측 **🎯 리드 목록** 메뉴에서 전체 확인 + 편집 가능")
                except Exception as e:
                    import traceback
                    st.error(f"❌ 파이프라인 실패: {e}")
                    with st.expander("상세 에러"):
                        st.code(traceback.format_exc())

    st.markdown("---")

    # 예시 쿼리
    st.markdown("#### 💡 예시 쿼리")
    st.markdown("""
- `Korea bio pharmaceutical cold chain companies` — 한국 바이오·의약품 콜드체인
- `Japan cold chain logistics forwarders` — 일본 콜드체인 포워더
- `Singapore pharma 3PL providers` — 싱가포르 의약품 3PL
- `Vietnam food cold chain export` — 베트남 식품 콜드체인 수출
- `Celltrion Samsung Biologics SK Bioscience` — 회사명 직접 지정
    """)

    st.caption(
        "⚠️ Hunter Domain Search 1 credit/회사 소비 / Tavily 1 search/요청 / "
        "모든 도메인·이메일 자동 `willogtest-` 변환 (외부 발송 차단)"
    )


# ─────────────────────────────────────────────
# 화면: 발송 큐 (메일 드래프트 · 가디언 검증 · 승인 · 발송 모킹)
# ─────────────────────────────────────────────
elif page == "📤 발송 큐":
    st.title("📤 발송 큐 — 메일 워크플로우")
    st.caption(
        "메일 드래프트 → 가디언 검증 → 영업 승인 → 발송 (모킹). "
        "외부 SMTP 호출 X — 모든 발송은 DB 기록만."
    )

    @st.cache_data(ttl=15)
    def load_sent_log():
        res = supabase.table("email_sent_log").select(
            "id, lead_id, template_id, revision_no, to_email, subject, body, status, sent_at, metadata, "
            "leads(stage, organizations(name), persons(name))"
        ).order("sent_at", desc=True).limit(100).execute()
        return res.data or []

    @st.cache_data(ttl=60)
    def load_templates_map():
        res = supabase.table("email_templates").select("id, name, type").execute()
        return {t["id"]: t for t in (res.data or [])}

    logs = load_sent_log()
    templates_map_q = load_templates_map()

    # 상태별 카운트
    status_counts = {"draft": 0, "approved": 0, "sent": 0, "blocked": 0, "needs_review": 0}
    for l in logs:
        st_val = (l.get("status") or "sent").lower()
        status_counts[st_val] = status_counts.get(st_val, 0) + 1

    col_q1, col_q2, col_q3, col_q4, col_q5 = st.columns(5)
    col_q1.metric("📝 드래프트", status_counts.get("draft", 0))
    col_q2.metric("⚠️ 검토 필요", status_counts.get("needs_review", 0))
    col_q3.metric("✅ 승인됨", status_counts.get("approved", 0))
    col_q4.metric("📨 발송됨", status_counts.get("sent", 0))
    col_q5.metric("🚫 차단됨", status_counts.get("blocked", 0))

    # 🎬 sunny@willog.io 실 발송 데모 (.env에 SMTP 자격 없으면 expander 안 펼침)
    with st.expander("🎬 데모 — sunny@willog.io 로 실 발송 테스트 (.env SMTP 설정 시)"):
        st.caption(
            "받는 사람은 **sunny@willog.io 만** 코드 레벨에서 강제 (다른 주소로 발송 시도 시 즉시 차단). "
            "Gmail SMTP App Password 필요 (`.env`의 `GMAIL_USER`·`GMAIL_APP_PASSWORD`)."
        )
        demo_col1, demo_col2 = st.columns([1, 1])
        with demo_col1:
            demo_subject = st.text_input(
                "제목",
                value="[A-04 데모] 콜드메일 자동 발송 테스트",
                key="demo_send_subject",
            )
        with demo_col2:
            demo_format = st.radio(
                "본문 형식",
                ["🎨 HTML (디자인 포함)", "📝 Plain"],
                horizontal=True,
                key="demo_send_format",
            )
            is_html_demo = demo_format.startswith("🎨")

        demo_body = st.text_area(
            "본문",
            value=(
                "<div style='font-family:sans-serif;max-width:600px;'>"
                "<h2 style='color:#196bff;'>A-04 콜드메일 에이전트 — 실 발송 테스트</h2>"
                "<p>11 에이전트 협력 + 5종 검증 + Gmail SMTP 실 발송 — sunny@willog.io 화이트리스트 전용</p>"
                "<p style='color:#888;font-size:13px;'>받는 사람 코드 레벨 차단으로 외부 발송 위험 0.</p>"
                "</div>"
            ) if is_html_demo else (
                "안녕하세요, 써니님.\n\n"
                "A-04 콜드메일 에이전트 실 발송 테스트입니다.\n"
                "11 에이전트 협력 + 5종 검증 + Gmail SMTP.\n\n"
                "감사합니다."
            ),
            height=180,
            key="demo_send_body",
        )

        st.warning("⚠️ 클릭 시 **sunny@willog.io** 로 1통 실 발송됩니다. 다른 주소로 X.")

        if st.button("🚀 sunny@willog.io 로 실 발송", type="primary", key="demo_real_send"):
            try:
                from src.agents.real_sender import send_real_email
                result = send_real_email(
                    to_email="sunny@willog.io",
                    subject=demo_subject,
                    body=demo_body,
                    body_format="html" if is_html_demo else "plain",
                )
                if result.get("success"):
                    st.success(result["message"])
                    st.caption(f"발송 시각: {result.get('sent_at', '')}")
                    # email_sent_log에 기록 (real_send=true)
                    supabase.table("email_sent_log").insert({
                        "to_email": "sunny@willog.io",
                        "subject": demo_subject,
                        "body": demo_body,
                        "status": "sent",
                        "sent_at": result.get("sent_at"),
                        "metadata": {
                            "body_format": "html" if is_html_demo else "plain",
                            "real_send": True,
                            "source": "demo_button",
                        },
                    }).execute()
                else:
                    st.error(result["message"])
            except ValueError as e:
                st.error(f"⛔ {e}")
            except Exception as e:
                st.error(f"⚠️ 발송 오류: {e}")

    st.markdown("---")

    # 필터
    status_filter = st.multiselect(
        "상태 필터",
        ["draft", "needs_review", "approved", "sent", "blocked"],
        default=[],
        placeholder="비우면 모든 상태",
    )

    if status_filter:
        filtered_logs = [l for l in logs if (l.get("status") or "sent").lower() in status_filter]
    else:
        filtered_logs = logs

    st.caption(f"{len(filtered_logs)}건 — 행 클릭 시 하단에 본문·가디언 검증 표시")

    if not filtered_logs:
        st.info("발송 로그 없음. 리드 상세 패널에서 메일 드래프트 생성 가능.")
    else:
        df_q = pd.DataFrame([
            {
                "id": l["id"],
                "시각": (l.get("sent_at") or "")[:19].replace("T", " "),
                "회사": ((l.get("leads") or {}).get("organizations") or {}).get("name", "-"),
                "담당자": ((l.get("leads") or {}).get("persons") or {}).get("name", "-"),
                "받는 사람": l.get("to_email", "-"),
                "제목": (l.get("subject") or "")[:60],
                "모드": {
                    "claude": "🤖 Claude",
                    "template": "🗂 템플릿",
                }.get((l.get("metadata") or {}).get("mode", "claude"), "🤖 Claude"),
                "형식": {
                    "html": "🎨 HTML",
                    "plain": "📝 Plain",
                }.get((l.get("metadata") or {}).get("body_format", "plain"), "📝 Plain"),
                "템플릿": (
                    f"#{l['template_id']} {templates_map_q.get(l['template_id'], {}).get('name', '?')} v{l.get('revision_no', '?')}"
                    if l.get("template_id") else "-"
                ),
                "상태": {
                    "draft": "📝 드래프트",
                    "needs_review": "⚠️ 검토 필요",
                    "approved": "✅ 승인됨",
                    "sent": "📨 발송됨",
                    "blocked": "🚫 차단됨",
                }.get((l.get("status") or "sent").lower(), l.get("status")),
                "단계": ((l.get("leads") or {}).get("stage", "-")),
            }
            for l in filtered_logs
        ])

        q_selection = st.dataframe(
            df_q,
            use_container_width=True,
            height=400,
            selection_mode="single-row",
            on_select="rerun",
            column_config={"id": None},
            key="queue_table",
        )

        # 선택된 메일 상세
        if q_selection.selection.rows:
            idx_q = q_selection.selection.rows[0]
            sel_id = df_q.iloc[idx_q]["id"]
            sel_log = next((l for l in filtered_logs if l["id"] == sel_id), None)
            if sel_log:
                st.markdown("---")
                st.markdown("#### 📨 메일 상세")
                col_m1, col_m2, col_m3 = st.columns(3)
                col_m1.markdown(f"**받는 사람**: {sel_log.get('to_email', '-')}")
                col_m1.markdown(f"**제목**: {sel_log.get('subject', '-')}")
                col_m2.markdown(f"**상태**: `{sel_log.get('status', 'sent')}`")
                col_m2.markdown(f"**시각**: {(sel_log.get('sent_at') or '-')[:19].replace('T', ' ')}")

                # 생성 정보 (모드·템플릿)
                sel_meta = sel_log.get("metadata") or {}
                mode_val = sel_meta.get("mode", "claude")
                with col_m3:
                    st.markdown(f"**모드**: {'🤖 Claude' if mode_val == 'claude' else '🗂 템플릿'}")
                    if sel_log.get("template_id"):
                        tmpl_info = templates_map_q.get(sel_log["template_id"], {})
                        st.markdown(
                            f"**템플릿**: #{sel_log['template_id']} "
                            f"{tmpl_info.get('name', '?')} v{sel_log.get('revision_no', '?')}"
                        )

                # 본문 (HTML/plain 자동 감지)
                body_format_val = sel_meta.get("body_format", "plain")
                if body_format_val == "html":
                    tab_render, tab_plain, tab_source = st.tabs(["🖼 렌더링", "📄 Plain text", "💻 HTML 소스"])
                    with tab_render:
                        try:
                            import streamlit.components.v1 as components
                            components.html(sel_log.get("body", ""), height=500, scrolling=True)
                        except Exception:
                            st.markdown(sel_log.get("body", ""), unsafe_allow_html=True)
                    with tab_plain:
                        st.text(sel_meta.get("plain_version") or "(plain text 없음)")
                    with tab_source:
                        st.code(sel_log.get("body", ""), language="html")
                else:
                    with st.expander("📄 본문", expanded=True):
                        st.text(sel_log.get("body", "") or "(본문 없음)")

                # 인용 콘텐츠 (RAG 추적)
                cited = sel_meta.get("cited_contents") or []
                if cited:
                    st.markdown("##### 📚 인용된 콘텐츠 (RAG)")
                    cite_df = pd.DataFrame([
                        {"타입": c.get("type", "-"), "제목": c.get("title", "-")}
                        for c in cited
                    ])
                    st.dataframe(cite_df, use_container_width=True, hide_index=True)

                # 가디언 검증 결과
                guardian_recent = supabase.table("guardian_logs").select(
                    "check_type, result, confidence, reasoning"
                ).eq("target_id", sel_id).eq("target_type", "email").order(
                    "occurred_at", desc=True
                ).limit(10).execute().data or []

                if guardian_recent:
                    st.markdown("##### 🛡 가디언 검증 결과")
                    g_df = pd.DataFrame([
                        {
                            "검증": g["check_type"],
                            "결과": {"passed": "✅", "needs_review": "⚠️", "blocked": "🚫"}.get(g["result"], g["result"]),
                            "신뢰도": f"{g['confidence']:.2f}" if g.get("confidence") is not None else "-",
                            "사유": (g.get("reasoning") or "")[:120],
                        }
                        for g in guardian_recent
                    ])
                    st.dataframe(g_df, use_container_width=True, hide_index=True)
                else:
                    st.caption("⚠️ 가디언 검증 기록 없음 — 발송 전 검증 권장")

                # 액션 버튼
                st.markdown("##### 워크플로우 액션")
                current_status = (sel_log.get("status") or "sent").lower()
                col_a1, col_a2, col_a3, col_a4 = st.columns(4)

                with col_a1:
                    if st.button("🛡 가디언 검증 실행", key=f"guard_{sel_id}", use_container_width=True):
                        try:
                            from src.agents.guardian import guard_email
                            lead_q = supabase.table("leads").select("source").eq(
                                "id", sel_log["lead_id"]
                            ).execute()
                            lead_source = lead_q.data[0]["source"] if lead_q.data else "unknown"
                            with st.spinner("가디언 검증 중..."):
                                g_result = guard_email(
                                    email_id=sel_id,
                                    to_email=sel_log["to_email"],
                                    subject=sel_log["subject"],
                                    body=sel_log.get("body", ""),
                                    lead_source=lead_source,
                                    record=True,
                                )
                            new_st = {
                                "passed": "approved",
                                "needs_review": "needs_review",
                                "blocked": "blocked",
                            }.get(g_result["overall"], "needs_review")
                            supabase.table("email_sent_log").update({"status": new_st}).eq("id", sel_id).execute()
                            st.cache_data.clear()
                            st.success(f"✅ 가디언 결과: {g_result['overall']} → 상태 `{new_st}` 갱신")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ 검증 실패: {e}")

                with col_a2:
                    can_approve = current_status in ("draft", "needs_review")
                    if st.button("✅ 승인", key=f"approve_{sel_id}", disabled=not can_approve, use_container_width=True):
                        supabase.table("email_sent_log").update({"status": "approved"}).eq("id", sel_id).execute()
                        st.cache_data.clear()
                        st.success("✅ 승인됨")
                        st.rerun()

                with col_a3:
                    can_send = current_status in ("approved",)
                    if st.button("📨 발송 (모킹)", key=f"send_{sel_id}", disabled=not can_send, use_container_width=True):
                        # ⚠️ 외부 SMTP X — DB 기록만 (안전망)
                        to_email = sel_log["to_email"]
                        if "willogtest-" not in (to_email.split("@", 1)[1] if "@" in to_email else ""):
                            st.error("🚫 발송 차단 — willogtest- 도메인 아님 (안전망)")
                        else:
                            supabase.table("email_sent_log").update({
                                "status": "sent",
                                "sent_at": datetime.now().isoformat(),
                                "metadata": {**(sel_log.get("metadata") or {}), "mock_sent": True},
                            }).eq("id", sel_id).execute()
                            st.cache_data.clear()
                            st.success(f"📨 발송됨 (모킹 — 외부 SMTP X). 수신자: {to_email}")
                            st.rerun()

                with col_a4:
                    if st.button("🚫 차단", key=f"block_{sel_id}", use_container_width=True):
                        supabase.table("email_sent_log").update({"status": "blocked"}).eq("id", sel_id).execute()
                        st.cache_data.clear()
                        st.warning("🚫 차단됨")
                        st.rerun()

                st.caption(
                    "⚠️ **외부 발송 절대 X** — 모든 '발송'은 DB 기록만 (sent_at 갱신). "
                    "도메인 안전망: willogtest- 아니면 차단."
                )


elif page == "📋 검증 로그":
    st.title("📋 검증 로그")
    st.caption("AI 출력(메일) + 룰(수신거부·법적·스팸·도메인) 검증 결과 누적")

    # ── 종류 설명 ──
    with st.expander("ℹ️ 검증 종류 설명 (펼치기)", expanded=False):
        st.markdown(
            "**🛡 가디언 (AI 출력 검증)** — AI가 만든 결과물의 사실성·안전성을 LLM이 한 번 더 검증.\n\n"
            "**📋 룰 검증** — DB·정규식·키워드로 자동 판정. AI 호출 X."
        )
        for ct, info in CHECK_TYPE_INFO.items():
            st.markdown(f"- **{info['category']} · {info['label']}** (`{ct}`): {info['desc']}")

    logs = load_guardian_logs()
    if not logs:
        st.warning("로그 없음")
    else:
        # 결과별 카운트 (전체)
        col1, col2, col3 = st.columns(3)
        col1.metric("✅ 통과", sum(1 for l in logs if l["result"] == "passed"))
        col2.metric("⚠️ 검토 필요", sum(1 for l in logs if l["result"] == "needs_review"))
        col3.metric("🚫 차단", sum(1 for l in logs if l["result"] == "blocked"))

        # 카테고리별 카운트 — 🛡 가디언 vs 📋 룰
        st.markdown("---")
        st.markdown("#### 카테고리별")
        guardian_logs = [l for l in logs if l["check_type"] == "hallucination"]
        rule_logs = [l for l in logs if l["check_type"] != "hallucination"]

        col_g, col_r = st.columns(2)
        with col_g:
            st.markdown(f"**🛡 가디언 (AI) — {len(guardian_logs)}건**")
            st.caption("할루시네이션·AI 출력 사실 검증")
        with col_r:
            st.markdown(f"**📋 룰 검증 — {len(rule_logs)}건**")
            st.caption("수신거부·법적·스팸·도메인 안전망")

        st.markdown("---")
        # ── 필터 ──
        filter_options = ["전체", "🛡 가디언만", "📋 룰만"]
        filter_choice = st.radio("필터", filter_options, horizontal=True)

        if filter_choice == "🛡 가디언만":
            target_logs = guardian_logs
        elif filter_choice == "📋 룰만":
            target_logs = rule_logs
        else:
            target_logs = logs

        # ── 표 ──
        df_g = pd.DataFrame([
            {
                "발생 시각": l["occurred_at"][:19].replace("T", " "),
                "카테고리": info_for(l["check_type"])["category"],
                "검증 종류": info_for(l["check_type"])["label"],
                "결과": {"passed": "✅ 통과", "needs_review": "⚠️ 검토", "blocked": "🚫 차단"}.get(l["result"], l["result"]),
                "신뢰도": f"{l['confidence']:.2f}" if l.get("confidence") is not None else "-",
                "대상": l.get("target_type", "-"),
                "사유": l.get("reasoning", "-"),
            }
            for l in target_logs
        ])

        st.dataframe(df_g, use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────
# 화면 A: 템플릿 관리 (CRUD)
# ─────────────────────────────────────────────
elif page == "🗂 템플릿 관리":
    st.title("🗂 템플릿 관리")
    st.caption("이메일 템플릿 마스터 + 리비전 이력 + 발송 추적")

    # 템플릿 목록
    tmpl_res = supabase.table("email_templates").select("*").order("id").execute()
    templates = tmpl_res.data or []

    if not templates:
        st.warning("템플릿 없음")
    else:
        # 통계
        col_t1, col_t2, col_t3, col_t4 = st.columns(4)
        col_t1.metric("총 템플릿", len(templates))
        active_count = sum(1 for t in templates if t.get("status") == "active")
        col_t2.metric("✅ Active", active_count)
        type_counts: dict = {}
        for t in templates:
            type_counts[t.get("type", "?")] = type_counts.get(t.get("type", "?"), 0) + 1
        col_t3.metric("타입 종류", len(type_counts))
        # 총 발송 건수
        sent_res = supabase.table("email_sent_log").select("template_id").execute()
        col_t4.metric("총 발송 건수", len(sent_res.data or []))

        st.markdown("---")

        # 템플릿 표
        df_t = pd.DataFrame([
            {
                "id": t["id"],
                "이름": t["name"],
                "타입": t["type"],
                "언어": t["language"],
                "현재 revision": t["current_revision"],
                "상태": {"active": "✅ Active", "draft": "📝 Draft", "archived": "📦 Archived"}.get(
                    t["status"], t["status"]
                ),
                "생성": (t["created_at"] or "")[:19].replace("T", " "),
                "수정": (t["updated_at"] or "")[:19].replace("T", " "),
            }
            for t in templates
        ])

        sel_t = st.dataframe(
            df_t,
            use_container_width=True,
            height=300,
            selection_mode="single-row",
            on_select="rerun",
            column_config={"id": None},
            key="tmpl_table",
        )

        st.markdown("---")
        st.markdown("#### 📋 템플릿 상세 + 리비전 + 발송 이력")

        if sel_t.selection.rows:
            t_idx = sel_t.selection.rows[0]
            sel_template_id = int(df_t.iloc[t_idx]["id"])
            sel_template = next((t for t in templates if t["id"] == sel_template_id), None)

            if sel_template:
                col_d1, col_d2 = st.columns(2)
                col_d1.markdown(f"**이름**: {sel_template['name']}")
                col_d1.markdown(f"**타입**: `{sel_template['type']}`")
                col_d2.markdown(f"**언어**: {sel_template['language']}")
                col_d2.markdown(f"**현재 Revision**: v{sel_template['current_revision']}")

                target_seg = sel_template.get("target_segment") or {}
                if target_seg:
                    st.markdown(f"**타깃 세그먼트**: `{json.dumps(target_seg, ensure_ascii=False)}`")

                # 리비전 이력
                st.markdown("##### 📜 리비전 이력")
                rev_res = supabase.table("email_template_revisions").select(
                    "revision_no, subject, body, changed_at, change_reason, ai_suggested, variables, metadata"
                ).eq("template_id", sel_template_id).order(
                    "revision_no", desc=True
                ).execute()
                revisions = rev_res.data or []
                if revisions:
                    for rev in revisions:
                        ai_mark = " 🤖" if rev.get("ai_suggested") else ""
                        rev_meta = rev.get("metadata") or {}
                        body_format = rev_meta.get("body_format", "plain")
                        format_emoji = "🎨" if body_format == "html" else "📝"
                        with st.expander(
                            f"{format_emoji} v{rev['revision_no']} · {(rev.get('changed_at') or '')[:19].replace('T', ' ')}{ai_mark}"
                            + (" (현재)" if rev["revision_no"] == sel_template["current_revision"] else "")
                        ):
                            if rev.get("change_reason"):
                                st.caption(f"💭 변경 사유: {rev['change_reason']}")
                            st.markdown(f"**제목**: {rev.get('subject', '')}")
                            st.caption(f"📐 형식: `{body_format}`")

                            # 변수 명세
                            variables = rev.get("variables") or []
                            if variables:
                                st.caption(f"🔧 사용 변수: {' · '.join(f'`{v}`' for v in variables)}")

                            # 리비전이 인용하는 콘텐츠 타입 — variables에서 자동 추출 + metadata
                            content_sections = list(rev_meta.get("content_sections") or [])
                            # variables 기반 자동 추출
                            rev_vars = rev.get("variables") or []
                            var_to_section = {
                                "{사례}": "case_study",
                                "{트렌드}": "trend",
                                "{신규기능}": "new_feature",
                            }
                            for var, sec in var_to_section.items():
                                if var in rev_vars and sec not in content_sections:
                                    content_sections.append(sec)

                            if content_sections:
                                section_emoji = {"trend": "📈", "case_study": "🏢", "new_feature": "✨", "company": "🏛"}
                                labels = " · ".join(
                                    f"{section_emoji.get(s, '📄')} {s}"
                                    for s in content_sections
                                )
                                st.caption(f"📚 인용 콘텐츠 타입: {labels} (메일 작성 시 자동 RAG)")

                            # 본문 (text or html 미리보기)
                            if body_format == "html":
                                tab_preview, tab_source = st.tabs(["🖼 렌더링 미리보기", "📄 HTML 소스"])
                                with tab_preview:
                                    try:
                                        import streamlit.components.v1 as components
                                        components.html(rev.get("body", ""), height=500, scrolling=True)
                                    except Exception:
                                        st.markdown(rev.get("body", ""), unsafe_allow_html=True)
                                with tab_source:
                                    st.code(rev.get("body", ""), language="html")
                            else:
                                st.text_area(
                                    "본문",
                                    value=rev.get("body", ""),
                                    height=200,
                                    disabled=True,
                                    key=f"rev_body_{sel_template_id}_{rev['revision_no']}",
                                )
                else:
                    st.info("리비전 이력 없음")

                # ✏️ 새 리비전 작성 — 블록 에디터 (5개 limit)
                from src.dashboard.template_block_editor import render_block_editor
                render_block_editor(supabase, sel_template_id, sel_template)

                # 이 템플릿 사용한 발송 이력 (행 클릭 시 본문 미리보기)
                st.markdown("##### 📨 이 템플릿으로 발송된 메일")
                used_res = supabase.table("email_sent_log").select(
                    "id, to_email, subject, body, status, sent_at, revision_no, metadata, leads(organizations(name), persons(name))"
                ).eq("template_id", sel_template_id).order("sent_at", desc=True).limit(20).execute()
                used = used_res.data or []
                if used:
                    used_df = pd.DataFrame([
                        {
                            "id": u["id"],
                            "시각": (u.get("sent_at") or "")[:19].replace("T", " "),
                            "회사": ((u.get("leads") or {}).get("organizations") or {}).get("name", "-"),
                            "담당자": ((u.get("leads") or {}).get("persons") or {}).get("name", "-"),
                            "받는 사람": u.get("to_email", "-"),
                            "제목": (u.get("subject") or "")[:60],
                            "revision": f"v{u.get('revision_no') or '?'}",
                            "모드": "🤖 Claude" if (u.get("metadata") or {}).get("mode", "claude") == "claude" else "🗂 템플릿",
                            "상태": u.get("status", "-"),
                        }
                        for u in used
                    ])
                    used_sel = st.dataframe(
                        used_df,
                        use_container_width=True,
                        hide_index=True,
                        selection_mode="single-row",
                        on_select="rerun",
                        column_config={"id": None},
                        key=f"used_table_{sel_template_id}",
                    )
                    # 행 선택 시 본문 + 인용 콘텐츠 표시
                    if used_sel.selection.rows:
                        u_idx = used_sel.selection.rows[0]
                        u_id = used_df.iloc[u_idx]["id"]
                        sel_used = next((u for u in used if u["id"] == u_id), None)
                        if sel_used:
                            st.markdown("###### 📄 선택 메일 상세")
                            u_meta = sel_used.get("metadata") or {}
                            u_fmt = u_meta.get("body_format", "plain")
                            if u_fmt == "html":
                                t_r, t_p = st.tabs(["🖼 렌더링", "📄 Plain"])
                                with t_r:
                                    try:
                                        import streamlit.components.v1 as components
                                        components.html(sel_used.get("body", ""), height=400, scrolling=True)
                                    except Exception:
                                        st.markdown(sel_used.get("body", ""), unsafe_allow_html=True)
                                with t_p:
                                    st.text(u_meta.get("plain_version") or "(plain 없음)")
                            else:
                                with st.expander("📄 본문", expanded=True):
                                    st.text(sel_used.get("body", "") or "(본문 없음)")
                            # 인용 콘텐츠
                            u_cited = u_meta.get("cited_contents") or []
                            if u_cited:
                                st.markdown(f"📚 인용 콘텐츠 {len(u_cited)}건: " +
                                            ", ".join(f"`{c.get('type')}/{c.get('title', '')[:30]}`" for c in u_cited))
                else:
                    st.info("이 템플릿으로 발송된 메일 없음")

        # 새 템플릿 추가 — 블록 에디터 (마스터+v1 한 번에)
        st.markdown("---")
        from src.dashboard.template_block_editor import render_new_template_editor
        render_new_template_editor(supabase)


# ─────────────────────────────────────────────
# 화면 B: 콘텐츠 라이브러리 (CRUD)
# ─────────────────────────────────────────────
elif page == "📚 콘텐츠 라이브러리":
    st.title("📚 콘텐츠 라이브러리")
    st.caption("RAG에 활용되는 콘텐츠 — case_study·trend·new_feature·company")

    cl_res = supabase.table("content_library").select("*").order("created_at", desc=True).execute()
    contents = cl_res.data or []

    if not contents:
        st.warning("콘텐츠 없음")
    else:
        col_c1, col_c2, col_c3, col_c4 = st.columns(4)
        type_counts: dict = {}
        for c in contents:
            type_counts[c.get("type", "?")] = type_counts.get(c.get("type", "?"), 0) + 1
        col_c1.metric("총 콘텐츠", len(contents))
        col_c2.metric("📖 case_study", type_counts.get("case_study", 0))
        col_c3.metric("📈 trend", type_counts.get("trend", 0))
        col_c4.metric("✨ new_feature·company", type_counts.get("new_feature", 0) + type_counts.get("company", 0))

        st.markdown("---")

        # 필터
        col_f1, col_f2 = st.columns(2)
        type_filter = col_f1.multiselect(
            "타입",
            sorted(type_counts.keys()),
            default=[],
            placeholder="비우면 모두",
        )

        # 산업 unique
        all_industries: set = set()
        for c in contents:
            for ind in (c.get("industries") or []):
                all_industries.add(ind)
        industry_filter_c = col_f2.multiselect(
            "산업",
            sorted(all_industries),
            default=[],
            placeholder="비우면 모두",
        )

        # 필터 적용
        filtered = contents
        if type_filter:
            filtered = [c for c in filtered if c.get("type") in type_filter]
        if industry_filter_c:
            filtered = [
                c for c in filtered
                if any(ind in (c.get("industries") or []) for ind in industry_filter_c)
            ]

        st.caption(f"{len(filtered)} 건")

        # 카드 형식
        for c in filtered:
            type_emoji = {"case_study": "📖", "trend": "📈", "new_feature": "✨", "company": "🏢"}.get(
                c.get("type"), "📄"
            )
            with st.expander(f"{type_emoji} **{c.get('title', '?')}** ({c.get('type')})"):
                st.markdown(c.get("body", ""))
                st.caption(
                    f"산업: {', '.join(c.get('industries') or ['-'])}  ·  "
                    f"언어: {', '.join(c.get('languages') or ['-'])}  ·  "
                    f"생성: {(c.get('created_at') or '')[:19].replace('T', ' ')}"
                )

                # 삭제 버튼
                col_dl1, col_dl2 = st.columns([1, 5])
                if col_dl1.button("🗑 삭제", key=f"del_content_{c['id']}"):
                    supabase.table("content_library").delete().eq("id", c["id"]).execute()
                    st.success("삭제됨")
                    st.rerun()

        # 추가
        st.markdown("---")
        with st.expander("➕ 새 콘텐츠 추가"):
            with st.form("new_content_form"):
                col_a1, col_a2 = st.columns(2)
                new_c_type = col_a1.selectbox(
                    "타입",
                    ["case_study", "trend", "new_feature", "company"],
                )
                new_c_lang = col_a2.multiselect("언어", ["ko", "en", "ja", "zh"], default=["ko"])
                new_c_title = st.text_input("제목 *", placeholder="예: 셀트리온 — 백신 운송 폐기 0건")
                new_c_body = st.text_area("본문 *", height=150, placeholder="구체 사례·수치·고객사명 등")
                new_c_industries = st.multiselect(
                    "산업",
                    ["전체", "바이오·코스메틱", "식품·식자재", "국제운송", "반도체", "화학", "물류 인프라", "자동차", "제지", "의류"],
                    default=["전체"],
                )

                if st.form_submit_button("➕ 추가", type="primary"):
                    if not new_c_title or not new_c_body:
                        st.error("⚠️ 제목·본문 필수")
                    else:
                        supabase.table("content_library").insert({
                            "type": new_c_type,
                            "title": new_c_title,
                            "body": new_c_body,
                            "industries": new_c_industries,
                            "languages": new_c_lang,
                        }).execute()
                        st.success(f"✅ 추가됨: {new_c_title}")
                        st.rerun()


# ─────────────────────────────────────────────
# 화면 C: 콜드메일 메트릭
# ─────────────────────────────────────────────
elif page == "📈 콜드메일 메트릭":
    st.title("📈 콜드메일 메트릭")
    st.caption("발송·반응·시퀀스 효과 — 영업 입장 핵심 지표")

    # 기간 필터 (기본 전체)
    period = st.radio(
        "기간",
        ["전체", "최근 7일", "최근 30일", "최근 90일"],
        index=0,
        horizontal=True,
    )

    from datetime import datetime as _dtm, timedelta as _tdm, timezone as _tzm
    period_days = {"전체": None, "최근 7일": 7, "최근 30일": 30, "최근 90일": 90}.get(period)
    period_start = None
    if period_days:
        period_start = (_dtm.now(_tzm.utc) - _tdm(days=period_days)).isoformat()

    sent_q = supabase.table("email_sent_log").select(
        "id, status, sent_at, template_id, lead_id, leads(stage, source, score, metadata, organizations(name, industry, country, stakeholder_type))"
    )
    if period_start:
        sent_q = sent_q.gte("sent_at", period_start)
    sent_res = sent_q.execute()
    all_sent = sent_res.data or []

    events_q = supabase.table("email_events").select("*")
    if period_start:
        events_q = events_q.gte("occurred_at", period_start)
    events_res = events_q.execute()
    all_events = events_res.data or []

    st.caption(f"📅 기간: **{period}** · 발송 {len(all_sent)}건 · 이벤트 {len(all_events)}건")
    st.markdown("---")

    # 발송 카운트
    sent_count = len([s for s in all_sent if s.get("status") in ("sent", None)])
    open_count = len([e for e in all_events if e["event_type"] == "open"])
    click_count = len([e for e in all_events if e["event_type"] == "click"])
    reply_count = len([e for e in all_events if e["event_type"] == "reply"])

    col_m1, col_m2, col_m3, col_m4 = st.columns(4)
    col_m1.metric("총 발송", sent_count)
    open_rate = (open_count / sent_count * 100) if sent_count else 0
    col_m2.metric("오픈율", f"{open_rate:.0f}%", f"{open_count}건")
    click_rate = (click_count / sent_count * 100) if sent_count else 0
    col_m3.metric("클릭율", f"{click_rate:.0f}%", f"{click_count}건")
    reply_rate = (reply_count / sent_count * 100) if sent_count else 0
    col_m4.metric("답장율", f"{reply_rate:.0f}%", f"{reply_count}건")

    st.markdown("---")

    # 산업별 발송·반응
    st.markdown("#### 🏷 산업별 반응율")
    industry_stats: dict = {}
    for s in all_sent:
        lead = s.get("leads") or {}
        org = lead.get("organizations") or {}
        ind = org.get("industry") or "기타"
        if ind not in industry_stats:
            industry_stats[ind] = {"sent": 0, "leads_ids": set()}
        industry_stats[ind]["sent"] += 1
        if s.get("lead_id"):
            industry_stats[ind]["leads_ids"].add(s["lead_id"])

    # 이벤트 → 산업별 매핑
    lead_to_industry: dict = {}
    for s in all_sent:
        if s.get("lead_id"):
            lead_to_industry[s["lead_id"]] = (s.get("leads") or {}).get("organizations", {}).get("industry") or "기타"

    for e in all_events:
        ind = lead_to_industry.get(e.get("lead_id"))
        if ind and ind in industry_stats:
            industry_stats[ind].setdefault(e["event_type"], 0)
            industry_stats[ind][e["event_type"]] = industry_stats[ind].get(e["event_type"], 0) + 1

    if industry_stats:
        ind_df = pd.DataFrame([
            {
                "산업": ind,
                "발송": s["sent"],
                "오픈": s.get("open", 0),
                "클릭": s.get("click", 0),
                "답장": s.get("reply", 0),
                "오픈율": f"{s.get('open', 0) / s['sent'] * 100:.0f}%" if s["sent"] else "-",
                "답장율": f"{s.get('reply', 0) / s['sent'] * 100:.0f}%" if s["sent"] else "-",
            }
            for ind, s in sorted(industry_stats.items(), key=lambda x: -x[1]["sent"])
        ])
        st.dataframe(ind_df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # 너처링 시퀀스 효과 (Step별)
    st.markdown("#### 🌱 너처링 시퀀스 효과 (Step별)")
    step_stats: dict = {i: {"reached": 0, "replied": 0, "terminated": 0} for i in range(1, 6)}
    leads_n_res = supabase.table("leads").select("id, metadata, stage").execute()
    for ld in leads_n_res.data or []:
        nurt = (ld.get("metadata") or {}).get("nurturing") or {}
        step = nurt.get("step", 0)
        terminated = nurt.get("terminated", False)
        reason = nurt.get("reason")
        if step > 0:
            for i in range(1, step + 1):
                step_stats[i]["reached"] += 1
            if terminated:
                step_stats[step]["terminated"] += 1
                if reason == "replied":
                    step_stats[step]["replied"] += 1

    step_df = pd.DataFrame([
        {
            "Step": f"Step {i}",
            "Day": ["Day 0", "Day 3", "Day 7", "Day 14", "Day 21"][i - 1],
            "도달": s["reached"],
            "답장 종료": s["replied"],
            "전체 종료": s["terminated"],
            "답장률": f"{s['replied'] / s['reached'] * 100:.0f}%" if s["reached"] else "-",
        }
        for i, s in step_stats.items()
    ])
    st.dataframe(step_df, use_container_width=True, hide_index=True)

    st.markdown("---")

    # 트랙별 메일 발송
    st.markdown("#### 🎯 트랙별 발송 분포")
    track_stats = {"🧊 콜드 대상": 0, "🌱 캠페인 대상": 0, "🎯 영업 대상": 0}
    for s in all_sent:
        lead = s.get("leads") or {}
        stage = lead.get("stage")
        source = lead.get("source")
        if not stage:
            continue
        track = get_track(stage, source)
        track_stats[track] = track_stats.get(track, 0) + 1

    track_df = pd.DataFrame([
        {"트랙": t, "발송": c} for t, c in track_stats.items()
    ])
    if not track_df.empty:
        fig_t = px.pie(track_df, values="발송", names="트랙", hole=0.4)
        st.plotly_chart(fig_t, use_container_width=True)


# ─────────────────────────────────────────────
# 화면 D: 수집 통계
# ─────────────────────────────────────────────
elif page == "📥 수집 통계":
    st.title("📥 수집 통계")
    st.caption("출처별·시간대별 리드 수집 추세 + API 사용량")

    all_leads_st = supabase.table("leads").select("id, source, created_at, organizations(country)").execute().data or []

    # 출처별
    source_counts: dict = {}
    for l in all_leads_st:
        src = l.get("source", "?")
        source_counts[src] = source_counts.get(src, 0) + 1

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        st.markdown("#### 📊 출처별 리드 수")
        src_df = pd.DataFrame([
            {"출처": s, "건수": c} for s, c in sorted(source_counts.items(), key=lambda x: -x[1])
        ])
        if not src_df.empty:
            fig_src = px.bar(src_df, x="출처", y="건수", color="출처", text="건수")
            st.plotly_chart(fig_src, use_container_width=True)

    with col_s2:
        st.markdown("#### 🌍 국가별 리드 수")
        country_counts: dict = {}
        for l in all_leads_st:
            c = (l.get("organizations") or {}).get("country", "?")
            country_counts[c] = country_counts.get(c, 0) + 1
        c_df = pd.DataFrame([
            {"국가": k, "건수": v} for k, v in sorted(country_counts.items(), key=lambda x: -x[1])
        ])
        if not c_df.empty:
            fig_c = px.bar(c_df, x="국가", y="건수", color="국가", text="건수")
            st.plotly_chart(fig_c, use_container_width=True)

    st.markdown("---")

    # 일별 신규 리드 추세
    st.markdown("#### 📅 일별 신규 리드 추세 (최근 14일)")
    from datetime import datetime as _dt, timedelta as _td, timezone as _tz
    today = _dt.now(_tz.utc)
    daily_counts: dict = {}
    for l in all_leads_st:
        created = l.get("created_at", "")[:10]
        if not created:
            continue
        daily_counts[created] = daily_counts.get(created, 0) + 1

    # 최근 14일 채우기
    days_list = []
    for i in range(14):
        d = (today - _td(days=13 - i)).strftime("%Y-%m-%d")
        days_list.append({"날짜": d, "신규 리드": daily_counts.get(d, 0)})
    days_df = pd.DataFrame(days_list)
    fig_d = px.line(days_df, x="날짜", y="신규 리드", markers=True)
    st.plotly_chart(fig_d, use_container_width=True)

    st.markdown("---")

    # API 사용량
    st.markdown("#### 🔧 API 사용량 (이번 달)")
    hunter = load_hunter_usage()
    col_a1, col_a2 = st.columns(2)
    col_a1.metric("Tavily", "별도 추적 X", "1,000/월 무료")
    col_a2.metric(
        "Hunter",
        f"{hunter['credits_used']} / 25",
        f"잔여 {hunter['credits_remaining']}",
        delta_color="inverse",
    )


# ─────────────────────────────────────────────
# 화면 E: SLA 모니터
# ─────────────────────────────────────────────
elif page == "⏱ SLA 모니터":
    st.title("⏱ SLA 모니터")
    st.caption("응답 시간 임계치·미준수 리드 추적 — 영업 운영")

    # SLA 룰 (시드 데이터 기반)
    st.markdown("#### 🎯 SLA 룰")
    sla_rules = pd.DataFrame([
        {"단계": "SAL", "응답 SLA": "24시간", "비고": "영업 검토 시작"},
        {"단계": "SQL", "응답 SLA": "4시간", "비고": "즉시 접촉 권장"},
        {"단계": "opp", "응답 SLA": "1일", "비고": "딜 진행"},
    ])
    st.dataframe(sla_rules, use_container_width=True, hide_index=True)

    st.markdown("---")

    # 영업 대상 리드 + sla_deadline 가져오기
    sla_res = supabase.table("leads").select(
        "id, stage, score, sla_deadline, assigned_team_id, "
        "organizations(name), persons(name)"
    ).in_("stage", ["SAL", "SQL", "opp"]).execute()
    sla_leads = sla_res.data or []

    from datetime import datetime as _dt2, timezone as _tz2

    now2 = _dt2.now(_tz2.utc)
    overdue = []
    imminent = []
    ok = []

    teams_map_e = load_teams_map()

    for ld in sla_leads:
        deadline = ld.get("sla_deadline")
        if not deadline:
            ok.append(ld)
            continue
        try:
            dl = dt_parser.isoparse(deadline)
            if dl.tzinfo is None:
                dl = dl.replace(tzinfo=_tz2.utc)
            diff_hours = (dl - now2).total_seconds() / 3600
            if diff_hours < 0:
                overdue.append((ld, diff_hours))
            elif diff_hours < 12:
                imminent.append((ld, diff_hours))
            else:
                ok.append(ld)
        except Exception:
            ok.append(ld)

    col_e1, col_e2, col_e3 = st.columns(3)
    col_e1.metric("🚨 초과", len(overdue))
    col_e2.metric("⚠️ 임박 (12h)", len(imminent))
    col_e3.metric("✅ 여유", len(ok))

    st.markdown("---")

    if overdue:
        st.markdown("#### 🚨 SLA 초과 리드")
        over_df = pd.DataFrame([
            {
                "회사": (ld.get("organizations") or {}).get("name", "-"),
                "담당자": (ld.get("persons") or {}).get("name", "-"),
                "단계": ld["stage"],
                "점수": ld["score"],
                "마감": (ld.get("sla_deadline") or "")[:19].replace("T", " "),
                "초과": f"{abs(diff):.1f}h",
                "배정 팀": teams_map_e.get(ld.get("assigned_team_id"), "-"),
            }
            for ld, diff in sorted(overdue, key=lambda x: x[1])
        ])
        st.dataframe(over_df, use_container_width=True, hide_index=True)

    if imminent:
        st.markdown("#### ⚠️ 임박 (12시간 이내)")
        imm_df = pd.DataFrame([
            {
                "회사": (ld.get("organizations") or {}).get("name", "-"),
                "담당자": (ld.get("persons") or {}).get("name", "-"),
                "단계": ld["stage"],
                "점수": ld["score"],
                "마감": (ld.get("sla_deadline") or "")[:19].replace("T", " "),
                "잔여": f"{diff:.1f}h",
                "배정 팀": teams_map_e.get(ld.get("assigned_team_id"), "-"),
            }
            for ld, diff in sorted(imminent, key=lambda x: x[1])
        ])
        st.dataframe(imm_df, use_container_width=True, hide_index=True)

    if not overdue and not imminent:
        st.info("✅ SLA 임박·초과 리드 없음. 영업 정상 대응 중.")

    st.caption("⚠️ sla_deadline 시드가 없는 리드 = ok 분류. 실제 운영 시 영업 검토 시점에 deadline 설정.")
