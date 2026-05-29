"""템플릿 블록 에디터 — 새 리비전 / 새 템플릿 모두 처리"""
from __future__ import annotations
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components


AVAILABLE_VARS = [
    "{회사명}", "{담당자}", "{담당자_이름}", "{직책}",
    "{산업}", "{국가}", "{이해관계자}",
    "{신규기능}", "{사례}", "{트렌드}", "{서비스}",
    "{발신자}", "{회신_시각}", "{unsubscribe_url}",
]

SECTION_EMOJI = {"case_study": "🏢", "trend": "📈", "new_feature": "✨", "company": "🏛"}
SECTION_COLOR = {"case_study": "#ff8c00", "trend": "#196bff", "new_feature": "#28a745", "company": "#888"}
BLOCK_LIMIT = 5


def _lib_html(c: dict) -> str:
    emoji = SECTION_EMOJI.get(c["type"], "📄")
    color = SECTION_COLOR.get(c["type"], "#888")
    return (
        f'<div style="background:#f9f9f9;padding:16px;border-left:4px solid {color};margin:16px 0;">\n'
        f'  <strong>{emoji} {c["title"]}</strong><br>\n'
        f'  <p>{c["body"]}</p>\n'
        f'</div>'
    )


def _lib_plain(c: dict) -> str:
    emoji = SECTION_EMOJI.get(c["type"], "📄")
    return f"{emoji} {c['title']}\n{c['body']}"


def _plain_to_html(text: str) -> str:
    """Plain text → HTML <p> 감싸기"""
    if not text:
        return ""
    paragraphs = text.split("\n\n")
    return "\n".join(
        f"<p>{p.replace(chr(10), '<br>')}</p>"
        for p in paragraphs if p.strip()
    )


def _html_to_plain(html: str) -> str:
    """HTML → Plain text (html2text)"""
    if not html:
        return ""
    try:
        import html2text
        h = html2text.HTML2Text()
        h.ignore_links = False
        h.body_width = 0
        return h.handle(html).strip()
    except Exception:
        import re
        return re.sub(r"<[^>]+>", "", html).strip()


def _render_block(block: dict, cl_id_to_obj: dict, output_format: str) -> str:
    """블록 → output_format(html/plain)에 맞춰 렌더링"""
    if block["type"] == "library":
        c = cl_id_to_obj.get(block.get("content_id"))
        if not c:
            return ""
        return _lib_html(c) if output_format == "html" else _lib_plain(c)

    body = block.get("body", "")
    if not body:
        return ""

    block_format = block.get("format_override") or output_format
    if output_format == "html":
        return body if block_format == "html" else _plain_to_html(body)
    else:  # plain output
        return _html_to_plain(body) if block_format == "html" else body


