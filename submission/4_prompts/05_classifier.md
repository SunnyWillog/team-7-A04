# 05. 분류 (Classifier)

## 역할
리드를 **4차원 자동 분류** — 이해관계자·상품군·니즈·서비스. 룰 + Claude hybrid.

## 입력
- 회사명·도메인·산업·관심 제품·메모·니즈

## 출력 (JSON)
```json
{
  "stakeholder": "화주",
  "product_group": "바이오·의약품",
  "needs": ["온도", "위치", "실시간", "일회용", "데이터분석"],
  "service": "국제운송",
  "confidence": 0.85,
  "reasoning": "회사명·메모로 판단 — 한 줄 사유"
}
```

## 4차원 분류 표

| 차원 | 옵션 |
|---|---|
| **이해관계자** (1개) | 화주 (Shipper) / 포워더 (Forwarder) / 선사 (Shipping Line) / 인프라사 (Infra) / 기타 |
| **상품군** (1개) | 바이오·의약품 / 코스메틱 / 식품·식자재 / 의류 / 제지 / 귀중품·고가화물 / 소재·부품·장비 / 반도체 / 화학 / 자동차 부품 / 기타 |
| **니즈** (다중) | 🌡 화물 (온도·습도·충격·위치·파손·발열·진동·기울어짐·낙하) / 📱 디바이스 (실시간·비실시간·일회용·다회용) / 🖥 SW (일탈알람·대시보드·데이터분석·고객맞춤) / 💼 보험 |
| **서비스** (1개) | **바이오** (국내 바이오·의약품 콜드체인 SW) / 차량 관제 / 창고 모니터링 / 국제운송 (국가 간 거래 — 한국→일본도 포함) / SI·플랫폼 연계 / 기타 |

## Hybrid 전략
1. **룰 1차 분류** (`rule_classify`) — 회사명·산업 키워드로 빠른 매칭 (예: "운송"→포워더, "제약"→바이오·의약품)
2. **Claude Haiku 보강** (`claude_classify`) — 룰 miss·confidence 낮은 케이스 보강
3. **결합** — 룰 + Claude의 confidence 비교, 높은 쪽 채택

## 시스템 프롬프트
```
당신은 콜드체인 영업 리드 분류 전문가입니다.
아래 리드 정보를 4차원으로 분류하세요.

# 리드 정보
{context}

# 분류 차원

## 1. 이해관계자 (1개 선택)
- 화주 (Shipper): 화물 소유자, 제조사·유통사
- 포워더 (Forwarder): 수출입 중개·물류사
- 선사 (Shipping Line): 자체 선박 운항 (예: HMM)
- 인프라사 (Infra): 팔레트·컨테이너·테스트사
- 기타

## 2. 상품군 (1개 선택)
- 바이오·의약품 / 코스메틱 / 식품·식자재 / 의류 / 제지
- 귀중품·고가화물 / 소재·부품·장비 / 반도체 / 화학 / 자동차 부품 / 기타

## 3. 니즈 (다중 선택) — 4 카테고리 18종
🌡 **화물 모니터링**: 온도 / 습도 / 충격 / 위치 / 파손 / 발열 / 진동 / 기울어짐 / 낙하
📱 **디바이스 선호**: 실시간 / 비실시간 / 일회용 / 다회용
🖥 **SW 기능**: 일탈알람 / 대시보드 / 데이터분석 / 고객맞춤
💼 **보험** (신사업): 보험

## 4. 서비스 (1개 선택) — 윌로그 SW 플랫폼 종류
- 바이오 (국내 바이오·의약품 콜드체인)
- 차량 관제
- 창고 모니터링
- 국제운송 (국가 간 거래)
- SI·플랫폼 연계
- 기타

⚠️ 서비스 후처리 룰 (바이오·의약품 상품군의 경우):
- **국제 거래 시그널 시 → "국제운송"** (회사 본사 위치와 무관)
  - 키워드: 수출·수입·export·import·해상·선적·컨테이너·container·
            항공·air freight·airline·air cargo·
            국제운송·cross-border·global logistics·international shipping·
            글로벌 물류·해외 배송·forwarder·freight forwarder
- **국제 시그널 없음 → "바이오"** (국내 콜드체인 SW)
- ⚠️ country 본사 위치로만 가르지 않음 (한국 회사라도 일본·중국 거래 = 국제운송)

# 응답 형식 (JSON only, 다른 텍스트 X)
{
  "stakeholder": "화주",
  "product_group": "바이오·의약품",
  "needs": ["온도", "위치", "실시간", "일회용", "데이터분석"],
  "service": "국제운송",
  "confidence": 0.85,
  "reasoning": "회사명·메모로 판단 — 한 줄 사유"
}

확실하지 않으면 confidence 낮춤. JSON만.
```

## 호출 위치
- 파일: `src/agents/classifier.py`
- 함수: `classify_lead(lead_id, force=False)`
- 모델: **Claude Haiku 4.5** (저렴·빠름)

## CLI
```bash
python -m src.agents.classifier "셀트리온"
python -m src.agents.classifier --all       # 미분류만
python -m src.agents.classifier --all --force  # 전체 재분류
```
