# A-04 콜드메일 & 리드 수집 에이전트

윌로그 영업 파이프라인 상단의 리드 발굴·콜드메일 자동화 시스템. 자연어 한 줄로 신규 시장 발굴, 11 에이전트가 의도 파악부터 메일 발송 검증까지 협력.

## 핵심 구성

- **11 에이전트**: 의도 파악·쿼리 생성·수집·정제·분류·스코어링·생애주기·라우팅·메일 작성·너처링·검증
- **10 화면 대시보드** (Streamlit): 운영·수집/분석·콘텐츠 3 그룹
- **9 메일 템플릿** + **콘텐츠 라이브러리 18건** (RAG 인용)
- **200+ 리드** (자료 + 외부 발굴 + 수동 등록 3 트랙)
- **5종 검증** (할루시·법적·스팸·수신거부·도메인) + 분류·라우팅 일관성 검증

## 기술 스택

- **LLM**: Claude Code Headless (Opus·Sonnet·Haiku 역할 분담)
- **DB**: Supabase (PostgreSQL 15 테이블)
- **외부 API**: Tavily (자연어 검색) · Hunter (도메인 → 이메일)
- **UI**: Streamlit (블록 에디터 + 위젯)
- **안전망**: `willogtest-` 도메인 prefix (외부 발송 위험 0)

## 폴더 구조

```
.
├── src/
│   ├── agents/         11 에이전트
│   ├── dashboard/      Streamlit 앱
│   ├── scripts/        시드·유틸·후처리
│   └── supabase/       schema.sql (15 테이블)
├── submission/         채점 자료 4종
│   ├── 1_brain_llm.md
│   ├── 2_memory.md
│   ├── 3_tools.md
│   └── 4_prompts/      11 에이전트 시스템 프롬프트 + CHANGELOG
├── SHOWCASE.md         5분 발표 워크-스루
├── WORKFLOW.md         점검 가이드
├── SETUP.md            셋업 가이드
└── RECORDING_GUIDE.md  녹화 가이드
```

## 셋업

```bash
git clone https://github.com/SunnyWillog/7조-A04.git
cd 7조-A04
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# .env 설정 (SETUP.md 참조)
# SUPABASE_URL=...
# SUPABASE_SERVICE_ROLE_KEY=...
# TAVILY_API_KEY=...
# HUNTER_API_KEY=...

# Streamlit 실행
streamlit run src/dashboard/app.py
# → http://localhost:8501
```

자세한 셋업·점검·시연: `SETUP.md`·`WORKFLOW.md`·`SHOWCASE.md` 참조.

## 채점 자료

`submission/` 폴더 4종:
1. **`1_brain_llm.md`** — 사용 LLM 모델 + 에이전트별 매핑
2. **`2_memory.md`** — 단기·장기 메모리 구조 + RAG·이벤트 시그널 누적
3. **`3_tools.md`** — Tavily·Hunter·Supabase·Claude Code 등 외부 시스템
4. **`4_prompts/`** — 11 에이전트 시스템 프롬프트 + 변경 이력 (CHANGELOG.md)