def _block_list_editor(blocks_key: str, prefix: str, cl_all: list, cl_id_to_obj: dict, is_html: bool):
    """블록 리스트 UI (공통 — 새 리비전 / 새 템플릿 둘 다 사용)"""
    if blocks_key not in st.session_state:
        st.session_state[blocks_key] = []
    blocks = st.session_state[blocks_key]

    for i, block in enumerate(blocks):
        with st.container(border=True):
            head_cols = st.columns([6, 0.7, 0.7, 0.7])
            with head_cols[0]:
                btype_label = "📚 콘텐츠 카드" if block["type"] == "library" else "✏️ 직접 작성"
                st.markdown(f"**블록 #{i+1}** — {btype_label}")
            with head_cols[1]:
                if st.button("↑", key=f"up_{prefix}_{i}", disabled=(i == 0)):
                    blocks[i], blocks[i-1] = blocks[i-1], blocks[i]
                    st.rerun()
            with head_cols[2]:
                if st.button("↓", key=f"dn_{prefix}_{i}", disabled=(i == len(blocks) - 1)):
                    blocks[i], blocks[i+1] = blocks[i+1], blocks[i]
                    st.rerun()
            with head_cols[3]:
                if st.button("🗑", key=f"del_{prefix}_{i}"):
                    blocks.pop(i)
                    st.rerun()

            if block["type"] == "library":
                type_filter = st.selectbox(
                    "콘텐츠 타입 필터",
                    ["전체", "case_study", "trend", "new_feature", "company"],
                    key=f"filt_{prefix}_{i}",
                )
                cl_filt = [c for c in cl_all if type_filter == "전체" or c["type"] == type_filter]
                if not cl_filt:
                    st.warning("해당 타입 콘텐츠 없음")
                    continue
                options = [c["id"] for c in cl_filt]
                current_idx = options.index(block.get("content_id")) if block.get("content_id") in options else 0
                picked_id = st.selectbox(
                    "콘텐츠 카드 선택",
                    options=options,
                    index=current_idx,
                    format_func=lambda cid: f"[{cl_id_to_obj[cid]['type']}] {cl_id_to_obj[cid]['title']}",
                    key=f"libpick_{prefix}_{i}",
                )
                block["content_id"] = picked_id
                c = cl_id_to_obj.get(picked_id)
                if c:
                    emoji = SECTION_EMOJI.get(c["type"], "📄")
                    preview = c["body"][:140] + ("..." if len(c["body"]) > 140 else "")
                    st.caption(f"{emoji} {c['title']} · {preview}")
            else:
                # 블록 단위 형식 오버라이드 (직접 작성 블록만)
                default_label = "🎨 HTML" if is_html else "📝 Plain"
                fmt_options = [
                    f"기본 ({default_label} — 전체 본문 형식 따름)",
                    "📝 Plain 오버라이드",
                    "🎨 HTML 오버라이드",
                ]
                current_override = block.get("format_override")
                default_idx = 0 if not current_override else (1 if current_override == "plain" else 2)
                picked_fmt = st.radio(
                    "이 블록 형식",
                    fmt_options,
                    index=default_idx,
                    horizontal=True,
                    key=f"bfmt_{prefix}_{i}",
                )
                if picked_fmt.startswith("기본"):
                    block.pop("format_override", None)
                    effective_html = is_html
                elif "Plain" in picked_fmt:
                    block["format_override"] = "plain"
                    effective_html = False
                else:
                    block["format_override"] = "html"
                    effective_html = True

                if effective_html:
                    block["body"] = st.text_area(
                        "본문 HTML 코드 (직접 작성)",
                        value=block.get("body", ""),
                        height=180,
                        placeholder='<p>안녕하세요, {담당자}님.</p>\n<p>{회사명}의 {산업} 운영...</p>\n<a href="https://calendly.com/...">15분 데모</a>',
                        key=f"txtblock_{prefix}_{i}",
                        help="HTML 태그 직접 입력 (예: <p>·<div>·<a>·<table>)",
                    )
                else:
                    block["body"] = st.text_area(
                        "본문 (Plain text)",
                        value=block.get("body", ""),
                        height=140,
                        placeholder="안녕하세요, {담당자}님.\n\n{회사명}의 {산업} 운영에...",
                        key=f"txtblock_{prefix}_{i}",
                    )

    # ➕ 추가 버튼
    add_disabled = len(blocks) >= BLOCK_LIMIT
    add_cols = st.columns(2)
    with add_cols[0]:
        if st.button(
            "➕ 콘텐츠 카드 블록 추가",
            disabled=add_disabled,
            use_container_width=True,
            key=f"add_lib_{prefix}",
        ):
            blocks.append({"type": "library", "content_id": (cl_all[0]["id"] if cl_all else None)})
            st.rerun()
    with add_cols[1]:
        if st.button(
            "➕ 직접 작성 블록 추가",
            disabled=add_disabled,
            use_container_width=True,
            key=f"add_txt_{prefix}",
        ):
            blocks.append({"type": "text", "body": ""})
            st.rerun()

    if add_disabled:
        st.warning(f"⚠️ 블록 {BLOCK_LIMIT}개 limit 도달")
    else:
        st.caption(f"현재 {len(blocks)}/{BLOCK_LIMIT} 블록")

    return blocks


