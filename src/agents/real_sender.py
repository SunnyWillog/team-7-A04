"""실 발송 — sunny@willog.io 전용 (화이트리스트 강제)

⚠️ 메모리 룰: 외부 발송 절대 금지. 단 본인 확인 후 sunny@willog.io 만 허용.
- 받는 사람 화이트리스트: ["sunny@willog.io"]
- 다른 주소로 호출 = 즉시 raise Exception
- 발송 방식: 일반 SMTP (Gmail·네이버·카카오·SendGrid 모두 가능)
  - `.env`의 SMTP_HOST·SMTP_PORT·SMTP_USER·SMTP_PASSWORD 사용
  - (호환) GMAIL_USER·GMAIL_APP_PASSWORD 도 fallback 지원
- email_sent_log.metadata.real_send = true 명시
"""
from __future__ import annotations
import os
import smtplib
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
sb = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SERVICE_ROLE_KEY"))


# ─────────────────────────────────────────────
# 화이트리스트 — 절대 변경 X
# ─────────────────────────────────────────────
ALLOWED_RECIPIENTS = {"sunny@willog.io"}


def send_real_email(
    to_email: str,
    subject: str,
    body: str,
    body_format: str = "plain",  # "plain" or "html"
    from_email: str | None = None,
) -> dict:
    """실 발송 — 화이트리스트 + Gmail SMTP

    Args:
        to_email: 받는 사람 (sunny@willog.io 만 허용)
        subject: 제목
        body: 본문
        body_format: "plain" or "html"
        from_email: 발신자 (기본 = GMAIL_USER)

    Returns:
        {"success": True/False, "message": "...", "to": "...", "sent_at": "..."}

    Raises:
        ValueError: 받는 사람이 화이트리스트에 없을 때
    """
    # 1️⃣ 화이트리스트 강제 (다른 주소 = 즉시 차단)
    if to_email not in ALLOWED_RECIPIENTS:
        raise ValueError(
            f"⛔ 발송 차단 — 받는 사람 '{to_email}'은 화이트리스트에 없음. "
            f"허용된 주소: {ALLOWED_RECIPIENTS}"
        )

    # 2️⃣ SMTP 자격 확인 (Gmail·네이버·카카오·SendGrid 모두 호환)
    smtp_host = os.getenv("SMTP_HOST") or "smtp.gmail.com"
    smtp_port = int(os.getenv("SMTP_PORT") or "465")
    smtp_user = os.getenv("SMTP_USER") or os.getenv("GMAIL_USER")
    smtp_password = os.getenv("SMTP_PASSWORD") or os.getenv("GMAIL_APP_PASSWORD")

    if not smtp_user or not smtp_password:
        return {
            "success": False,
            "message": (
                "⚠️ SMTP 자격 .env 미설정 — "
                "SMTP_HOST·SMTP_PORT·SMTP_USER·SMTP_PASSWORD 추가 필요"
            ),
            "to": to_email,
        }

    # 발신자 — SendGrid 등은 Sender Verification 인증한 주소 필요
    # 우선순위: from_email 인자 > SMTP_FROM > smtp_user (Gmail 호환)
    sender = from_email or os.getenv("SMTP_FROM") or smtp_user

    # 3️⃣ 메시지 구성
    msg = MIMEMultipart("alternative")
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject

    if body_format == "html":
        msg.attach(MIMEText(body, "html", "utf-8"))
    else:
        msg.attach(MIMEText(body, "plain", "utf-8"))

    # 4️⃣ SMTP 발송 (SSL or TLS)
    try:
        if smtp_port == 465:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=30) as smtp:
                smtp.login(smtp_user, smtp_password.replace(" ", ""))
                smtp.send_message(msg)
        else:
            # 587 = TLS
            with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as smtp:
                smtp.starttls()
                smtp.login(smtp_user, smtp_password.replace(" ", ""))
                smtp.send_message(msg)
        return {
            "success": True,
            "message": f"✅ {to_email} 발송 완료 (via {smtp_host})",
            "to": to_email,
            "from": sender,
            "smtp_host": smtp_host,
            "sent_at": datetime.now().isoformat(),
        }
    except smtplib.SMTPAuthenticationError as e:
        return {
            "success": False,
            "message": (
                f"⚠️ SMTP 인증 실패 ({smtp_host}) — "
                f"ID/비밀번호·App Password·SMTP 사용 설정 확인: {e}"
            ),
            "to": to_email,
        }
    except Exception as e:
        return {
            "success": False,
            "message": f"⚠️ SMTP 오류 ({smtp_host}): {e}",
            "to": to_email,
        }


