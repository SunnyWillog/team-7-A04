"""
Tavily API 키 작동 테스트
- 1 credit 소비 (1,000/월 무료)
- 검색 결과 출력
"""
import os
from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()

api_key = os.getenv("TAVILY_API_KEY")
if not api_key or api_key.startswith("tvly-xxx") or api_key == "":
    print("❌ TAVILY_API_KEY 가 .env에 없거나 더미. 다시 확인하세요.")
    exit(1)

print(f"🔑 API 키 로드: {api_key[:10]}...{api_key[-4:]} (앞 10자·뒤 4자만 표시)")
print("🌐 Tavily 검색 호출 중... (1 credit 소비)\n")

client = TavilyClient(api_key=api_key)
response = client.search(
    query="cold chain logistics market trends 2026 Korea",
    max_results=3,
    search_depth="basic",
)

print(f"✅ 응답 받음 — 결과 {len(response['results'])}건\n")
for i, r in enumerate(response["results"], 1):
    print(f"[{i}] {r['title']}")
    print(f"    URL: {r['url']}")
    print(f"    요약: {r['content'][:200]}...\n")

print("=" * 50)
print("✅ Tavily 작동 확인. .env 등록 성공.")