def _combined_preview_and_vars(supabase, new_body: str, is_html: bool, prefix: str, cl_all: list):
    """합쳐진 본문 미리보기 + 변수 치환 미리보기 (공통)"""
    if not new_body:
        return

    st.markdown("---")
    st.markdown("##### 🖼 합쳐진 본문 미리보기")
    if is_html:
        try:
            components.html(
                f"<div style='font-family:sans-serif;max-width:700px;margin:0 auto;padding:16px'>{new_body}</div>",
                height=500, scrolling=True,
            )
        except Exception:
            st.markdown(new_body, unsafe_allow_html=True)
    else:
        st.text(new_body)

    st.markdown("---")
    st.markdown("##### 🔧 변수 치환 미리보기 (샘플 리드)")
    sample_leads_res = supabase.table("leads").select(
        "id, organizations(name), persons(name)"
    ).limit(15).execute()
    sample_options = [
        (l["id"], f"{(l.get('organizations') or {}).get('name', '?')} - {(l.get('persons') or {}).get('name', '?')}")
        for l in (sample_leads_res.data or [])
    ]
    if not sample_options:
        return
    sample_picked = st.selectbox(
        "샘플 리드",
        options=range(len(sample_options)),
        format_func=lambda i: sample_options[i][1],
        key=f"sample_pick_{prefix}",
    )
    sample_lead_id = sample_options[sample_picked][0]
    lead_full = supabase.table("leads").select(
        "*, persons(*), organizations(*)"
    ).eq("id", sample_lead_id).execute()
    if not lead_full.data:
        return
    from src.agents.template_renderer import render_with_preview
    preview_result = render_with_preview(new_body, lead_full.data[0], cl_all[:5])
    tab_render, tab_plain, tab_vars = st.tabs(
        ["🖼 치환 후 렌더링", "📄 Plain 버전", "🔍 변수 사용 현황"]
    )
    with tab_render:
        try:
            components.html(
                preview_result["rendered_html"] or preview_result["rendered_plain"],
                height=500, scrolling=True,
            )
        except Exception:
            st.markdown(
                preview_result["rendered_html"] or preview_result["rendered_plain"],
                unsafe_allow_html=True,
            )
    with tab_plain:
        st.text(preview_result["rendered_plain"])
    with tab_vars:
        st.markdown(
            "✅ **사용 변수**: " +
            (", ".join(f"`{v}`" for v in preview_result['variables_used']) or "없음")
        )
        if preview_result["variables_missing"]:
            st.warning(
                "⚠️ **매칭 안 된 변수**: " +
                ", ".join(f"`{v}`" for v in preview_result['variables_missing'])
            )


def render_block_editor(supabase, sel_template_id: str, sel_template: dict) -> None:
    """기존 템플릿의 새 리비전 작성"""
    st.markdown("---")
    with st.expander("✏️ 새 리비전 작성 (블록 에디터 · 최대 5개)"):
        st.caption(
            "사용 가능 변수: " +
            " · ".join(f"`{v}`" for v in AVAILABLE_VARS) +
            " — 메일 작성 시 자동 치환"
        )

        rev_format = st.radio(
            "본문 형식 (기본값 — 블록별 오버라이드 가능)",
            ["📝 Plain text (콜드·너처링 권장)", "🎨 HTML (뉴스레터·자료 발송)"],
            horizontal=True,
            key=f"rev_format_{sel_template_id}",
        )
        is_html = rev_format.startswith("🎨")

        new_subject = st.text_input(
            "제목",
            placeholder="예: [{회사명}] 콜드체인 모니터링 자료 — {신규기능}",
            key=f"new_subj_{sel_template_id}",
        )

        st.markdown("##### 📦 본문 블록 (최대 5개)")
        st.caption("➕ 콘텐츠 카드 또는 직접 작성 추가 · ↑↓ 순서 · 🗑 삭제 · 직접 작성 블록은 형식 오버라이드 가능")

        cl_all = supabase.table("content_library").select(
            "id, type, title, body"
        ).execute().data or []
        cl_id_to_obj = {c["id"]: c for c in cl_all}

        blocks_key = f"blocks_{sel_template_id}"
        prefix = str(sel_template_id)
        blocks = _block_list_editor(blocks_key, prefix, cl_all, cl_id_to_obj, is_html)

        # 본문 합치기
        output_fmt = "html" if is_html else "plain"
        valid_blocks = [
            b for b in blocks
            if (b["type"] == "text" and b.get("body")) or (b["type"] == "library" and b.get("content_id"))
        ]
        new_body = "\n\n".join(
            _render_block(b, cl_id_to_obj, output_fmt) for b in valid_blocks
        )

        _combined_preview_and_vars(supabase, new_body, is_html, prefix, cl_all)

        change_reason = st.text_input(
            "변경 사유",
            placeholder="예: 위고비 트렌드 반영 v2",
            key=f"change_reason_{sel_template_id}",
        )

        used_vars = [v for v in AVAILABLE_VARS if v in (new_subject or "") + (new_body or "")]
        cited_section_types = list({
            cl_id_to_obj[b["content_id"]]["type"]
            for b in blocks
            if b["type"] == "library" and b.get("content_id") and b["content_id"] in cl_id_to_obj
        })

        if st.button("➕ 새 리비전 저장", type="primary", key=f"save_rev_{sel_template_id}"):
            if not new_subject or not new_body:
                st.error("⚠️ 제목·본문 필수 — 블록을 1개 이상 추가하세요")
            else:
                next_rev = (sel_template["current_revision"] or 0) + 1
                supabase.table("email_template_revisions").insert({
                    "template_id": sel_template_id,
                    "revision_no": next_rev,
                    "subject": new_subject,
                    "body": new_body,
                    "variables": used_vars,
                    "change_reason": change_reason or None,
                    "ai_suggested": False,
                    "metadata": {
                        "body_format": "html" if is_html else "plain",
                        "content_sections": cited_section_types,
                        "blocks_used": len(valid_blocks),
                    },
                }).execute()
                supabase.table("email_templates").update({
                    "current_revision": next_rev,
                    "updated_at": datetime.now().isoformat(),
                }).eq("id", sel_template_id).execute()
                st.session_state[blocks_key] = []
                st.success(f"✅ v{next_rev} 저장됨 (블록 {len(valid_blocks)}개 합침)")
                st.rerun()


