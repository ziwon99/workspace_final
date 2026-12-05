"""24시간 목표 화면 (X5, X6, AC-13, AC-14). 12시간 화면 기능에 더해 (디자인은 ui.py):

- 모델 고르기: '기본'(Qwen3.5-4B, 포트 8080) / '맞춤 학습'(QLoRA, 포트 8081)
- 결과마다 쓴 모델 이름 표시, 같은 파일을 두 모델로 분석하면 이슈가 달라진 글 목록
- 글마다 이슈 고치기 → '내보내기' → results/train_export.jsonl 에 {"text","issue"}로 덧붙이고 저장 건수 표시
  (HTML 파일로 열었을 때는 서버가 없으므로 같은 형식의 JSONL 파일을 내려받음)

사용:
  MMPROJ=1 bash start_server.sh 8                                                     # 기본
  MMPROJ=1 PORT=8081 MODEL=/root/models/custom-Q4_K_M.gguf bash start_server.sh 8     # 맞춤 학습 (v1)
  MMPROJ=1 PORT=8082 MODEL=/root/models/custom-v2-Q4_K_M.gguf bash start_server.sh 8  # 맞춤 학습 v2
  python3.12 -m uvicorn app24:app --host 0.0.0.0 --port 8024
  python3.12 app24.py results/results_24h_base.jsonl results/results_24h_custom.jsonl results/page_24h.html
"""
import hashlib
import html
import json
import threading
import time
from pathlib import Path

import requests
from fastapi import Body, FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse

import classify
import ui
import vision
from app12 import empty, render12

BASE = Path(__file__).parent
EXPORT = BASE / "results/train_export.jsonl"
MODELS = {"기본": "http://localhost:8080/v1/chat/completions",
          "맞춤 학습": "http://localhost:8081/v1/chat/completions",          # v1: 300건
          "맞춤 학습 v2": "http://localhost:8082/v1/chat/completions"}       # v2: 1,080건 + 엣지 케이스
STAGE, SUB = "24시간 목표", "기본 모델과 맞춤 학습 모델 비교 · 잘못 분류된 글을 고쳐 학습 데이터로 내보내기"
e = html.escape
app = FastAPI(title="텔레그램 위협 조기 경보 (24시간)")
LOCK = threading.Lock()          # 모델 주소(모듈 변수)를 바꾸는 동안 다른 분석이 끼어들지 않게
STATE: dict = {"runs": {}}       # {(파일 해시, 모델): {"rows", "name"}}, "last"
_CL = None

CSS24 = """<style>
.mtag{display:inline-flex;align-items:center;gap:6px;border-radius:999px;padding:4px 12px;font-weight:700;font-size:13px}
.mtag.base{background:#e5e7eb;color:#374151} .mtag.custom{background:#dbeafe;color:#1e40af}
.cmpgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:10px 0 14px}
.cmpgrid .kpi .v{font-size:24px}
td.arrow{color:#94a3b8;font-size:16px;text-align:center}
.exportbar{position:sticky;bottom:0;z-index:30;background:rgba(255,255,255,.96);backdrop-filter:blur(6px);border-top:3px solid var(--blue);
box-shadow:0 -4px 16px rgba(16,24,40,.08);padding:12px 0;margin-top:20px}
.exportbar .wrap{display:flex;align-items:center;gap:14px;flex-wrap:wrap;font-size:13.5px}
.exportbar b#nchg{font-size:18px;color:var(--blue)} #exres{color:var(--sub)} #exres.done{color:#15803d;font-weight:700}
</style>"""

EXPORT_SCRIPT = CSS24 + """<script>
document.querySelectorAll("select.fix").forEach(s => s.addEventListener("change", () => {
  // 같은 글이 여러 표에 있으면 함께 맞춤
  document.querySelectorAll(`select.fix[data-id="${s.dataset.id}"]`).forEach(o => { o.value = s.value; o.classList.toggle("changed", o.value !== o.dataset.orig); });
  updateCount();
}));
function changed() {
  const seen = new Map();
  document.querySelectorAll("select.fix.changed").forEach(s => seen.set(s.dataset.id, {id: s.dataset.id, text: s.dataset.text, issue: s.value, before: s.dataset.orig}));
  return [...seen.values()];
}
function updateCount() { document.getElementById("nchg").textContent = changed().length; }
async function doExport() {
  const rows = changed(), out = document.getElementById("exres");
  if (!rows.length) { out.textContent = "고친 글이 없음 · 표의 '고치기' 칸에서 이슈를 바꾸세요"; out.className = ""; return; }
  try {
    const r = await fetch("/export", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(rows)});
    if (!r.ok) throw new Error(r.status);
    const j = await r.json();
    out.textContent = `✓ 저장 ${j.saved}건 → ${j.file} (파일 누적 ${j.total}건)`;
  } catch (err) {   // HTML 파일로 열었을 때: 같은 형식의 JSONL을 내려받음
    const blob = new Blob(rows.map(x => JSON.stringify({text: x.text, issue: x.issue === "대기실" ? "해당 없음" : x.issue, source_id: x.id, before: x.before}) + "\\n"), {type: "application/jsonl"});
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "train_export.jsonl"; a.click();
    out.textContent = `✓ 저장 ${rows.length}건 → train_export.jsonl 내려받음 (서버 없이 연 페이지)`;
  }
  out.className = "done";
}
</script>"""

