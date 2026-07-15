"""
Orchestrator — 소년환경조사서 작성 보조 AI 파이프라인
실행: python orchestrator.py --case data/case_01.txt
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

# dotenv 지원 (선택)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# 에이전트 임포트
sys.path.insert(0, str(Path(__file__).parent / "agents"))
from analyzer import analyze
from scorer import score
from validator import validate_and_write


def run_pipeline(case_file: str) -> None:
    """
    메인 파이프라인:
    INPUT → Agent1(분석) → Agent2(채점) → Agent3(검증·작성) → OUTPUT
    """
    case_path = Path(case_file)
    if not case_path.exists():
        print(f"[오류] 파일을 찾을 수 없습니다: {case_file}")
        sys.exit(1)

    case_text = case_path.read_text(encoding="utf-8")
    case_name = case_path.stem  # 예: case_01

    print(f"\n{'='*50}")
    print(f"  소년환경조사서 작성 보조 AI")
    print(f"  처리 사건: {case_file}")
    print(f"{'='*50}")
    print("\n[파이프라인 시작]\n")

    # ── Step 1: 분석 ────────────────────────────────────────
    print("📥 입력 → 🔍 Agent 1 (분석)")
    analysis = analyze(case_text)

    # 분석 결과 중간 저장
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    analysis_path = output_dir / f"{case_name}_analysis.json"
    with open(analysis_path, "w", encoding="utf-8") as f:
        json.dump(analysis, f, ensure_ascii=False, indent=2)

    # ── Step 2: 채점 ────────────────────────────────────────
    print("\n🔍 Agent 1 완료 → ⚖️  Agent 2 (채점)")
    score_result = score(analysis)

    # 채점 결과 중간 저장
    score_path = output_dir / f"{case_name}_score.json"
    with open(score_path, "w", encoding="utf-8") as f:
        json.dump(score_result, f, ensure_ascii=False, indent=2)

    # ── Step 3: 검증 + 처우의견 작성 ────────────────────────
    print("\n⚖️  Agent 2 완료 → ✅ Agent 3 (검증·작성)")
    final_report = validate_and_write(analysis, score_result, case_text)

    # ── 최종 출력 저장 ───────────────────────────────────────
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = output_dir / f"{case_name}_report_{timestamp}.md"
    report_path.write_text(final_report, encoding="utf-8")

    print(f"\n{'='*50}")
    print(f"✅ 파이프라인 완료")
    print(f"   분석 결과: {analysis_path}")
    print(f"   채점 결과: {score_path}")
    print(f"   최종 보고서: {report_path}")
    print(f"{'='*50}\n")

    # 결과 콘솔 출력
    print(final_report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="소년환경조사서 작성 보조 AI — 멀티 에이전트 하네스"
    )
    parser.add_argument(
        "--case",
        type=str,
        default="data/case_01.txt",
        help="처리할 사건 파일 경로 (기본값: data/case_01.txt)"
    )
    args = parser.parse_args()
    run_pipeline(args.case)
