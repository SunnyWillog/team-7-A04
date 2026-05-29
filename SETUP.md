# 🚀 A-04 셋업 가이드 — Phase 1 인프라

> 5/27 시작 / 5/29 마감
> 본인 진행 + 내가 코드·구조 지원

---

## Step 1. 외부 SaaS 가입 (본인 진행, 60분)

가입 후 각 키를 `.env`에 입력.

### 1) Supabase (DB + Vector) — 5분
- 가입: <https://supabase.com>
- GitHub 또는 Google 계정 로그인
- **새 프로젝트 생성**:
  - Name: `willog-coldmail`
  - Region: `Northeast Asia (Seoul)` 권장
  - Database password 메모
- 프로젝트 → Settings → API
  - **Project URL** 복사 → `SUPABASE_URL`
  - **anon public key** 복사 → `SUPABASE_ANON_KEY`
  - **service_role key** 복사 → `SUPABASE_SERVICE_ROLE_KEY` (⚠️ 비밀)

### 2) Anthropic Claude API — 5분 (+ 결제 카드)
- 가입: <https://console.anthropic.com>
- Settings → API Keys → Create Key
- **`ANTHROPIC_API_KEY`** 복사
- Billing → 결제 카드 등록 (5달러 크레딧 + 해커톤 예상 5-20달러)

### 3) n8n Cloud (워크플로우) — 5분
- 가입: <https://n8n.cloud>
- 무료 trial (14일) — 5/29 안에 OK
- 또는 Self-hosted Docker (아래 Step 2 참고)
- **N8N_BASE_URL** 메모

### 4) Tavily (검색) — 5분
- 가입: <https://tavily.com>
- Dashboard → API Key
- **`TAVILY_API_KEY`** 복사 (무료 1,000/월)

### 5) Hunter (이메일 추출) — 5분
- 가입: <https://hunter.io>
- API → API Key
- **`HUNTER_API_KEY`** 복사 (무료 50 credits/월)

### 6) Slack 봇 — 10분
- <https://api.slack.com/apps> → **Create New App** → "From scratch"
- App Name: `coldmail-bot`
- Workspace: 회사 (가능 시) 또는 본인 개인 workspace
- **OAuth & Permissions**:
  - Bot Token Scopes 추가:
    - `chat:write` (메시지 발송)
    - `commands` (slash command)
    - `app_mentions:read` (자연어 호출)
    - `users:read.email` (이메일→User ID 매칭)
    - `im:history` (DM)
- **Install to Workspace**
- **Bot User OAuth Token** 복사 → `SLACK_BOT_TOKEN`
- Settings → Basic Information → **Signing Secret** 복사 → `SLACK_SIGNING_SECRET`

### 7) Gmail SMTP (안전 옵션) — 5분
- **옵션 A**: 본인 Gmail
  - Google 계정 → 보안 → 2단계 인증 ON
  - App Passwords → 새 비밀번호 생성 → `GMAIL_APP_PASSWORD`
- **옵션 B (권장 안전 옵션)**: Mailtrap
  - <https://mailtrap.io> 가입
  - Sandbox → SMTP credentials → 환경변수에 입력
  - **가짜 SMTP = 외부로 메일 안 나감** (안전)

---

## Step 2. 로컬 환경 (Python)

### 2-1) Python 환경 만들기
```bash
cd /Users/willog/projects/willog-ai-hackathon

# 가상환경 생성
python3 -m venv venv

# 활성화
source venv/bin/activate

# 패키지 설치
pip install -r requirements.txt
```

### 2-2) 환경 변수 파일 만들기
```bash
# 템플릿 복사
cp .env.example .env

# .env 편집 (위 Step 1에서 받은 키들 입력)
nano .env  # 또는 VS Code: code .env
```

### 2-3) (선택) n8n Self-hosted (Docker)
```bash
# Docker로 로컬 실행
docker run -it --rm \
  --name n8n \
  -p 5678:5678 \
  -v n8n_data:/home/node/.n8n \
  n8nio/n8n

# 브라우저: http://localhost:5678
```

---

## Step 3. 연결 확인

```bash
# 가상환경 활성화 후
python3 -c "
from supabase import create_client
import os
from dotenv import load_dotenv
load_dotenv()

supabase = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_ANON_KEY')
)
print('Supabase 연결 OK:', supabase)
"
```

```bash
# Claude API 테스트
python3 -c "
from anthropic import Anthropic
import os
from dotenv import load_dotenv
load_dotenv()

client = Anthropic(api_key=os.getenv('ANTHROPIC_API_KEY'))
print('Claude API OK')
"
```

---

## 폴더 구조

```
willog-ai-hackathon/
├── analysis/              # 분석 자료
├── src/
│   ├── agents/            # 11 에이전트 프롬프트·로직
│   ├── dashboard/         # Streamlit 대시보드
│   ├── slack/             # Slack 봇 핸들러
│   ├── workflows/         # n8n 워크플로우 JSON
│   ├── supabase/          # DB 스키마·migrations
│   ├── scripts/           # 유틸·import 스크립트
│   └── samples/           # 샘플 메일 3종 출력
├── .env.example
├── .env                   # ⚠️ Git에 X
├── requirements.txt
├── SETUP.md
└── HACKATHON-PLAN.md
```

---

## 진행 체크리스트

가입 끝나면 ✅ 표시:

- [ ] Supabase 가입·프로젝트 생성·키 복사
- [ ] Claude API 키 + 결제 카드
- [ ] n8n Cloud 가입 (또는 Docker)
- [ ] Tavily 가입·키
- [ ] Hunter 가입·키
- [ ] Slack 봇 등록·토큰
- [ ] Gmail/Mailtrap SMTP
- [ ] `.env` 파일 채움
- [ ] Python 가상환경·패키지
- [ ] 연결 확인 (Supabase·Claude)

→ 다 완료 = **Phase 1 끝. Phase 2 (DB 스키마)로 진입**
