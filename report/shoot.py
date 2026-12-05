"""보고서용: 결과 페이지(page_24h_v2.html)의 부분별 스크린샷 → report/shots/"""
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "report/shots"; OUT.mkdir(parents=True, exist_ok=True)
URL = (ROOT / "results/page_24h_v2.html").as_uri()

def clip(pg, loc, name, max_h=None, pad=0):
    loc.scroll_into_view_if_needed(); pg.wait_for_timeout(150)
    b = loc.bounding_box()
    y = b["y"] + pg.evaluate("window.scrollY"); h = b["height"] if not max_h else min(b["height"], max_h)
    pg.screenshot(path=OUT / name, full_page=True, clip={"x": b["x"] - pad, "y": y - pad, "width": b["width"] + 2 * pad, "height": h + 2 * pad})

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=2)
    pg.goto(URL); pg.wait_for_timeout(800)
    pg.screenshot(path=OUT / "01_top.png")                               # 머리말 + 메뉴 + 첫 화면 (내보내기 줄 포함)
    pg.add_style_tag(content=".exportbar{display:none!important} nav.toc{position:static!important} th{position:static!important}")
    clip(pg, pg.locator("#cmp"), "02_cmp.png", max_h=640)
    clip(pg, pg.locator("#sum"), "03_sum.png", pad=4)
    clip(pg, pg.locator("#heat"), "04_heat.png")
    pg.locator('td[data-panel="cell-1-1"]').click(); pg.wait_for_timeout(400)
    clip(pg, pg.locator("#cell-1-1"), "05_panel.png", max_h=560)
    pg.locator('td[data-panel="cell-1-1"]').click(); pg.wait_for_timeout(200)   # 다시 눌러 닫기
    clip(pg, pg.locator("#alerts .alert").nth(1), "06_alert.png", pad=4)
    clip(pg, pg.locator("#alerts .alert").first, "06b_alert_img.png", pad=4)
    clip(pg, pg.locator("#imgs"), "07_imgs.png", max_h=620)
    pg.locator("#imgs .gitem details.desc summary").first.click(); pg.wait_for_timeout(200)
    clip(pg, pg.locator("#imgs .gitem").first, "08_vlm_desc.png", pad=4)
    pg.locator("#wait summary").first.click(); pg.wait_for_timeout(300)
    clip(pg, pg.locator("#wait"), "09_wait.png", max_h=460)
    clip(pg, pg.locator("#sus"), "10_sus.png", max_h=460)
    # 고치기 → 내보내기 줄
    pg.add_style_tag(content=".exportbar{display:block!important}")
    sel = pg.locator("#cmp select.fix").nth(2); sel.scroll_into_view_if_needed()
    sel.select_option("내부 정보 유출"); pg.wait_for_timeout(300)
    pg.evaluate("window.scrollTo(0, document.querySelector('#cmp').offsetTop + 250)"); pg.wait_for_timeout(200)
    pg.screenshot(path=OUT / "11_fix_export.png", clip={"x": 0, "y": 240, "width": 1280, "height": 560})
    # 이미지 크게 보기
    pg.add_style_tag(content=".exportbar{display:none!important}")
    img = pg.locator("#imgs .gitem img").nth(1); img.scroll_into_view_if_needed(); img.click(); pg.wait_for_timeout(400)
    pg.screenshot(path=OUT / "12_lightbox.png")
    b.close()
print("ok")