def render_new_template_editor(supabase) -> None:
    """새 템플릿 추가 — 블록 에디터로 마스터+v1 한 번에 생성"""
    with st.expander("➕ 새 템플릿 추가 (블록 에디터 · 마스터+v1 한 번에)"):
        st.caption("📌 이름·타입·언어 + 블록으로 본문 작성 → 추가 버튼 1번 = 템플릿 마스터 + v1 리비전 동시 생성")

        t_name = st.text_input("템플릿 이름 *", placeholder="예: cold_pharma_jp", key="new_tmpl_name")
        col_n1, col_n2, col_n3 = st.columns(3)
        t_type = col_n1.selectbox(
            "타입",
            ["cold", "nurturing", "meeting_proposal", "cx_response"],
            key="new_tmpl_type",
        )
        t_lang = col_n2.selectbox("언어", ["ko", "en", "ja", "zh"], key="new_tmpl_lang")
        t_format = col_n3.radio(
            "본문 형식 (기본값)",
            ["📝 Plain", "🎨 HTML"],
            horizontal=True,
            key="new_tmpl_format",
        )
        is_html = t_format.startswith("🎨")

        st.caption(
            "사용 가능 변수: " +
            " · ".join(f"`{v}`" for v in AVAILABLE_VARS)
        )

        t_subject = st.text_input(
            "제목",
            placeholder="예: [{회사명}] 콜드체인 모니터링 — {신규기능}",
            key="new_tmpl_subject",
        )

        st.markdown("##### 📦 본문 블록 (최대 5개)")
        st.caption("➕ 콘텐츠 카드 또는 직접 작성 추가 · ↑↓ 순서 · 🗑 삭제 · 직접 작성 블록은 형식 오버라이드 가능")

        cl_all = supabase.table("content_library").select(
            "id, type, title, body"
        ).execute().data or []
        cl_id_to_obj = {c["id"]: c for c in cl_all}

        blocks_key = "blocks_new_tmpl"
        prefix = "newtmpl"
        blocks = _block_list_editor(blocks_key, prefix, cl_all, cl_id_to_obj, is_html)

        output_fmt = "html" if is_html else "plain"
        valid_blocks = [
            b for b in blocks
            if (b["type"] == "text" and b.get("body")) or (b["type"] == "library" and b.get("content_id"))
        ]
        new_body = "\n\n".join(
            _render_block(b, cl_id_to_obj, output_fmt) for b in valid_blocks
        )

        _combined_preview_and_vars(supabase, new_body, is_html, prefix, cl_all)

        used_vars = [v for v in AVAILABLE_VARS if v in (t_subject or "") + (new_body or "")]
        cited_section_types = list({
            cl_id_to_obj[b["content_id"]]["type"]
            for b in blocks
            if b["type"] == "library" and b.get("content_id") and b["content_id"] in cl_id_to_obj
        })

        if st.button("➕ 새 템플릿 추가", type="primary", key="new_tmpl_submit"):
            if not t_name or not t_subject or not new_body:
                st.error("⚠️ 이름·제목·본문(블록 1개 이상) 필수")
            else:
                exist = supabase.table("email_templates").select("id").eq("name", t_name).execute()
                if exist.data:
                    st.error(f"⚠️ 이미 존재하는 이름: {t_name}")
                else:
                    new_tmpl = supabase.table("email_templates").insert({
                        "name": t_name,
                        "type": t_type,
                        "language": t_lang,
                        "current_revision": 1,
                        "status": "active",
                    }).execute()
                    new_tmpl_id = new_tmpl.data[0]["id"]
                    supabase.table("email_template_revisions").insert({
                        "template_id": new_tmpl_id,
                        "revision_no": 1,
                        "subject": t_subject,
                        "body": new_body,
                        "variables": used_vars,
                        "change_reason": "초기 생성 (블록 에디터)",
                        "ai_suggested": False,
                        "metadata": {
                            "body_format": "html" if is_html else "plain",
                            "content_sections": cited_section_types,
                            "blocks_used": len(valid_blocks),
                        },
                    }).execute()
                    st.session_state[blocks_key] = []
                    st.success(f"✅ {t_name} 템플릿 + v1 리비전 동시 생성됨 ({len(valid_blocks)} 블록)")
                    st.rerun()
