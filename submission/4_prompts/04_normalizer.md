# 04. 정제 (Normalizer)

## 역할
수집 결과 raw 데이터 → 표준화·중복 제거·유효성 검증. **룰 위주** (Claude 호출 없음 — 결정적·빠름·저비용).

## 입력
- 수집 raw dict (회사명·도메인·이메일·메모 등)

## 출력
- 정규화된 dict (회사명 표준·도메인 정규·유효성 검증·`willogtest-` 안전 변환·중복 체크)

## 5종 룰

| 룰 | 처리 |
|---|---|
| **회사명 표준화** | "(주)ABC" / "주식회사 ABC" / "ABC Co. Ltd" → "ABC" |
| **도메인 정규화** | "https://www.abc.com/" → "abc.com" |
| **이메일 유효성** | 형식 (`local@domain`) + 도메인 유효성 |
| **DB 중복 체크** | 기존 organizations / persons 테이블 조회 |
| **willogtest- 안전 변환** | 모든 도메인 자동 prefix (외부 발송 차단) |

## 핵심 함수
```python
COMPANY_SUFFIX_PATTERNS = [
    r"^\(주\)\s*", r"^주식회사\s*", r"^㈜\s*",
    r"\s*주식회사\s*$", r"\s*\(주\)\s*$",
    r"\s*Inc\.?\s*$", r"\s*Corp\.?\s*$",
    r"\s*Co\.?\s*Ltd\.?\s*$", r"\s*Ltd\.?\s*$",
    r"\s*LLC\.?\s*$", r"\s*GmbH\s*$",
]


def normalize_company_name(name: str) -> str:
    """'주식회사 ABC' → 'ABC'"""

def normalize_domain(domain: str) -> str:
    """'https://www.abc.com/' → 'abc.com'"""

def safe_domain(domain: str) -> str:
    """모든 도메인 → 'willogtest-{domain}' (외부 발송 차단)"""

def safe_email(email: str) -> str:
    """이메일 형식 검증 + 안전 도메인 변환"""

def check_company_exists(name, domain) -> dict | None:
    """기존 DB 조회 — 회사명·도메인 일치"""

def check_email_exists(email) -> bool:
    """기존 DB 조회 — 이메일 중복"""
```

## 왜 룰만 쓰는가
- **속도**: Claude 호출 = ~1초/건, 룰 = ~1ms/건. 수집 100건 = 룰 100ms vs Claude 100초
- **결정성**: 같은 입력 → 같은 출력 (LLM 환각 X)
- **저비용**: 룰 = $0, Claude Sonnet = ~$0.005/건
- **유지보수**: 정규표현식 = 명시적·검증 가능

## 호출 위치
- 파일: `src/agents/normalizer.py`
- collector·classifier·composer 모두 normalizer 호출 후 처리

## 모델
- **룰만** (Python). Claude 호출 X.
