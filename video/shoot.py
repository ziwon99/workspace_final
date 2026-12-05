"""결과 페이지(page_24h_v2.html) 실제 화면을 캡처해 영상 장면에 씀.
고정 메뉴·내보내기 줄은 캡처를 가리므로 숨김."""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "results/page_24h_v2.html").as_uri()
OUT = ROOT / "video/shots"
OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1.5)
    pg.goto(PAGE); pg.wait_for_timeout(800)
    pg.add_style_tag(content=".exportbar{display:none!important} nav.toc{position:static!important} th{position:static!important}")
    pg.wait_for_timeout(200)
    pg.screenshot(path=OUT / "top.png")
    for sid in ["heat", "alerts", "imgs"]:
        el = pg.locator(f"#{sid}"); el.scroll_into_view_if_needed(); pg.wait_for_timeout(200)
        el.screenshot(path=OUT / f"{sid}.png")
    pg.locator('td[data-panel="cell-1-1"]').click(); pg.wait_for_timeout(500)
    pg.locator("#cell-1-1").screenshot(path=OUT / "panel.png")
    b.close()
print("ok")
