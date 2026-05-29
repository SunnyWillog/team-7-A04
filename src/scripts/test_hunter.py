"""
Hunter Domain Search 테스트
- 회사 도메인 → 거기 일하는 사람 이메일 목록
- 1 credit 소비 (월 25/free)
- 사용법: python src/scripts/test_hunter.py [도메인]
         생략 시 willog.io
"""
import os
import sys
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("HUNTER_API_KEY")
if not api_key or len(api_key) < 30:
    print("❌ HUNTER_API_KEY 가 .env에 없거나 더미. 다시 확인하세요.")
    exit(1)

domain = sys.argv[1] if len(sys.argv) > 1 else "willog.io"

print(f"🔑 키 로드: ...{api_key[-4:]}")
print(f"🌐 도메인: {domain}")
print(f"📡 Hunter Domain Search 호출 중... (1 credit 소비)\n")

r = requests.get(
    "https://api.hunter.io/v2/domain-search",
    params={"domain": domain, "api_key": api_key, "limit": 5},
)
if r.status_code != 200:
    print(f"❌ 에러 {r.status_code}: {r.text}")
    exit(1)

data = r.json()["data"]
meta = r.json()["meta"]

print(f"🏢 조직명: {data.get('organization')}")
print(f"🌍 국가: {data.get('country')}")
print(f"📊 총 이메일: {meta['results']}건 (이 호출 = 상위 {meta['limit']}건)\n")


for i, e in enumerate(data["emails"], 1):
    name = f"{e.get('first_name', '')} {e.get('last_name', '')}".strip() or "-"
    print(f"[{i}] {e['value']}")
    print(f"    이름: {name}")
    print(f"    직책: {e.get('position') or '-'}")
    print(f"    신뢰도: {e.get('confidence')}%")
    print(f"    타입: {e.get('type')}\n")

print("=" * 50)
print(f"✅ Hunter 작동 확인. 잔여 = 약 {25 - 1} credits.")
