# 1. 브레인 (Brain) — LLM 모델 명세

## 사용 모델 3종 — 역할 분담

| 모델 | 역할 | 이유 |
|---|---|---|
| **Claude Opus 4.7** | 메인 오케스트레이터 / 가디언 (할루시네이션 검증) | 긴 컨텍스트, 복잡 추론, 사실 검증 정확도 ↑ |
| **Claude Sonnet 4.6** | 분류 (Classifier), 쿼리 생성, 메일 작성, 너처링 | 중간 비용 + 좋은 품질 (생성·분석 균형) |
| **Claude Haiku 4.5** | 의도 파악 (Intent Parser), 정제 (Normalizer 보강), 라우팅 룰 | 빠르고 저렴, 단순 분류·정규화에 적합 |

## 에이전트별 모델 매핑

| # | 에이전트 | 모델 | 역할 |
|---|---|---|---|
| 1 | 의도 파악 (Intent Parser) | Haiku | 자연어 → 파라미터 (산업·국가·규모·이해관계자·서비스) |
| 2 | 쿼리 생성 (Query Generator) | Sonnet | 파라미터 → Tavily 검색 쿼리 N개 다양화 |
| 3 | 수집 (Collector) | Sonnet | Tavily 검색 결과 → 회사명·산업·국가 추출 |
| 4 | 정제 (Normalizer) | 룰 + Haiku | 회사명 표준화·이메일 유효성·중복 |
| 5 | 분류 (Classifier) | 룰 + Haiku | 4차원 (이해관계자·상품군·니즈·서비스) |
| 6 | 스코어링 (Scorer) | 룰 (Python) | Fit 70 + 행동 30 = 0-100 |
| 7 | 단계 전환 (Lifecycle) | 룰 (Python) | 점수·in_pipeline 메타 기반 단계 자동 결정 |
| 8 | 라우팅 (Router) | 룰 (Python) | 분류 결과 + 국가 + 메모 → 영업 팀 |
| 9 | 메일 작성 (Composer) | Sonnet | 타입별 (콜드·너처링·미팅·CX) 본문 생성, RAG 콘텐츠 인용 |
| 10 | 너처링 (Nurturer) | Sonnet (composer 호출) | Day 0/3/7/14/21 시퀀스, 종료 조건 |
| 11 | 가디언 (Guardian) | **Opus** (할루시네이션) + 룰 | 메일 5종 + 분류·라우팅 검증 (아래 참조) |

## 가디언 (Guardian) — 메일 5종 + 분류·라우팅 검증

### 메일 검증 5종

| 검증 종류 | 의미 | 모델·룰 |
|---|---|---|
| **hallucination** | content_library에 없는 사실 인용 X (오류·할루시네이션 방지) | **Opus** (사실 검증 정확도 ↑) |
| **spam** | 스팸 키워드·과도한 대문자·링크 과다 (오류) | 룰 (정규표현식) |
| **legal** | 외부 컨택 법적 위험 (GDPR·KISA 등) | 룰 + 메타 (tavily/hunter 출처 = 검토) |
| **unsubscribe** | 수신거부 명단 차단 (수신자 권리·법적) | 룰 (unsubscribes 테이블 조회) |
| **domain_safety** | willogtest- 도메인 확인 (보안·외부 발송 차단) | 룰 (도메인 prefix) |

### 분류·라우팅 검증 (확장)

| 검증 종류 | 의미 | 룰 |
|---|---|---|
| **classification_confidence** | Classifier 출력 신뢰도 검증 | 룰 (conf<0.5=blocked, 0.5-0.8=needs_review, ≥0.8=passed) |
| **routing_consistency** | 단계-팀 일관성 (원칙 위반 차단) | 룰 (lead·MQL이 영업 배정 = blocked) |

→ 모두 통과 = passed · needs_review = 검토 권장 · blocked = 차단

## 호출 방식

**Claude Code Headless** (subprocess 기반) — `claude` CLI 호출
- API 키 불필요 (Team 플랜 사용량 활용)
- 회사 정책상 유료 API 결제 X
- 구현: `src/agents/claude_helper.py`
  ```python
  result = subprocess.run(["claude", "-p"], input=prompt, ...)
  ```

## 비용·운영 고려

| 호출 빈도 | 처리량 | 비용 |
|---|---|---|
| 의도 파악 (수집 1회당) | 1 | Haiku ~$0.001 |
| 쿼리 생성 (수집 1회당) | 1 | Sonnet ~$0.003 |
| 회사 추출 (수집 1회당) | 1 | Sonnet ~$0.005 |
| 분류 (룰 미스 시) | 0-1 | Haiku ~$0.001 |
| 메일 작성 (리드 1건당) | 1 | Sonnet ~$0.005 |
| 가디언 할루시네이션 | 1 | Opus ~$0.015 |

→ 리드 1건 생성·발송 전 과정 = **약 $0.03** (~40원)
