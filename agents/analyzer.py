import json
import os
import re
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── Gemini API 설정 ──────────────────────────────────────────
API_KEY = os.getenv("GEMINI_API_KEY", "")

try:
    from google import genai as google_genai
    _client = google_genai.Client(api_key=API_KEY) if API_KEY else None
except ImportError:
    _client = None

SKILLS_DIR = Path(__file__).parent.parent / "skills"


def load_skill(skill_name: str) -> str:
    """skills/*.md 파일을 읽어 시스템 프롬프트로 반환"""
    skill_path = SKILLS_DIR / f"{skill_name}.md"
    with open(skill_path, encoding="utf-8") as f:
        return f.read()


def call_llm(system_prompt: str, user_input: str) -> str:
    """Gemini API 호출"""
    if not _client:
        raise ValueError(
            "GEMINI_API_KEY 환경변수가 설정되지 않았습니다.\n"
            "1. .env.example을 .env로 복사\n"
            "2. .env 파일에 실제 API 키 입력\n"
            "   GEMINI_API_KEY=your_key_here"
        )
    full_prompt = f"{system_prompt}\n\n---\n\n[입력 데이터]\n{user_input}"
    response = _client.models.generate_content(
        model="gemini-2.5-flash",
        contents=full_prompt
    )
    return response.text


# ── Agent 1: 분석 에이전트 ──────────────────────────────────
def analyze(case_text: str) -> dict:
    """인터뷰 텍스트 → 서식 갑 구조화 JSON"""
    print("  [Agent 1] 분석 에이전트 실행 중...")
    skill = load_skill("analyzer")
    raw = call_llm(skill, case_text)

    # JSON 파싱 (마크다운 코드블록 제거)
    raw = re.sub(r"```(?:json)?", "", raw).strip().strip("`")
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        # JSON 파싱 실패 시 원문 그대로 dict에 담아 반환
        result = {"raw": raw, "parse_error": True}

    print("  [Agent 1] 완료 ✓")
    return result
