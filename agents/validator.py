"""
Agent 3: 검증·작성 에이전트 (Validator)
- 필수 항목 누락 검증 (미확인 없음 — 확인불가/해당없음만 허용)
- 처우의견 초안 작성 (LLM 활용, 소년업무규칙 제27조 4개 고려사항 반영)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from analyzer import load_skill, call_llm

# 필수 항목 및 허용 기본값 정의
# key: 표시명, value: (최상위키, 하위키, 허용하는 빈 값들)
REQUIRED_FIELDS = [
    ("성명",             "기본정보",    "성명",             []),
    ("나이",             "기본정보",    "나이",             [0]),  # 0이면 문제
    ("학력_상태",        "기본정보",    "학력",             []),
    ("가족구성",         "기본정보",    "가족구성",         []),
    ("죄명",             "비행사실",    "죄명",             []),
    ("비행내용",         "비행사실",    "비행내용",         []),
    ("범행동기",         "비행사실",    "범행동기",         []),
    ("피해자관계",       "비행사실",    "피해자관계",       []),
    ("피해자처벌의사",   "비행사실",    "피해자처벌의사",   []),
    ("피해회복노력",     "비행사실",    "피해회복노력",     []),
    ("가족생계담당자",   "위험성평가_사실", "가족생계담당자", []),
    ("결손여부",         "위험성평가_사실", "결손여부",      []),
    ("조발비행여부",     "위험성평가_사실", "조발비행여부",  []),
]

SCORE_DETAIL_FIELDS = [
    # 결손 세부
    ("결손사유_부",      "위험성평가_사실", "결손사유_부"),
    ("결손사유_모",      "위험성평가_사실", "결손사유_모"),
    # 무단결석 세부
    ("최초결석학교",     "위험성평가_사실", "최초결석학교"),
    ("최초결석학년",     "위험성평가_사실", "최초결석학년"),
    # 가출 세부
    ("최초가출연령",     "위험성평가_사실", "최초가출연령"),
    ("최초가출기간",     "위험성평가_사실", "최초가출기간"),
    # 조발 세부
    ("최초조발비행연령", "위험성평가_사실", "최초조발비행연령"),
    ("최초조발비행죄명", "위험성평가_사실", "최초조발비행죄명"),
]


def _get(d: dict, top: str, key: str):
    sub = d.get(top, {})
    if isinstance(sub, dict):
        # 학력처럼 중첩인 경우 상태 꺼내기
        val = sub.get(key, "확인불가")
        if isinstance(val, dict):
            val = val.get("상태", "확인불가")
        return val
    return "확인불가"


def validate_and_write(analysis: dict, score_result: dict, case_text: str) -> str:
    print("  [Agent 3] 검증·작성 에이전트 실행 중...")

    # ── 1) 필수 항목 검증 ──────────────────────────────────
    ok_list = []
    warn_list = []

    for label, top, key, *_ in REQUIRED_FIELDS:
        val = _get(analysis, top, key)
        if val in ("", None, "미확인", "확인불가") or val == 0:
            warn_list.append(f"⚠️  {label}: 값 없음 또는 확인불가")
        else:
            ok_list.append(f"✅ {label}: {val}")

    # 세부 항목 — 결손/무단결석/가출/조발이 '있음'일 때만 검증
    facts = analysis.get("위험성평가_사실", {})
    for label, top, key in SCORE_DETAIL_FIELDS:
        # 관련 상위 조건이 '있음'/'해당'인 경우에만 체크
        skip = False
        if "결손" in label and "없음" in str(facts.get("결손여부", "")):
            skip = True
        if "결석" in label and "없음" in str(facts.get("무단결석여부", "")):
            skip = True
        if "가출" in label and int(facts.get("가출횟수", 0)) == 0:
            skip = True
        if "조발" in label and "없음" in str(facts.get("조발비행여부", "")):
            skip = True

        if skip:
            ok_list.append(f"✅ {label}: 해당없음 (상위 항목 없음)")
        else:
            val = _get(analysis, top, key)
            if val in ("", None, "미확인", "확인불가") or val == 0:
                warn_list.append(f"⚠️  {label}: 확인불가")
            else:
                ok_list.append(f"✅ {label}: {val}")

    validation_lines = "\n".join(ok_list + warn_list)
    validation_summary = (
        f"확인된 항목: {len(ok_list)}개 / "
        f"확인불가 항목: {len(warn_list)}개"
    )

    # ── 2) 채점 요약 ──────────────────────────────────────
    score_lines = []
    for item, detail in score_result["채점결과"].items():
        score_lines.append(f"  {item}: {detail['점수']}점 — {detail['근거']}")
        # 세부 항목 출력
        for k, v in detail.items():
            if k not in ("점수", "근거") and v not in (0, "해당없음", ""):
                score_lines.append(f"    └ {k}: {v}")

    score_summary = "\n".join(score_lines)

    # ── 3) LLM으로 처우의견 초안 작성 ────────────────────
    skill = load_skill("validator")
    llm_input = f"""
[분석 결과 요약]
성명: {_get(analysis, '기본정보', '성명')}
나이: 만 {_get(analysis, '기본정보', '나이')}세
학력: {_get(analysis, '기본정보', '학력')}
가족구성: {_get(analysis, '기본정보', '가족구성')}
죄명: {_get(analysis, '비행사실', '죄명')}
비행내용: {_get(analysis, '비행사실', '비행내용')}
범행동기: {_get(analysis, '비행사실', '범행동기')}
피해자처벌의사: {_get(analysis, '비행사실', '피해자처벌의사')}
피해회복노력: {_get(analysis, '비행사실', '피해회복노력')}

[재비행위험성]
총점: {score_result['총점']}점
위험도 등급: {score_result['위험도등급']}
{score_summary}
"""
    처우의견 = call_llm(skill, llm_input)

    # ── 4) 최종 출력 조합 ─────────────────────────────────
    output = f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[검증 결과]
{validation_summary}

{validation_lines}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[재비행위험성 평가 (별지 제1호서식 을)]
총점: {score_result['총점']}점  /  {score_result['위험도등급']}

{score_summary}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
[처우의견 초안]
{처우의견}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
    print("  [Agent 3] 완료 ✓")
    return output
