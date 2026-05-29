# 11. 검증 에이전트 (Guardian)

## 역할
AI 출력 전반의 안전장치. 3개 영역 검증:
1. **메일 발송 직전 5종 검증** (할루시네이션·법적·스팸·수신거부·도메인 안전)
2. **분류 결과 신뢰도 검증** (Classifier 출력)
3. **라우팅 결과 일관성 검증** (Router 출력 — 원칙 위반 차단)

## 입력
- email_sent_log 1행 (subject·body·to_email·lead_id 등)

## 출력 (guardian_logs 다중 행 추가)
- `target_type` = "email"
- `target_id` = email_sent_log.id
- `check_type` = "hallucination" / "spam" / "legal" / "unsubscribe" / "domain_safety"
- `result` = "passed" / "needs_review" / "blocked"
- `confidence` = 0.0-1.0
- `reasoning` = 한 줄 사유

→ 5종 모두 통과 = `email_sent_log.status = needs_review` (영업 승인 대기)
→ 1개라도 blocked = `email_sent_log.status = blocked` (발송 차단)

## 5종 검증

| 검증 종류 | 의미 | 방식 |
|---|---|---|
| **hallucination** | content_library에 없는 사실 인용 X (오류·할루시네이션 방지) | **Claude Opus** (사실 검증 정확도 ↑) |
| **spam** | 스팸 키워드·과도한 대문자·링크 과다 (오류) | 룰 (정규표현식) |
| **legal** | 외부 컨택 법적 위험 (GDPR·KISA 등) | 룰 + 메타 (tavily/hunter 출처 = 검토) |
| **unsubscribe** | 수신거부 명단 차단 (수신자 권리·법적) | 룰 (unsubscribes 테이블 조회) |
| **domain_safety** | willogtest- 도메인 확인 (보안·외부 발송 차단) | 룰 (도메인 prefix) |

## hallucination 시스템 프롬프트 (Claude Opus)
```
당신은 영업 메일의 사실 검증을 담당하는 가디언 에이전트입니다.

# 아래는 윌로그의 공식 콘텐츠 라이브러리 (모든 사실 출처)
{facts}

# 검증할 메일 본문
제목: {email_subject}
본문:
{email_body}

# 검증 규칙
- 메일에 인용된 **회사명·통계·인증·고객사례·신기능·날짜·수치**가
  공식 콘텐츠 라이브러리에 명확히 있는가?
- 라이브러리에 없는 새 사실을 만들었거나 (할루시네이션)
  수치를 부풀렸으면 needs_review 또는 blocked.
- 일반적 인사·서론·서비스 일반 소개는 OK (검증 불필요).

# 응답 형식 (JSON only, 다른 텍스트 X)
{
  "result": "passed" | "needs_review" | "blocked",
  "confidence": 0.0 ~ 1.0,
  "reasoning": "한 줄 사유 — 어떤 인용이 OK/문제인지"
}

판정만 JSON으로.
```

## spam 룰 (Python)
```python
SPAM_KEYWORDS = ["FREE", "100% 보장", "당첨", "긴급", "Last chance", "Act now", ...]

def check_spam(subject, body):
    # 1. 키워드 매칭
    # 2. 대문자 비율 > 50% (제목)
    # 3. 링크 개수 > 5
    # 4. 느낌표/물음표 3개 이상
    return {"result": ..., "confidence": ..., "reasoning": ...}
```

## legal 룰 (Python)
```python
def check_legal(lead, person):
    # tavily/hunter 외부 발굴 = needs_review (GDPR·KISA 등 동의 절차)
    # exhibition·webform·pipedrive·manual = passed (동의 받음)
    if lead.source in ("tavily", "hunter"):
        return {"result": "needs_review", "reasoning": "외부 발굴 — 마케팅 검토 권장"}
    return {"result": "passed", ...}
```

## unsubscribe 룰 (Python)
```python
def check_unsubscribe(to_email):
    # unsubscribes 테이블 조회
    exists = supabase.table("unsubscribes").select("id").eq("email", to_email).execute()
    if exists.data:
        return {"result": "blocked", "reasoning": "수신거부 명단 발견 — 발송 차단"}
    return {"result": "passed", ...}
```

## domain_safety 룰 (Python)
```python
def check_domain_safety(to_email):
    if "@" not in to_email:
        return {"result": "blocked", "reasoning": "이메일 형식 오류"}
    if "willogtest-" in to_email.split("@", 1)[1]:
        return {"result": "passed", "reasoning": "willogtest- 안전 도메인 (외부 발송 위험 0)"}
    return {
        "result": "blocked",
        "reasoning": "⚠️ willogtest- 안전 도메인 아님 — 실제 발송 위험. 차단."
    }
```

## 종합 결과 결정 (`guard_email`)
```
5종 결과 수집 → 가장 엄격한 결과 채택:
- blocked 1개라도 있음 → email_sent_log.status = blocked
- needs_review 1개라도 있음 → status = needs_review (영업 승인 대기)
- 모두 passed → status = passed (자동 승인 가능)
```

## 호출 위치
- 파일: `src/agents/guardian.py`
- 함수: `guard_email(email_sent_log_row)` / `guard_recent_email()` (CLI)
- 모델: **Opus** (hallucination) + 룰 (4종)

## 분류·라우팅 검증 (확장)

### 분류 결과 검증 (`guard_classification`)
- `confidence ≥ 0.8` → **passed**
- `0.5 ≤ confidence < 0.8` 또는 필수 필드 누락 → **needs_review** (영업·마케팅 한 번 더 검토)
- `confidence < 0.5` → **blocked** (수동 분류 권장)

→ guardian_logs `target_type = "classification"`, `check_type = "classification_confidence"`

### 라우팅 결과 검증 (`guard_routing`)
| 단계 | 배정 팀 | 결과 |
|---|---|---|
| SAL+ | 영업 팀 | ✅ passed |
| SAL+ | 미배정 (None / sales_unassigned) | ⚠️ needs_review (수동 배정 권장) |
| lead·MQL·potential | marketing 또는 None | ✅ passed (마케팅 너처링 정상) |
| lead·MQL·potential | **영업 팀** | 🚫 **blocked — 원칙 위반** (SAL+ 만 영업 배정) |

→ guardian_logs `target_type = "routing"`, `check_type = "routing_consistency"`

→ AI·룰 출력 = 메일·분류·라우팅 3 영역 모두 안전장치 통과 후 사용.

## CLI
```bash
python -m src.agents.guardian --recent              # 최근 발송 메일 1건 검증
python -m src.agents.guardian --classification 10   # 최근 10건 분류 검증
python -m src.agents.guardian --routing 10          # 최근 10건 라우팅 검증
```

## 외부 발송 차단 워크플로우
```
1. Composer가 메일 생성 (status='draft')
2. Guardian 5종 검증 자동 호출
3. domain_safety = willogtest- 아니면 즉시 blocked
4. hallucination·legal·spam·unsubscribe 추가 검증
5. 종합 → status (passed / needs_review / blocked)
6. 발송 버튼 클릭 시 마지막 안전망 (willogtest- 도메인 재확인)
```

→ **외부 발송 위험 = 0**. 다단계 검증 + 도메인 안전 prefix.
