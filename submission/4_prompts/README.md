# 4. 프롬프트 (Prompts) — 11 에이전트 시스템 프롬프트

각 에이전트의 핵심 프롬프트를 정리. 실제 코드는 `src/agents/` 참조.

📜 **변경 이력**: [`CHANGELOG.md`](./CHANGELOG.md) — v1 → v2 개선 사유

| 파일 | 에이전트 | 코드 |
|---|---|---|
| `01_intent_parser.md` | 의도 파악 | `src/agents/intent_parser.py` |
| `02_query_generator.md` | 쿼리 생성 | `src/agents/query_generator.py` |
| `03_collector.md` | 수집 (회사 추출) | `src/agents/lead_collector.py` (extract_companies) |
| `04_normalizer.md` | 정제 | `src/agents/normalizer.py` (룰 위주) |
| `05_classifier.md` | 분류 | `src/agents/classifier.py` (claude_classify) |
| `06_scorer.md` | 스코어링 | `src/agents/lead_scorer.py` (룰) |
| `07_lifecycle.md` | 단계 전환 | `src/agents/lifecycle.py` (determine_stage) |
| `08_router.md` | 라우팅 | `src/agents/router.py` (decide_team 룰) |
| `09_composer.md` | 메일 작성 | `src/agents/email_composer.py` (build_prompt) |
| `10_nurturer.md` | 너처링 | `src/agents/nurturer.py` (시퀀스 정의) |
| `11_guardian.md` | 가디언 | `src/agents/guardian.py` (check_hallucination) |

## 공통 규칙

1. **JSON 응답** — Claude 호출 시 JSON only 형식 강제
2. **신뢰도** — 0.0-1.0 명시
3. **사유** — 한 줄 reasoning 필수 (검증·디버깅용)
4. **언어** — 입력 한국어 → 한국어 응답 / 영어 → 영어
5. **fallback** — Claude 실패 시 룰 기반 결과 보장

## Hybrid 전략

- **룰만 (빠름·저비용)**: Scorer·Lifecycle·Router·Normalizer 일부
- **룰 + Claude (보강)**: Intent Parser·Classifier·Normalizer
- **Claude 위주 (생성·판단)**: Query Generator·Composer·Guardian
