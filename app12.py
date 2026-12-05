"""12시간 목표 화면 (L1, L2, L3, L6, AC-09~AC-12). 8시간 화면(app.py)과 따로 둔다. 디자인은 ui.py.

- GET  /         업로드 폼 (+ 마지막 분석 결과)
- POST /analyze  글 파일(JSONL)과 기준 날짜, (선택) 이미지 파일들 → 분석 → 같은 화면에 급증 표·대기실
- 칸을 누르면 그 칸의 글 목록(채널, 시간, 본문, 확신도), 급증 칸이면 확산 순서도 보임
- 이미지 글은 썸네일, VLM 설명 글, 이슈를 함께 보여 줌

사용:
  MMPROJ=1 bash start_server.sh 8
  python3.12 -m uvicorn app12:app --host 0.0.0.0 --port 8012
  python3.12 app12.py results/results_12h.jsonl results/page_12h.html     # 분석 결과를 HTML 파일로 저장
"""
import json
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse

import ui
from spread import spread_order

BASE = Path(__file__).parent
app = FastAPI(title="텔레그램 위협 조기 경보 (12시간)")
STATE: dict = {}          # 마지막 분석 결과
_CL = None                # 분류기(검색 모델 포함)는 처음 쓸 때 한 번 띄움
STAGE, SUB = "12시간 목표", "글 파일을 올려 분석 · 이미지 글은 VLM이 설명 글로 바꿔 분류 · 급증 칸의 확산 순서"


def classifier():
    global _CL
    if _CL is None:
        from classify import Classifier
        _CL = Classifier()
    return _CL


def render12(rows, source, today, images, retriever, meta=(), editable=False, extra_top="", form="", stage=STAGE, sub=SUB,
             extra_script="") -> str:
    """분석 결과 → 완성된 HTML 문서"""
    content, info = ui.render_dashboard(rows, today=today, spreads_fn=lambda rep, rs: spread_order(rep, rs, retriever),
                                        editable=editable, extra_top=extra_top)
    sections = info["sections"]
    if extra_top:
        sections = [("cmp", "모델 비교")] + sections
    return ui.page("텔레그램 위협 조기 경보", stage, sub, [f"입력 {source}", f"기준 날짜 {info['today']}", *meta],
                   content, sections, images, info["images"], form, extra_script)


def empty(form: str, stage=STAGE, sub=SUB) -> str:
    return ui.page("텔레그램 위협 조기 경보", stage, sub, [], '<div class="card empty">아직 분석한 파일이 없음 · 위에서 글 파일을 올리고 분석을 누르세요</div>',
                   [], form=form)


@app.get("/", response_class=HTMLResponse)
def index():
    if not STATE:
        return empty(ui.upload_form("2026-12-04"))
    return STATE["html"]


@app.post("/analyze", response_class=HTMLResponse)
def analyze(file: UploadFile = File(...), date: str = Form(""), images: list[UploadFile] | None = File(None)):
    # 동기 함수: FastAPI가 스레드에서 돌려 분석 중에도 다른 요청을 받음
    posts = [json.loads(l) for l in file.file.read().decode("utf-8").splitlines() if l.strip()]
    for i, p in enumerate(posts, 1):
        p.setdefault("id", f"U{i:03d}")
        p.setdefault("text", "")
    imgs = {Path(f.filename).name: f.file.read() for f in (images or []) if f.filename}
    cl = classifier()
    t0 = time.time()
    rows = cl.classify_posts(posts, concurrency=8, defense=True, images=imgs)
    dt = time.time() - t0
    today = date or max(r["time"][:10] for r in rows)
    page = render12(rows, file.filename, today, imgs, cl.r, meta=[f"분석 {dt:.1f}초", "모델 Qwen3.5-4B Q4_K_M + mmproj"],
                    form=ui.upload_form(today))
    STATE.update(html=page, rows=rows)
    return page


if __name__ == "__main__":   # 분석 결과 파일 → 독립 HTML (폼 없이, 이미지는 페이지 안에 넣음)
    import sys
    from retrieve import Retriever
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    rows = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
    dst.write_text(render12(rows, src.name, sys.argv[3] if len(sys.argv) > 3 else None, {}, Retriever(),
                            meta=["모델 Qwen3.5-4B Q4_K_M + mmproj"]), encoding="utf-8")
    print("saved", dst)