EXPORT_BAR = ('<div class="exportbar"><div class="wrap">✏️ 고친 글 <b id="nchg">0</b>건'
              '<button class="btn" onclick="doExport()">내보내기</button>'
              '<span id="exres">표의 \'고치기\' 칸에서 이슈를 바꾼 뒤 누르면 (본문, 정답 이슈)로 학습 데이터 파일에 저장</span></div></div>')


def classifier():
    global _CL
    if _CL is None:
        _CL = classify.Classifier()
    return _CL


def model_name(model: str) -> str:
    try:
        mid = requests.get(MODELS[model].replace("/chat/completions", "/models"), timeout=5).json()["data"][0]["id"]
        return f"{model} · {Path(mid).name}"
    except Exception:
        return f"{model} · (서버 응답 없음)"


def mtag(name: str) -> str:
    return f'<span class="mtag {"base" if name.startswith("기본") else "custom"}">{e(name)}</span>'


def compare_html(cur_rows, cur_name, other) -> str:
    """지금 결과의 모델 표시 + (다른 모델 결과가 있으면) 이슈가 달라진 글"""
    head = f'<section id="cmp" class="card"><h2>분석 모델 {mtag(cur_name)}</h2>'
    if not other:
        return head + ('<p class="hint">같은 파일을 다른 모델로도 분석하면 여기에 두 결과에서 이슈가 달라진 글 목록이 나옵니다</p></section>')
    o_rows, o_name, o_is_base = other
    b_rows, b_name, c_rows, c_name = (o_rows, o_name, cur_rows, cur_name) if o_is_base else (cur_rows, cur_name, o_rows, o_name)
    cm = {r["id"]: r for r in c_rows}
    diffs = [(b, cm[b["id"]]) for b in b_rows if b["id"] in cm and ui.final_issue(b) != ui.final_issue(cm[b["id"]])]
    cur_map = {r["id"]: r for r in cur_rows}
    stats = (f'<div class="cmpgrid"><div class="kpi"><div class="l">비교한 글</div><div class="v">{len(b_rows)}</div></div>'
             f'<div class="kpi{" alert" if diffs else ""}"><div class="l">이슈가 달라진 글</div><div class="v">{len(diffs)}</div></div>'
             f'<div class="kpi"><div class="l">비교 기준 (학습 전)</div><div style="margin-top:6px">{mtag(b_name)}</div></div>'
             f'<div class="kpi"><div class="l">지금 결과 (학습 후)</div><div style="margin-top:6px">{mtag(c_name)}</div></div></div>')
    if not diffs:
        return head + stats + '<p class="hint">두 모델 결과가 모두 같음</p></section>'
    trs = "".join(
        f'<tr><td class="nw">{e(b["id"])}</td><td class="nw">{e(b["channel"])}<br>{e(b["time"][5:].replace("T", " "))}</td>'
        f'<td>{ui.body_html(b)}</td><td>{ui.badge(ui.final_issue(b))}<br>{ui.conf_html(b.get("confidence"))}</td><td class="arrow">→</td>'
        f'<td>{ui.badge(ui.final_issue(c))}<br>{ui.conf_html(c.get("confidence"))}</td>{ui.fix_cell(cur_map[b["id"]])}</tr>' for b, c in diffs)
    return (head + stats + f'<p class="hint">같은 파일을 두 모델로 분석한 결과 · 고치기 칸은 지금 보고 있는 결과({e(cur_name)}) 기준</p>'
            f'<table class="list"><tr><th>글</th><th>채널·시간</th><th>본문</th><th>{e(b_name)}</th><th></th><th>{e(c_name)}</th><th>고치기</th></tr>{trs}</table></section>')