def send_from_log_id(log_id: str) -> dict:
    """email_sent_log 1행 ID로 실 발송 — UI 버튼에서 호출

    1. log_id로 row 조회
    2. to_email 화이트리스트 검증
    3. send_real_email() 호출
    4. 성공 시 email_sent_log.metadata.real_send=true 갱신
    """
    row = sb.table("email_sent_log").select("*").eq("id", log_id).execute()
    if not row.data:
        return {"success": False, "message": f"⛔ log_id {log_id} 없음"}

    log = row.data[0]
    to_email = log.get("to_email", "")

    if to_email not in ALLOWED_RECIPIENTS:
        return {
            "success": False,
            "message": (
                f"⛔ 이 메일의 받는 사람 '{to_email}'은 화이트리스트에 없음. "
                f"데모 발송은 sunny@willog.io 메일에만 가능."
            ),
        }

    body_format = (log.get("metadata") or {}).get("body_format", "plain")
    result = send_real_email(
        to_email=to_email,
        subject=log.get("subject", ""),
        body=log.get("body", ""),
        body_format=body_format,
    )

    if result["success"]:
        # metadata.real_send=true 기록
        new_meta = dict(log.get("metadata") or {})
        new_meta["real_send"] = True
        new_meta["real_sent_at"] = result["sent_at"]
        sb.table("email_sent_log").update({
            "status": "sent",
            "sent_at": result["sent_at"],
            "metadata": new_meta,
        }).eq("id", log_id).execute()

    return result


def send_demo_email_to_sunny(
    subject: str = "[A-04 데모] 콜드메일 자동 발송 테스트",
    body: str | None = None,
    body_format: str = "html",
) -> dict:
    """별도 데모 — log row 없이 직접 sunny@willog.io 로 발송 (UI 빠른 테스트)"""
    if body is None:
        body = """
        <div style="font-family:'Noto Sans KR',sans-serif;max-width:600px;margin:0 auto;padding:24px;">
          <h2 style="color:#196bff;">🤖 A-04 콜드메일 에이전트 — 실 발송 테스트</h2>
          <p>이 메일은 윌로그 A-04 콜드메일 & 리드 수집 에이전트의 <strong>실 발송 기능 시연용</strong>입니다.</p>
          <p>구성:</p>
          <ul>
            <li>11 에이전트 협력 (의도→쿼리→수집→정제→분류→스코어→생애주기→라우팅→메일→너처링→검증)</li>
            <li>10 화면 대시보드 (Streamlit)</li>
            <li>5종 검증 에이전트 (할루시네이션·수신거부·법적·스팸·도메인 안전)</li>
            <li>Gmail SMTP 실 발송 — sunny@willog.io 화이트리스트 전용</li>
          </ul>
          <p style="color:#888;font-size:13px;margin-top:24px;">
            발송 시각: {sent_at}<br>
            ⚠️ 받는 사람 화이트리스트로 외부 발송 위험 0
          </p>
        </div>
        """.format(sent_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    return send_real_email(
        to_email="sunny@willog.io",
        subject=subject,
        body=body,
        body_format=body_format,
    )


if __name__ == "__main__":
    """CLI 테스트 — python -m src.agents.real_sender"""
    print("🎬 sunny@willog.io 데모 발송 테스트")
    print(f"화이트리스트: {ALLOWED_RECIPIENTS}")
    result = send_demo_email_to_sunny()
    print(result)
