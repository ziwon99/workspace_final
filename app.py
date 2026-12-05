"""결과 페이지 (T09, T17, D3). 입력 폼 없이 분류 결과 파일을 읽어 HTML 1장을 돌려준다. 디자인은 ui.py.

사용:
  RESULTS=results/results_8h.jsonl uvicorn app:app --host 0.0.0.0 --port 8000
  python app.py results/results_8h.jsonl results/page_8h.html [off]     # HTML 파일로 저장 (off: 대기실 없이, 4시간 결과)
"""
import json
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import HTMLResponse

import ui
from aggregate import WAITROOM_THRESHOLD

BASE = Path(__file__).parent
app = FastAPI(title="텔레그램 위협 조기 경보")


def load_rows(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def render(rows: list[dict], source: str, threshold) -> str:
    stage = "8시간 목표" if threshold is not None else "4시간 목표"
    sub = ("글마다 이슈를 붙여 채널 × 이슈 급증을 찾고, 글 속 지시문은 막고 이슈 밖 글은 대기실로 보냄"
           if threshold is not None else "글마다 이슈를 붙여 채널 × 이슈 급증을 찾음")
    content, info = ui.render_dashboard(rows, threshold=threshold)
    return ui.page("텔레그램 위협 조기 경보", stage, sub, [f"입력 {source}", f"기준 날짜 {info['today']}", "모델 Qwen3.5-4B Q4_K_M"],
                   content, info["sections"])


@app.get("/", response_class=HTMLResponse)
def index():
    path = BASE / os.environ.get("RESULTS", "results/results.jsonl")
    th = os.environ.get("WAITROOM", "on")   # 4시간 결과는 WAITROOM=off
    return render(load_rows(path), path.name, WAITROOM_THRESHOLD if th == "on" else None)


if __name__ == "__main__":
    import sys
    p = Path(sys.argv[1])
    th = None if len(sys.argv) > 3 and sys.argv[3] == "off" else WAITROOM_THRESHOLD
    Path(sys.argv[2]).write_text(render(load_rows(p), p.name, th), encoding="utf-8")
    print("saved", sys.argv[2])
