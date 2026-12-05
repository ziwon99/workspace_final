"""demo.html을 30fps로 한 장씩 찍어 demo.mp4로 만듦.
사용: python3.12 video/render.py              → demo.mp4 (프로젝트 폴더)
      python3.12 video/render.py --stills 2 5 9 → video/stills/t*.png (확인용)
"""
import argparse, subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--html", default=str(HERE / "demo.html")); ap.add_argument("--fps", type=int, default=30); ap.add_argument("--sec", type=float, default=30.0)
ap.add_argument("--out", default=str(HERE.parent / "demo.mp4")); ap.add_argument("--stills", type=float, nargs="*")
a = ap.parse_args()
URL = Path(a.html).resolve().as_uri() + "?frames=1"
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    pg.goto(URL); pg.wait_for_load_state("networkidle"); pg.evaluate("document.fonts.ready")
    if a.stills is not None:
        (HERE / "stills").mkdir(exist_ok=True)
        for t in a.stills:
            pg.evaluate(f"render({t})"); pg.screenshot(path=HERE / f"stills/t{t:05.2f}.png")
    else:
        n = int(a.sec * a.fps)
        ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(a.fps), "-c:v", "png", "-i", "-",
                               "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium", "-movflags", "+faststart", a.out],
                              stdin=subprocess.PIPE)
        for i in range(n):
            pg.evaluate(f"render({i / a.fps})")
            ff.stdin.write(pg.screenshot(type="png"))
            if i % 150 == 0: print("frame", i, "/", n, flush=True)
        ff.stdin.close(); ff.wait()
        print("saved", a.out)
    b.close()