def build(rows, source, today, images, cur_name, other, meta=(), form="") -> str:
    return render12(rows, source, today, images, classifier().r, meta=[f"모델 {cur_name}", *meta], editable=True,
                    extra_top=compare_html(rows, cur_name, other), form=form, stage=STAGE, sub=SUB,
                    extra_script=EXPORT_BAR + EXPORT_SCRIPT)


@app.get("/", response_class=HTMLResponse)
def index():
    last = STATE.get("last")
    return last or empty(ui.upload_form("2026-12-04", with_model="기본", models=list(MODELS)), STAGE, SUB)


@app.post("/analyze", response_class=HTMLResponse)
def analyze(file: UploadFile = File(...), date: str = Form(""), model: str = Form("기본"),
            images: list[UploadFile] | None = File(None)):
    raw = file.file.read()
    key = hashlib.sha1(raw).hexdigest()[:12]
    posts = [json.loads(l) for l in raw.decode("utf-8").splitlines() if l.strip()]
    for i, p in enumerate(posts, 1):
        p.setdefault("id", f"U{i:03d}")
        p.setdefault("text", "")
    imgs = {Path(f.filename).name: f.file.read() for f in (images or []) if f.filename}
    if not imgs and key in STATE.get("images", {}):
        imgs = STATE["images"][key]          # 같은 파일을 다른 모델로 다시 돌릴 때 이미지를 다시 올리지 않아도 됨
    STATE.setdefault("images", {})[key] = imgs
    cl = classifier()
    name = model_name(model)
    with LOCK:
        classify.LLM_URL = vision.LLM_URL = MODELS[model]
        t0 = time.time()
        rows = cl.classify_posts(posts, concurrency=8, defense=True, images=imgs)
        dt = time.time() - t0
        classify.LLM_URL = vision.LLM_URL = MODELS["기본"]
    STATE["runs"][(key, model)] = {"rows": rows, "name": name, "t": time.time()}
    if model != "기본":
        other_model = "기본"
    else:   # 기본을 돌렸으면 가장 최근에 돌린 맞춤 학습 모델과 비교
        done = sorted(((v["t"], m) for (k, m), v in STATE["runs"].items() if k == key and m != "기본"), reverse=True)
        other_model = done[0][1] if done else "맞춤 학습 v2"
    o = STATE["runs"].get((key, other_model))
    other = (o["rows"], o["name"], other_model == "기본") if o else None
    today = date or max(r["time"][:10] for r in rows)
    page = build(rows, file.filename, today, imgs, name, other, meta=[f"분석 {dt:.1f}초"],
                 form=ui.upload_form(today, with_model=other_model, models=list(MODELS)))   # 다음 분석은 비교할 모델을 미리 골라 둠
    STATE["last"] = page
    return page


@app.post("/export")
def export(rows: list[dict] = Body(...)):
    """고친 글을 (본문, 정답 이슈)로 학습 데이터 파일에 덧붙임 (AC-14). 대기실은 학습 라벨 '해당 없음'으로 저장"""
    EXPORT.parent.mkdir(parents=True, exist_ok=True)
    ok = [r for r in rows if r.get("text") and r.get("issue") in ui.ISSUE_OPTIONS]
    with EXPORT.open("a", encoding="utf-8") as f:
        for r in ok:
            f.write(json.dumps({"text": r["text"], "issue": "해당 없음" if r["issue"] == "대기실" else r["issue"],
                                "source_id": r.get("id"), "before": r.get("before")}, ensure_ascii=False) + "\n")
    total = sum(1 for l in EXPORT.read_text(encoding="utf-8").splitlines() if l.strip())
    return {"saved": len(ok), "total": total, "file": str(EXPORT.relative_to(BASE))}


if __name__ == "__main__":   # 두 모델 결과 파일 → 비교·고치기가 들어간 독립 HTML  [모델 키, 기본값 '맞춤 학습']
    import sys
    b_path, c_path, dst = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    c_key = sys.argv[4] if len(sys.argv) > 4 else "맞춤 학습"
    load = lambda p: [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    meta = json.loads((BASE / "results/models_24h.json").read_text(encoding="utf-8")) if (BASE / "results/models_24h.json").exists() else {}
    b_rows, c_rows = load(b_path), load(c_path)
    b_name, c_name = meta.get("기본", "기본"), meta.get(c_key, c_key)
    dst.write_text(build(c_rows, c_path.name, None, {}, c_name, (b_rows, b_name, True)), encoding="utf-8")
    print("saved", dst)
