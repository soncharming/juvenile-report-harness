"""
app.py — 소년환경조사서 작성 보조 AI 웹 인터페이스
실행: python app.py
접속: http://localhost:5000
"""
import json
import sys
import threading
import queue
from pathlib import Path
from datetime import datetime
from flask import Flask, render_template_string, request, jsonify, Response, stream_with_context

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

sys.path.insert(0, str(Path(__file__).parent / "agents"))
from analyzer import analyze
from scorer import score
from validator import validate_and_write

app = Flask(__name__)

HTML = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>소년환경조사서 작성 보조 AI</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&family=JetBrains+Mono&display=swap');
  *, *::before, *::after { margin: 0; padding: 0; box-sizing: border-box; }
  :root {
    --bg: #0d1117; --surface: #161b22; --surface2: #21262d;
    --border: #30363d; --text: #e6edf3; --text-dim: #8b949e;
    --accent: #58a6ff; --accent2: #79c0ff; --green: #3fb950;
    --amber: #d29922; --red: #f85149; --purple: #bc8cff;
  }
  body { font-family: 'Noto Sans KR', sans-serif; background: var(--bg); color: var(--text); min-height: 100vh; }

  /* ── Header ── */
  header { background: var(--surface); border-bottom: 1px solid var(--border); padding: 1rem 2rem; display: flex; align-items: center; gap: 1rem; }
  .logo { font-size: 1.4rem; font-weight: 700; }
  .logo span { color: var(--accent); }
  .badge { font-size: .7rem; padding: .2rem .6rem; border-radius: 100px; background: rgba(88,166,255,.15); color: var(--accent); border: 1px solid rgba(88,166,255,.3); }

  /* ── Layout ── */
  .main { display: grid; grid-template-columns: 1fr 1fr; gap: 0; height: calc(100vh - 60px); }

  /* ── Left Panel ── */
  .panel-left { padding: 1.5rem; border-right: 1px solid var(--border); display: flex; flex-direction: column; gap: 1rem; overflow-y: auto; }
  .panel-title { font-size: .8rem; font-weight: 600; color: var(--text-dim); text-transform: uppercase; letter-spacing: .08em; margin-bottom: .3rem; }

  /* Case buttons */
  .case-btns { display: flex; gap: .5rem; flex-wrap: wrap; }
  .case-btn { padding: .4rem .9rem; border-radius: 8px; font-size: .78rem; font-weight: 500; cursor: pointer; border: 1px solid var(--border); background: var(--surface2); color: var(--text-dim); transition: all .2s; font-family: inherit; }
  .case-btn:hover { border-color: var(--accent); color: var(--accent); }
  .case-btn.c1:hover { border-color: var(--green); color: var(--green); }
  .case-btn.c2:hover { border-color: var(--amber); color: var(--amber); }
  .case-btn.c3:hover { border-color: var(--red); color: var(--red); }

  /* Textarea */
  textarea { flex: 1; background: var(--surface2); border: 1px solid var(--border); border-radius: 10px; padding: 1rem; color: var(--text); font-size: .85rem; line-height: 1.7; resize: none; font-family: inherit; min-height: 300px; transition: border-color .2s; }
  textarea:focus { outline: none; border-color: var(--accent); }

  /* Run button */
  .run-btn { width: 100%; padding: .85rem; background: var(--accent); color: #fff; border: none; border-radius: 10px; font-size: 1rem; font-weight: 700; cursor: pointer; transition: all .25s; font-family: inherit; display: flex; align-items: center; justify-content: center; gap: .5rem; }
  .run-btn:hover { background: var(--accent2); transform: translateY(-1px); }
  .run-btn:disabled { background: var(--surface2); color: var(--text-dim); cursor: not-allowed; transform: none; }

  /* ── Right Panel ── */
  .panel-right { padding: 1.5rem; display: flex; flex-direction: column; gap: 1rem; overflow-y: auto; }

  /* Pipeline steps */
  .pipeline { display: flex; flex-direction: column; gap: .5rem; }
  .step { display: flex; align-items: center; gap: .8rem; padding: .7rem 1rem; border-radius: 10px; border: 1px solid var(--border); background: var(--surface2); transition: all .3s; }
  .step.active { border-color: var(--accent); background: rgba(88,166,255,.08); }
  .step.done { border-color: var(--green); background: rgba(63,185,80,.08); }
  .step.error { border-color: var(--red); background: rgba(248,81,73,.08); }
  .step-icon { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 1rem; background: var(--surface); flex-shrink: 0; }
  .step.active .step-icon { background: rgba(88,166,255,.2); }
  .step.done .step-icon { background: rgba(63,185,80,.2); }
  .step-info { flex: 1; }
  .step-name { font-size: .85rem; font-weight: 600; }
  .step-desc { font-size: .75rem; color: var(--text-dim); margin-top: .1rem; }
  .step-status { font-size: .75rem; font-weight: 600; }
  .step.active .step-status { color: var(--accent); }
  .step.done .step-status { color: var(--green); }

  /* Spinner */
  @keyframes spin { to { transform: rotate(360deg); } }
  .spinner { width: 14px; height: 14px; border: 2px solid var(--border); border-top-color: var(--accent); border-radius: 50%; animation: spin .7s linear infinite; }

  /* Result sections */
  .result-section { background: var(--surface2); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
  .result-header { padding: .7rem 1rem; background: var(--surface); border-bottom: 1px solid var(--border); font-size: .8rem; font-weight: 600; display: flex; align-items: center; gap: .5rem; }
  .result-body { padding: 1rem; font-size: .83rem; line-height: 1.8; }

  /* Score items */
  .score-grid { display: grid; gap: .4rem; }
  .score-row { display: flex; align-items: center; gap: .8rem; padding: .4rem .6rem; border-radius: 6px; background: var(--surface); }
  .score-item-name { flex: 1; font-size: .8rem; color: var(--text-dim); }
  .score-val { font-weight: 700; font-size: .9rem; min-width: 40px; text-align: right; }
  .score-val.zero { color: var(--green); }
  .score-val.mid { color: var(--amber); }
  .score-val.high { color: var(--red); }
  .score-reason { font-size: .75rem; color: var(--text-dim); }

  /* Total score */
  .total-score { text-align: center; padding: 1rem; }
  .total-num { font-size: 3rem; font-weight: 800; }
  .total-num.low { color: var(--green); }
  .total-num.mid-low { color: #7ee787; }
  .total-num.mid-high { color: var(--amber); }
  .total-num.high { color: var(--red); }
  .total-label { font-size: .9rem; color: var(--text-dim); margin-top: .3rem; }

  /* 처우의견 */
  .opinion-text { line-height: 2; font-size: .88rem; white-space: pre-wrap; color: var(--text); }

  /* Validation items */
  .check-item { font-size: .78rem; padding: .2rem 0; display: flex; align-items: flex-start; gap: .4rem; }
  .check-item.ok { color: var(--green); }
  .check-item.warn { color: var(--amber); }

  /* Empty state */
  .empty { text-align: center; padding: 3rem 1rem; color: var(--text-dim); }
  .empty-icon { font-size: 3rem; margin-bottom: 1rem; }
  .empty p { font-size: .9rem; }

  /* Risk badge */
  .risk-badge { display: inline-block; padding: .3rem .8rem; border-radius: 100px; font-size: .75rem; font-weight: 700; }
  .risk-low { background: rgba(63,185,80,.2); color: var(--green); border: 1px solid rgba(63,185,80,.4); }
  .risk-mid-low { background: rgba(126,231,135,.2); color: #7ee787; border: 1px solid rgba(126,231,135,.4); }
  .risk-mid-high { background: rgba(210,153,34,.2); color: var(--amber); border: 1px solid rgba(210,153,34,.4); }
  .risk-high { background: rgba(248,81,73,.2); color: var(--red); border: 1px solid rgba(248,81,73,.4); }

  @media (max-width: 900px) {
    .main { grid-template-columns: 1fr; height: auto; }
    .panel-left { border-right: none; border-bottom: 1px solid var(--border); }
  }
</style>
</head>
<body>

<header>
  <div class="logo">⚖️ <span>소년환경조사서</span> 작성 보조 AI</div>
  <span class="badge">Multi-Agent Harness</span>
</header>

<div class="main">
  <!-- ── Left: Input ── -->
  <div class="panel-left">
    <div>
      <div class="panel-title">예시 케이스 불러오기</div>
      <div class="case-btns">
        <button class="case-btn c1" onclick="loadCase(1)">📋 케이스 1 — 초범·경미 (선도조건부 훈방 예상)</button>
        <button class="case-btn c2" onclick="loadCase(2)">📋 케이스 2 — 재범·폭력 (즉결심판 예상)</button>
        <button class="case-btn c3" onclick="loadCase(3)">📋 케이스 3 — 가출·복합 (즉심/입건 및 지원결정 예상)</button>
      </div>
    </div>
    <div style="flex:1;display:flex;flex-direction:column;gap:.5rem;">
      <div class="panel-title">사건 기록 입력</div>
      <textarea id="caseInput" placeholder="청소년 인터뷰 기록 또는 사건 개요를 입력하세요...&#10;&#10;예시)&#10;성명: 홍○○ (가명), 만 14세&#10;비행 내용: 편의점 절취..."></textarea>
    </div>
    <button class="run-btn" id="runBtn" onclick="runPipeline()">
      <span id="runBtnText">🚀 분석 시작</span>
    </button>
  </div>

  <!-- ── Right: Output ── -->
  <div class="panel-right" id="rightPanel">
    <!-- Pipeline Steps -->
    <div>
      <div class="panel-title">에이전트 파이프라인</div>
      <div class="pipeline">
        <div class="step" id="step1">
          <div class="step-icon">🔍</div>
          <div class="step-info">
            <div class="step-name">Agent 1 — 분석 에이전트</div>
            <div class="step-desc">인터뷰 텍스트 → 서식 항목 추출 (LLM)</div>
          </div>
          <div class="step-status" id="step1-status">대기중</div>
        </div>
        <div class="step" id="step2">
          <div class="step-icon">⚖️</div>
          <div class="step-info">
            <div class="step-name">Agent 2 — 채점 에이전트</div>
            <div class="step-desc">재비행위험성 7개 항목 자동 채점 (규칙 기반)</div>
          </div>
          <div class="step-status" id="step2-status">대기중</div>
        </div>
        <div class="step" id="step3">
          <div class="step-icon">✅</div>
          <div class="step-info">
            <div class="step-name">Agent 3 — 검증·작성 에이전트</div>
            <div class="step-desc">누락 검증 + 처우의견 초안 작성 (LLM)</div>
          </div>
          <div class="step-status" id="step3-status">대기중</div>
        </div>
      </div>
    </div>

    <!-- Results -->
    <div id="results">
      <div class="empty">
        <div class="empty-icon">📄</div>
        <p>사건 기록을 입력하고<br><strong>분석 시작</strong>을 눌러주세요</p>
      </div>
    </div>
  </div>
</div>

<script>
const CASES = {{ cases | tojson }};

function loadCase(n) {
  document.getElementById('caseInput').value = CASES['case_0' + n] || '';
}

function setStep(n, state, statusText) {
  const el = document.getElementById('step' + n);
  const st = document.getElementById('step' + n + '-status');
  el.className = 'step ' + state;
  if (state === 'active') {
    st.innerHTML = '<div class="spinner"></div>';
  } else {
    st.textContent = statusText || '';
  }
}

function getRiskClass(total) {
  if (total <= 11) return 'low';
  if (total <= 20) return 'mid-low';
  if (total <= 29) return 'mid-high';
  return 'high';
}

function renderResults(data) {
  const { analysis, score_result, final_report } = data;
  const info = analysis['기본정보'] || {};
  const crime = analysis['비행사실'] || {};
  const sc = score_result['채점결과'] || {};
  const total = score_result['총점'];
  const grade = score_result['위험도등급'];
  const riskCls = getRiskClass(total);

  // Extract opinion from final_report
  const opinionMatch = final_report.match(/\\[처우의견 초안\\]\\s*([\\s\\S]+?)━/);
  // Better: get last [처우의견 초안] block
  const parts = final_report.split('[처우의견 초안]');
  const opinion = parts[parts.length - 1].replace(/━+/g, '').trim();

  // Validation
  const validLines = final_report.split('\\n').filter(l => l.match(/^[✅⚠️]/));

  document.getElementById('results').innerHTML = `
    <div class="result-section">
      <div class="result-header">👤 소년 기본정보</div>
      <div class="result-body" style="display:grid;grid-template-columns:1fr 1fr;gap:.4rem .8rem;">
        <span style="color:var(--text-dim);font-size:.78rem;">성명</span><span>${info['성명'] || '-'}</span>
        <span style="color:var(--text-dim);font-size:.78rem;">나이</span><span>만 ${info['나이'] || '-'}세</span>
        <span style="color:var(--text-dim);font-size:.78rem;">학력</span><span>${(info['학력']||{})['학교']||''} ${(info['학력']||{})['학년']||''} ${(info['학력']||{})['상태']||''}</span>
        <span style="color:var(--text-dim);font-size:.78rem;">가족구성</span><span>${info['가족구성'] || '-'}</span>
        <span style="color:var(--text-dim);font-size:.78rem;">죄명</span><span><strong>${crime['죄명'] || '-'}</strong></span>
        <span style="color:var(--text-dim);font-size:.78rem;">피해자처벌의사</span><span>${crime['피해자처벌의사'] || '-'}</span>
        <span style="color:var(--text-dim);font-size:.78rem;">피해회복노력</span><span>${crime['피해회복노력'] || '-'}</span>
        <span style="color:var(--text-dim);font-size:.78rem;">범행동기</span><span>${crime['범행동기'] || '-'}</span>
      </div>
    </div>

    <div class="result-section">
      <div class="result-header">⚖️ 재비행위험성 평가 (별지 제1호서식 을)</div>
      <div class="result-body">
        <div class="total-score">
          <div class="total-num ${riskCls}">${total}점</div>
          <div class="total-label">${grade}</div>
        </div>
        <div class="score-grid">
          ${Object.entries(sc).map(([k, v]) => {
            const cls = v['점수'] === 0 ? 'zero' : v['점수'] <= 6 ? 'mid' : 'high';
            return `<div class="score-row">
              <span class="score-item-name">${k.replace('항목', '').replace('_', ' ')}</span>
              <span class="score-reason">${v['근거']}</span>
              <span class="score-val ${cls}">${v['점수']}점</span>
            </div>`;
          }).join('')}
        </div>
      </div>
    </div>

    <div class="result-section">
      <div class="result-header">✅ 검증 결과</div>
      <div class="result-body">
        <div style="display:flex;flex-wrap:wrap;gap:.2rem .5rem;">
          ${validLines.map(l => `<div class="check-item ${l.startsWith('✅')?'ok':'warn'}">${l}</div>`).join('')}
        </div>
      </div>
    </div>

    <div class="result-section" style="border-color: var(--accent);">
      <div class="result-header" style="background:rgba(88,166,255,.1);">📝 처우의견 초안</div>
      <div class="result-body">
        <div class="opinion-text">${opinion}</div>
      </div>
    </div>
  `;
}

async function runPipeline() {
  const caseText = document.getElementById('caseInput').value.trim();
  if (!caseText) { alert('사건 기록을 입력해주세요.'); return; }

  const btn = document.getElementById('runBtn');
  const btnText = document.getElementById('runBtnText');
  btn.disabled = true;
  btnText.textContent = '⏳ 분석 중...';

  document.getElementById('results').innerHTML = '';
  setStep(1, 'active');
  setStep(2, '');
  setStep(3, '');

  try {
    const resp = await fetch('/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ case_text: caseText })
    });

    // Step 1 done → Step 2
    setStep(1, 'done', '완료 ✓');
    setStep(2, 'active');

    // 약간의 딜레이로 시각적 효과
    await new Promise(r => setTimeout(r, 400));
    setStep(2, 'done', '완료 ✓');
    setStep(3, 'active');
    await new Promise(r => setTimeout(r, 400));
    setStep(3, 'done', '완료 ✓');

    const data = await resp.json();
    if (data.error) throw new Error(data.error);
    renderResults(data);

  } catch (e) {
    setStep(1, 'error');
    setStep(2, 'error');
    setStep(3, 'error');
    document.getElementById('results').innerHTML =
      `<div class="result-section" style="border-color:var(--red)">
        <div class="result-header" style="color:var(--red)">⚠️ 오류</div>
        <div class="result-body" style="color:var(--red)">${e.message}</div>
      </div>`;
  } finally {
    btn.disabled = false;
    btnText.textContent = '🚀 분석 시작';
  }
}
</script>
</body>
</html>"""


def load_case_files():
    data_dir = Path(__file__).parent / "data"
    cases = {}
    for i in [1, 2, 3]:
        f = data_dir / f"case_0{i}.txt"
        cases[f"case_0{i}"] = f.read_text(encoding="utf-8") if f.exists() else ""
    return cases


@app.route("/")
def index():
    cases = load_case_files()
    return render_template_string(HTML, cases=cases)


@app.route("/analyze", methods=["POST"])
def analyze_case():
    try:
        case_text = request.json.get("case_text", "")
        if not case_text.strip():
            return jsonify({"error": "사건 기록이 비어있습니다."}), 400

        # Pipeline 실행
        analysis = analyze(case_text)
        score_result = score(analysis)
        final_report = validate_and_write(analysis, score_result, case_text)

        # 결과 저장
        output_dir = Path(__file__).parent / "output"
        output_dir.mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        (output_dir / f"web_report_{ts}.md").write_text(final_report, encoding="utf-8")

        return jsonify({
            "analysis": analysis,
            "score_result": score_result,
            "final_report": final_report,
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    print("\n🚀 소년환경조사서 작성 보조 AI 웹 서버 시작")
    print("📌 접속 주소: http://localhost:5000\n")
    app.run(debug=False, host="0.0.0.0", port=5000)
