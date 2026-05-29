"""
Claude Code CLI 호출 헬퍼
- 본인 노트북의 `claude` 명령어 호출 (Team 플랜 사용량)
- API 키 불필요
"""
import os
import subprocess
import logging

logger = logging.getLogger(__name__)


def call_claude(prompt: str, timeout: int = 120) -> str:
    """
    Claude Code Headless 호출 (한 번 호출 → 응답 → 종료)
    - 긴 프롬프트는 stdin으로 전달 (escape 이슈 회피)

    Args:
        prompt: 시스템·사용자 프롬프트 통합
        timeout: 응답 대기 시간 (초)

    Returns:
        Claude 응답 텍스트
    """
    # ANTHROPIC_API_KEY 환경변수 제거 (Team 플랜 인증 사용)
    # .env의 더미 키가 subprocess에 상속되면 "Invalid API key" 에러
    env = os.environ.copy()
    env.pop("ANTHROPIC_API_KEY", None)
    env.pop("ANTHROPIC_AUTH_TOKEN", None)

    try:
        # stdin으로 프롬프트 전달 = 인자 길이·escape 이슈 회피
        result = subprocess.run(
            ["claude", "-p"],
            input=prompt,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )

        if result.returncode != 0:
            print(f"❌ Claude returncode: {result.returncode}")
            print(f"❌ stderr: {result.stderr}")
            print(f"❌ stdout (앞 500자): {result.stdout[:500]}")
            raise RuntimeError(f"Claude 호출 실패. stderr: {result.stderr or '(empty)'}")

        return result.stdout.strip()

    except subprocess.TimeoutExpired:
        logger.error(f"Claude 타임아웃 ({timeout}초)")
        raise

    except FileNotFoundError:
        raise RuntimeError(
            "❌ `claude` 명령어를 찾을 수 없음. "
            "Claude Code 설치·PATH 확인 필요."
        )


def test_claude():
    """간단한 동작 확인"""
    print("🤖 Claude Code 호출 테스트...")
    response = call_claude("'테스트 성공'이라고 한 줄만 답해줘.")
    print(f"응답: {response}")
    return response


if __name__ == "__main__":
    test_claude()
