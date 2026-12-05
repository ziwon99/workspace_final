"""결과 화면 공통 디자인 (8·12·24시간 화면이 함께 씀).

render_dashboard(): 요약 카드 → 급증 표(히트맵 + 8일 추이) → 칸별 글 목록 → 급증 경보 카드(대표 글 + 확산 순서)
                    → 이미지 글 갤러리 → 대기실 → 지시문 의심 글
page(): 머리띠, 목차, 이미지 확대 보기, 칸 클릭 스크립트를 붙인 HTML 문서
본문은 모두 공격자가 쓸 수 있는 글이므로 html.escape 로 이스케이프한다.
"""
import base64
import html
import json
from datetime import date, timedelta
from pathlib import Path

from aggregate import ISSUES, WAITROOM_THRESHOLD, aggregate, is_waitroom

BASE = Path(__file__).parent
IMG_DIR = BASE / "data/images"
EXAMPLES = {ex["id"]: f'({c["issue"]}) {ex["text"]}'
            for c in json.loads((BASE / "data/issue_cards.json").read_text(encoding="utf-8")) for ex in c["examples"]}
e = html.escape

# 이슈별 고정 색 (빨강은 '급증' 전용으로 남겨 둠)
ISSUE_COLOR = {"기관 사칭": "#7c3aed", "스미싱 링크": "#c2410c", "개인정보 판매": "#1d4ed8", "내부 정보 유출": "#0f766e",
               "대기실": "#6b7280"}
ISSUE_OPTIONS = ISSUES + ["대기실"]
SPIKE_CHIP = '<span class="chip spike">급증</span>'
SPIKE_FLAG = f'<span class="flag">{SPIKE_CHIP}</span>'

CSS = """
:root{--bg:#f4f6f9;--card:#fff;--ink:#1b1f24;--sub:#5b6470;--line:#e3e7ed;--red:#d92d20;--red-bg:#fdecea;--amber-bg:#fff6e0;
--blue:#2563eb;--radius:12px;--shadow:0 1px 2px rgba(16,24,40,.06),0 1px 3px rgba(16,24,40,.08)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.55 system-ui,-apple-system,'Noto Sans KR','Apple SD Gothic Neo',sans-serif}
.top{background:linear-gradient(120deg,#0f1b3d,#1e3a8a);color:#fff;padding:22px 0 18px}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}
.top h1{margin:0;font-size:22px;letter-spacing:-.3px;display:flex;align-items:center;gap:10px}
.top .stage{font-size:12px;font-weight:600;background:rgba(255,255,255,.16);border-radius:999px;padding:3px 10px}
.top .sub{color:#c7d2fe;margin-top:6px;font-size:13px}
.top .meta{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.top .meta span{background:rgba(255,255,255,.1);border:1px solid rgba(255,255,255,.18);border-radius:8px;padding:3px 10px;font-size:12.5px}
nav.toc{position:sticky;top:0;z-index:20;background:rgba(244,246,249,.92);backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}
nav.toc .wrap{display:flex;gap:6px;overflow-x:auto;padding-top:8px;padding-bottom:8px}
nav.toc a{color:var(--sub);text-decoration:none;font-size:13px;padding:5px 12px;border-radius:999px;white-space:nowrap}
nav.toc a:hover{background:#e5e9f0;color:var(--ink)}
section{margin:22px 0;scroll-margin-top:60px}
.panel{scroll-margin-top:60px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:18px 20px}
h2{font-size:17px;margin:0 0 4px;letter-spacing:-.2px;display:flex;align-items:center;gap:8px}
h2 .count{font-size:12px;font-weight:600;color:var(--sub);background:#eef1f5;border-radius:999px;padding:2px 9px}
.hint{color:var(--sub);font-size:12.5px;margin:0 0 12px}
/* 요약 카드 */
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);padding:14px 16px}
.kpi .l{color:var(--sub);font-size:12.5px} .kpi .v{font-size:28px;font-weight:700;letter-spacing:-.5px;margin-top:2px}
.kpi .s{color:var(--sub);font-size:12px}
.kpi.alert{border-color:#f5b5ae;background:linear-gradient(180deg,#fff,#fff5f4)} .kpi.alert .v{color:var(--red)}
.kpi.ok .v{color:#15803d} .kpi.bad .v{color:var(--red)}
/* 이슈 배지 */
.badge{display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:600;border-radius:999px;padding:2px 9px;white-space:nowrap}
.badge i{width:7px;height:7px;border-radius:50%;display:inline-block}
.chip{display:inline-block;font-size:11.5px;border-radius:6px;padding:1px 7px;background:#eef1f5;color:#374151;margin:1px 2px 1px 0;white-space:nowrap}
.chip.ev{cursor:help;border:1px dashed #c3cad5;background:#fff}
.chip.warn{background:#fff4ce;color:#7a5200;font-weight:600}
.chip.img{background:#e0ecff;color:#1e40af;font-weight:600}
.chip.spike{background:var(--red);color:#fff;font-weight:700}
/* 히트맵 */
table.heat{width:100%;border-collapse:separate;border-spacing:6px;table-layout:fixed}
table.heat th{font-size:13px;color:var(--sub);font-weight:600;padding:4px;text-align:center}
table.heat th.ch{text-align:left;color:var(--ink);font-size:13.5px;width:120px}
td.cell{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 10px 8px;cursor:pointer;text-align:left;vertical-align:top;
transition:transform .08s,box-shadow .08s;position:relative}
td.cell:hover{transform:translateY(-1px);box-shadow:0 4px 12px rgba(16,24,40,.12)}
td.cell.sel{outline:3px solid var(--blue);outline-offset:1px}
td.cell .n{font-size:24px;font-weight:700;line-height:1.1} td.cell .n small{font-size:12px;font-weight:500;color:var(--sub);margin-left:3px}
td.cell .g{font-size:12px;font-weight:600;color:var(--sub)} td.cell .avg{font-size:11.5px;color:var(--sub)}
td.cell.up{background:var(--amber-bg);border-color:#f3d48a} td.cell.up .g{color:#a15c00}
td.cell.down .g{color:#6b7280}
td.cell.spike{background:var(--red-bg);border:2px solid var(--red)} td.cell.spike .g{color:var(--red)}
td.cell .flag{position:absolute;top:8px;right:8px}
svg.spark{display:block;margin-top:6px}
.legend{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:var(--sub);margin-top:8px}
.legend span{display:inline-flex;align-items:center;gap:6px} .legend b{width:14px;height:14px;border-radius:4px;display:inline-block;border:1px solid var(--line)}
/* 칸 글 목록 */
.panel{display:none;margin-top:14px;border:2px solid var(--blue);border-radius:var(--radius);background:#fff;padding:16px 18px;box-shadow:var(--shadow)}
.panel.open{display:block}
.panel h3{margin:0 0 4px;font-size:15.5px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.panel .close{margin-left:auto;cursor:pointer;color:var(--sub);font-size:13px;border:1px solid var(--line);border-radius:8px;padding:2px 10px;background:#fff}
.tools{display:flex;gap:8px;margin-top:6px} .tools button{font-size:12.5px;border:1px solid var(--line);background:#fff;border-radius:8px;padding:4px 12px;cursor:pointer;color:var(--sub)}
.tools button:hover{color:var(--ink);border-color:#c3cad5}
table.list{width:100%;border-collapse:collapse;margin-top:10px;font-size:13px}
table.list th{position:sticky;top:44px;background:#f8fafc;color:var(--sub);font-weight:600;font-size:12px;text-align:left;padding:8px;border-bottom:1px solid var(--line)}
table.list td{padding:8px;border-bottom:1px solid #eef1f5;vertical-align:top}
table.list tr:hover td{background:#fafbfd}
table.list tr.today td{background:#fffbea} table.list tr.today td:first-child{box-shadow:inset 3px 0 0 #f59e0b}
td.nw{white-space:nowrap;color:var(--sub);font-size:12.5px}
.conf{display:inline-flex;align-items:center;gap:6px;white-space:nowrap;font-variant-numeric:tabular-nums}
.conf .bar{width:46px;height:6px;border-radius:3px;background:#e5e7eb;overflow:hidden} .conf .bar i{display:block;height:100%;background:#64748b}
.conf.low{color:#b45309;font-weight:600} .conf.low .bar i{background:#f59e0b}
details.desc{margin-top:6px} details.desc summary{cursor:pointer;color:var(--blue);font-size:12px}
details.desc div{white-space:pre-line;color:#374151;font-size:12px;background:#f6f8fa;border-radius:8px;padding:8px 10px;margin-top:4px}
img.th{width:96px;height:auto;border:1px solid var(--line);border-radius:8px;display:block;margin:6px 0;cursor:zoom-in;background:#fff}
/* 급증 경보 카드 */
.alerts{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:14px}
.alert{background:#fff;border:1px solid var(--line);border-top:4px solid var(--red);border-radius:var(--radius);box-shadow:var(--shadow);padding:16px 18px}
.alert .hd{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.alert .ch{font-weight:700;font-size:15px}
.alert .nums{display:flex;align-items:flex-end;gap:14px;margin:12px 0 8px}
.alert .nums svg{margin-left:auto}
.alert .row{display:flex;flex-wrap:wrap;align-items:center;gap:6px}
.alert .big{font-size:34px;font-weight:800;color:var(--red);line-height:1;white-space:nowrap} .alert .big small{font-size:13px;color:var(--sub);font-weight:500;margin-left:4px}
.alert .vs{font-size:12.5px;color:var(--sub);white-space:nowrap;padding-bottom:2px}
blockquote{margin:10px 0 8px;padding:10px 12px;background:#f8fafc;border-left:3px solid #cbd5e1;border-radius:6px;color:#1f2937}
.timeline{display:flex;flex-wrap:wrap;align-items:stretch;gap:6px;margin-top:8px}
.step{background:#f1f5f9;border-radius:10px;padding:7px 10px;font-size:12px;min-width:120px}
.step b{display:block;font-size:13px} .step.first{background:#fee4e2;border:1px solid #f9b4ab}
.arrow{align-self:center;color:#94a3b8;font-size:16px}
.subt{font-size:12.5px;font-weight:700;color:#374151;margin-top:12px}
/* 이미지 갤러리 */
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}
.gitem{background:#fff;border:1px solid var(--line);border-radius:var(--radius);overflow:hidden;box-shadow:var(--shadow)}
.gitem img{width:100%;height:130px;object-fit:cover;object-position:top;display:block;cursor:zoom-in;border-bottom:1px solid var(--line)}
.gitem .b{padding:10px 12px;font-size:12.5px} .gitem .b .row{display:flex;justify-content:space-between;align-items:center;gap:6px}
details.fold>summary{cursor:pointer;list-style:none} details.fold>summary::-webkit-details-marker{display:none}
details.fold>summary h2:after{content:"펼치기 ▾";font-size:12px;font-weight:500;color:var(--blue);margin-left:auto}
details.fold[open]>summary h2:after{content:"접기 ▴"}
/* 폼 */
form.up{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px 18px;align-items:end}
form.up label{display:flex;flex-direction:column;gap:5px;font-size:12.5px;font-weight:600;color:#374151}
form.up input[type=file],form.up input[type=date],form.up select{font:inherit;font-weight:400;border:1px solid #cfd6df;border-radius:8px;padding:7px 9px;background:#fff}
.btn{font:inherit;font-weight:700;background:var(--blue);color:#fff;border:0;border-radius:10px;padding:10px 22px;cursor:pointer}
.btn:hover{background:#1d4ed8} .btn.ghost{background:#fff;color:var(--ink);border:1px solid #cfd6df;font-weight:600}
#busy{display:none;align-items:center;gap:8px;color:#92400e;font-weight:600;font-size:13px}
#busy i{width:14px;height:14px;border:2px solid #fcd34d;border-top-color:#92400e;border-radius:50%;animation:spin 1s linear infinite;display:inline-block}
@keyframes spin{to{transform:rotate(360deg)}}
.empty{text-align:center;color:var(--sub);padding:40px 0}
/* 확대 보기 */
#lb{position:fixed;inset:0;background:rgba(15,23,42,.78);display:none;align-items:center;justify-content:center;z-index:50;cursor:zoom-out}
#lb img{max-width:92vw;max-height:88vh;border-radius:10px;background:#fff;box-shadow:0 10px 40px rgba(0,0,0,.4)}
select.fix{font:inherit;font-size:12px;border:1px solid #cfd6df;border-radius:6px;padding:3px 4px;background:#fff}
select.fix.changed{background:#fff4ce;border-color:#d97706}
footer{color:var(--sub);font-size:12px;padding:30px 0 50px;text-align:center}
"""

SCRIPT = """<div id="lb" onclick="this.style.display='none'"><img alt=""></div>
<script>
if (window.IMGS) document.querySelectorAll("img[data-img]").forEach(im => { im.src = IMGS[im.dataset.img] || ""; });
document.querySelectorAll("img.th, .gitem img").forEach(im => im.addEventListener("click", ev => {
  ev.stopPropagation(); const lb = document.getElementById("lb"); lb.querySelector("img").src = im.src; lb.style.display = "flex"; }));
document.addEventListener("keydown", ev => { if (ev.key === "Escape") document.getElementById("lb").style.display = "none"; });
document.querySelectorAll("td.cell").forEach(td => td.addEventListener("click", () => {
  const p = document.getElementById(td.dataset.panel), wasOpen = p.classList.contains("open");
  showAll(false);
  if (!wasOpen) { p.classList.add("open"); td.classList.add("sel"); p.scrollIntoView({behavior: "smooth", block: "start"}); }
}));
function showAll(open) {
  document.querySelectorAll(".panel").forEach(p => p.classList.toggle("open", open));
  document.querySelectorAll("td.cell").forEach(td => td.classList.remove("sel"));
}
</script>"""


# ---------- 작은 부품 ----------
def badge(issue: str) -> str:
    c = ISSUE_COLOR.get(issue, "#6b7280")
    return f'<span class="badge" style="background:{c}1a;color:{c}"><i style="background:{c}"></i>{e(issue)}</span>'


def conf_html(v) -> str:
    v = float(v or 0)
    return f'<span class="conf{" low" if v < 0.7 else ""}"><span class="bar"><i style="width:{v * 100:.0f}%"></i></span>{v:.2f}</span>'


def evidence_html(ids) -> str:
    return "".join(f'<span class="chip ev" title="{e(EXAMPLES.get(i, ""))}">{e(i)}</span>' for i in ids or [])


def flags(r: dict) -> str:
    return '<span class="chip warn">⚠ 지시문 의심</span>' if r.get("injection_suspected") else ""


def final_issue(r: dict, threshold=WAITROOM_THRESHOLD) -> str:
    return "대기실" if is_waitroom(r, threshold) else r["issue"]


def img_data(name: str, images: dict[str, bytes]) -> str:
    data = images.get(name)
    if data is None and (IMG_DIR / name).exists():
        data = (IMG_DIR / name).read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode() if data else ""


def export_text(r: dict) -> str:
    if r.get("image"):
        return ((r.get("text") or "") + "\n[이미지 내용]\n" + (r.get("image_desc") or "")).strip()
    return r.get("text") or ""


def fix_cell(r: dict, threshold=WAITROOM_THRESHOLD) -> str:
    """24시간 목표(X6): 글 1건의 이슈 고치기 선택 상자"""
    cur = final_issue(r, threshold)
    opts = "".join(f'<option{" selected" if o == cur else ""}>{e(o)}</option>' for o in ISSUE_OPTIONS)
    return (f'<td><select class="fix" data-id="{e(r["id"])}" data-orig="{e(cur)}" '
            f'data-text="{e(export_text(r))}">{opts}</select></td>')


def body_html(r: dict, thumb: bool = True) -> str:
    out = e(r.get("text") or "")
    if r.get("image"):
        out += f' <span class="chip img">🖼 이미지 글</span>'
        if thumb:
            out += f'<img class="th" data-img="{e(r["image"])}" alt="{e(r["image"])}">'
        out += f'<details class="desc"><summary>VLM 설명 글 보기</summary><div>{e(r.get("image_desc") or "")}</div></details>'
    return out + " " + flags(r)


def sparkline(daily: list[int], spike: bool, color: str, w: int = 120, h: int = 30) -> str:
    """8일(평소 7일 + 오늘) 막대. 오늘 막대만 색을 칠함"""
    m = max(max(daily), 1)
    bw = w / len(daily)
    bars = ""
    for i, v in enumerate(daily):
        bh = max(1.5, (h - 2) * v / m)
        fill = ("#d92d20" if spike else color) if i == len(daily) - 1 else "#cbd5e1"
        bars += f'<rect x="{i * bw + 1:.1f}" y="{h - bh:.1f}" width="{bw - 3:.1f}" height="{bh:.1f}" rx="1.5" fill="{fill}"><title>{v}건</title></rect>'
    return f'<svg class="spark" width="{w}" height="{h}" viewBox="0 0 {w} {h}" aria-label="8일 추이">{bars}</svg>'


def daily_counts(posts: list[dict], today: str) -> list[int]:
    t = date.fromisoformat(today)
    days = [str(t - timedelta(days=i)) for i in range(7, -1, -1)]
    return [sum(1 for r in posts if r["time"][:10] == d) for d in days]


def timeline_html(sp: list[dict]) -> str:
    if not sp:
        return ""
    steps = []
    for i, s in enumerate(sp):
        steps.append(f'<div class="step{" first" if i == 0 else ""}"><b>{e(s["channel"])}</b>'
                     f'{e(s["first_time"][5:].replace("T", " "))} · {e(s["first_id"])}<br>비슷한 글 {s["count"]}건'
                     f'{"<br><b style=color:#b42318>처음 올라온 채널</b>" if i == 0 else ""}</div>')
    note = "" if len(sp) > 1 else '<div class="hint" style="margin-top:6px">다른 채널에서는 비슷한 글이 아직 없음</div>'
    return ('<div class="subt">확산 순서 <span style="font-weight:400;color:var(--sub)">· 대표 글과 같은 이슈, 유사도 0.85 이상 글의 채널별 첫 등장</span></div>'
            f'<div class="timeline">{"<span class=arrow>→</span>".join(steps)}</div>{note}')


def post_table(posts: list[dict], today: str, editable: bool, threshold, show_issue: bool = False) -> str:
    th_issue = "<th>이슈</th>" if show_issue else ""
    rows = ""
    for r in posts:
        iss = f"<td>{badge(final_issue(r, threshold))}</td>" if show_issue else ""
        rows += (f'<tr class="{"today" if r["time"][:10] == today else ""}"><td class="nw">{e(r["id"])}</td>'
                 f'<td class="nw">{e(r["channel"])}</td><td class="nw">{e(r["time"][5:].replace("T", " "))}</td>'
                 f'<td>{body_html(r)}</td>{iss}<td>{conf_html(r.get("confidence"))}</td><td>{evidence_html(r.get("evidence"))}</td>'
                 f'{fix_cell(r, threshold) if editable else ""}</tr>')
    if not rows:
        return '<div class="empty">이 칸에 분류된 글 없음</div>'
    return (f'<table class="list"><tr><th>글</th><th>채널</th><th>시간</th><th>본문</th>{th_issue}<th>확신도</th><th>근거 글</th>'
            f'{"<th>고치기</th>" if editable else ""}</tr>{rows}</table>')


# ---------- 화면 ----------
def render_dashboard(rows: list[dict], *, today: str | None = None, threshold=WAITROOM_THRESHOLD, spreads_fn=None,
                     editable: bool = False, extra_top: str = "") -> tuple[str, dict]:
    """(본문 HTML, 요약 정보). spreads_fn(rep, rows) 가 있으면 급증 칸에 확산 순서를 붙임"""
    agg = aggregate(rows, today=today, threshold=threshold)
    cells, c, td = agg["cells"], agg["counts"], agg["today"]
    spikes = [x for x in cells.values() if x["spike"]]
    sus = [r for r in rows if r.get("injection_suspected")]
    img_rows = [r for r in rows if r.get("image")]
    classified = [r for r in rows if not is_waitroom(r, threshold)]
    spreads = {(x["channel"], x["issue"]): spreads_fn(x["rep"], classified) for x in spikes} if spreads_fn else {}

    # 요약 카드
    kpis = (f'<div class="kpi"><div class="l">분석한 글</div><div class="v">{c["total"]}</div>'
            f'<div class="s">{"이미지 글 " + str(len(img_rows)) + "건 포함 · " if img_rows else ""}기준 날짜 {e(td)}</div></div>'
            f'<div class="kpi{" alert" if spikes else ""}"><div class="l">급증 칸</div><div class="v">{len(spikes)}<span style="font-size:15px;color:var(--sub)"> / {len(cells)}</span></div>'
            f'<div class="s">{" · ".join(e(x["channel"] + "×" + x["issue"]) for x in spikes) or "급증 없음"}</div></div>')
    if threshold is not None:
        kpis += (f'<div class="kpi"><div class="l">대기실</div><div class="v">{c["waitroom"]}</div>'
                 f'<div class="s">이슈에 안 맞거나 확신도 {threshold} 미만</div></div>')
    kpis += (f'<div class="kpi"><div class="l">지시문 의심</div><div class="v">{len(sus)}</div><div class="s">지시는 따르지 않고 내용대로 분류</div></div>'
             f'<div class="kpi {"ok" if c["check_ok"] else "bad"}"><div class="l">건수 검증</div><div class="v">{"✓ 일치" if c["check_ok"] else "✗ 불일치"}</div>'
             f'<div class="s">16칸 {c["cells_sum"]} + 대기실 {c["waitroom"]} = {c["cells_sum"] + c["waitroom"]} / 전체 {c["total"]}</div></div>')

    # 히트맵
    head = "".join(f'<th>{badge(i)}</th>' for i in agg["issues"])
    body, panels = "", ""
    for ci, ch in enumerate(agg["channels"]):
        tds = ""
        for ii, iss in enumerate(agg["issues"]):
            x = cells[(ch, iss)]
            pid = f"cell-{ci}-{ii}"
            daily = daily_counts(x["posts"], td)
            g = x["growth"]
            cls = "spike" if x["spike"] else ("up" if g is not None and g >= 50 else ("down" if g is not None and g < 0 else ""))
            n_img = sum(1 for r in x["posts"] if r.get("image") and r["time"][:10] == td)
            tds += (f'<td class="cell {cls}" data-panel="{pid}" title="눌러서 이 칸의 글 {len(x["posts"])}건 보기">'
                    f'{SPIKE_FLAG if x["spike"] else ""}'
                    f'<div class="n">{x["today"]}<small>건 오늘</small></div><div class="g">{e(x["label"])}</div>'
                    f'<div class="avg">평소 {x["base_avg"]}/일{f" · 🖼 {n_img}" if n_img else ""}</div>'
                    f'{sparkline(daily, x["spike"], ISSUE_COLOR[iss])}</td>')
            sp = timeline_html(spreads.get((ch, iss))) if x["spike"] and spreads_fn else ""
            rep = f'<span class="chip">대표 글 {e(x["rep"]["id"])}</span>' if x["spike"] else ""
            panels += (f'<div class="panel" id="{pid}"><h3>{e(ch)} {badge(iss)} 전체 {len(x["posts"])}건 · 오늘 {x["today"]}건 · {e(x["label"])}'
                       f'{SPIKE_CHIP if x["spike"] else ""} {rep}'
                       f'<span class="close" onclick="showAll(false)">닫기 ✕</span></h3>'
                       f'<div class="hint">노란 줄 = 오늘 글 · 확신도 0.7 미만은 주황색 · 근거 글 번호에 마우스를 올리면 예시 글 본문 · 이미지를 누르면 크게 보기</div>'
                       f'{sp}{post_table(x["posts"], td, editable, threshold)}</div>')
        body += f'<tr><th class="ch">{e(ch)}</th>{tds}</tr>'
    legend = ('<div class="legend"><span><b style="background:var(--red-bg);border:2px solid var(--red)"></b>급증: +100% 이상 · 오늘 5건 이상</span>'
              '<span><b style="background:var(--amber-bg)"></b>+50% 이상</span><span><b></b>평소 수준 이하</span>'
              '<span><svg width="28" height="12"><rect x="0" y="4" width="5" height="8" fill="#cbd5e1"/><rect x="7" y="2" width="5" height="10" fill="#cbd5e1"/>'
              '<rect x="14" y="6" width="5" height="6" fill="#cbd5e1"/><rect x="21" y="0" width="5" height="12" fill="#d92d20"/></svg>8일 추이 (마지막 막대 = 오늘)</span></div>')

    # 급증 경보 카드
    cards = ""
    for x in spikes:
        r = x["rep"]
        daily = daily_counts(x["posts"], td)
        cards += (f'<div class="alert"><div class="hd"><span class="ch">{e(x["channel"])}</span>{badge(x["issue"])}<span class="chip spike">급증 {e(x["label"])}</span></div>'
                  f'<div class="nums"><div class="big">{x["today"]}<small>건 오늘</small></div>'
                  f'<div class="vs">평소 하루<br>{x["base_avg"]}건</div>{sparkline(daily, True, ISSUE_COLOR[x["issue"]], 150, 40)}</div>'
                  f'<div class="subt">대표 글 <span style="font-weight:400;color:var(--sub)">· 오늘 글 중 확신도가 가장 높은 글</span></div>'
                  f'<blockquote>{body_html(r)}</blockquote>'
                  f'<div class="row">{badge(r["issue"])} {conf_html(r["confidence"])} {evidence_html(r["evidence"])}'
                  f' <span class="chip">{e(r["id"])} · {e(r["time"].replace("T", " "))}</span></div>'
                  f'{timeline_html(spreads.get((x["channel"], x["issue"]))) if spreads_fn else ""}</div>')
    cards = cards or '<div class="card empty">급증 칸 없음</div>'

    sections = [("sum", "요약"), ("heat", "급증 표"), ("alerts", "급증 경보")]
    html_ = (f'{extra_top}<section id="sum"><div class="kpis">{kpis}</div></section>'
             f'<section id="heat" class="card"><h2>채널 × 이슈 오늘 건수</h2>'
             f'<p class="hint">평소 7일 하루 평균과 비교한 증가율 · 칸을 누르면 그 칸에 분류된 글 목록{", 급증 칸은 확산 순서도" if spreads_fn else ""} 보기</p>'
             f'<table class="heat"><tr><th class="ch">채널</th>{head}</tr>{body}</table>{legend}'
             f'<div class="tools"><button onclick="showAll(true)">모든 칸 펼치기</button><button onclick="showAll(false)">모두 접기</button></div>{panels}</section>'
             f'<section id="alerts"><h2>급증 경보 <span class="count">{len(spikes)}칸</span></h2>'
             f'<p class="hint">급증 칸마다 대표 글과 분류 근거{", 확산 순서" if spreads_fn else ""}</p><div class="alerts">{cards}</div></section>')

    if img_rows:
        sections.append(("imgs", "이미지 글"))
        items = "".join(
            f'<div class="gitem"><img data-img="{e(r["image"])}" alt="{e(r["image"])}"><div class="b">'
            f'<div class="row">{badge(final_issue(r, threshold))}{conf_html(r.get("confidence"))}</div>'
            f'<div style="color:var(--sub);margin-top:6px">{e(r["id"])} · {e(r["channel"])} · {e(r["time"][5:].replace("T", " "))}</div>'
            f'{flags(r)}<details class="desc"><summary>VLM 설명 글 보기</summary><div>{e(r.get("image_desc") or "")}</div></details></div></div>'
            for r in img_rows)
        html_ += (f'<section id="imgs" class="card"><h2>이미지 글 <span class="count">{len(img_rows)}건</span></h2>'
                  f'<p class="hint">이미지를 VLM이 설명 글로 바꾼 뒤 텍스트 글과 같은 흐름(검색 → 분류 → 가드)으로 분류 · 대기실이 아니면 급증 표 건수에 포함 · 누르면 크게 보기</p>'
                  f'<div class="gallery">{items}</div></section>')

    if threshold is not None:
        sections.append(("wait", "대기실"))
        html_ += (f'<section id="wait" class="card"><details class="fold"><summary><h2>대기실 <span class="count">{c["waitroom"]}건</span></h2></summary>'
                  f'<p class="hint">어느 이슈에도 맞지 않거나 확신도 {threshold} 미만인 글 · 급증 표 집계에서 뺌</p>'
                  f'{post_table(agg["waitroom"], td, editable, threshold)}</details></section>')
    if sus:
        sections.append(("sus", "지시문 의심"))
        html_ += (f'<section id="sus" class="card"><h2>⚠ 지시문 의심 글 <span class="count">{len(sus)}건</span></h2>'
                  f'<p class="hint">글(또는 이미지 속 글자)에 분류기에 내리는 지시로 보이는 문장이 있음 · 지시는 따르지 않고 내용대로 분류</p>'
                  f'{post_table(sus, td, editable, threshold, show_issue=True)}</section>')
    return html_, {"sections": sections, "today": td, "images": sorted({r["image"] for r in img_rows})}


def page(title: str, stage: str, subtitle: str, meta: list[str], content: str, sections: list[tuple[str, str]],
         images: dict[str, bytes] | None = None, image_names: list[str] = (), form: str = "", extra_script: str = "") -> str:
    imgs = {n: img_data(n, images or {}) for n in image_names}
    img_js = f"<script>window.IMGS={json.dumps(imgs)};</script>" if imgs else ""
    toc = "".join(f'<a href="#{a}">{e(b)}</a>' for a, b in (([("form", "분석하기")] if form else []) + sections))
    meta_html = "".join(f"<span>{e(m)}</span>" for m in meta if m)
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{e(title)}</title><style>{CSS}</style></head><body>'
            f'<header class="top"><div class="wrap"><h1>🛡 텔레그램 위협 조기 경보 <span class="stage">{e(stage)}</span></h1>'
            f'<div class="sub">{e(subtitle)}</div><div class="meta">{meta_html}</div></div></header>'
            f'<nav class="toc"><div class="wrap">{toc}</div></nav><main class="wrap">'
            f'{form}{content}</main><footer>합성 데이터 시연 · 이슈 4개(기관 사칭, 스미싱 링크, 개인정보 판매, 내부 정보 유출) · '
            f'급증 기준 +100% 이상이고 오늘 5건 이상</footer>{img_js}{SCRIPT}{extra_script}</body></html>')


def upload_form(date_value: str, with_model: str | None = None, models: list[str] = ("기본", "맞춤 학습")) -> str:
    model = ""
    if with_model is not None:
        opts = "".join(f'<option{" selected" if m == with_model else ""}>{e(m)}</option>' for m in models)
        model = f'<label>모델<select name="model">{opts}</select></label>'
    return (f'<section id="form" class="card"><h2>파일 분석하기</h2>'
            f'<p class="hint">글 파일(JSONL 한 줄에 글 1건: id, channel, time, text · 이미지 글은 "image": "파일 이름")을 올리고 기준 날짜를 고르세요'
            f'{" · 같은 파일을 두 모델로 차례로 분석하면 달라진 글 목록이 나옵니다" if with_model is not None else ""}</p>'
            f'<form class="up" method="post" action="/analyze" enctype="multipart/form-data" '
            f'onsubmit="document.getElementById(\'busy\').style.display=\'inline-flex\'">'
            f'<label>글 파일 (JSONL)<input type="file" name="file" accept=".jsonl,.json,.txt" required></label>'
            f'<label>기준 날짜<input type="date" name="date" value="{e(date_value)}"></label>'
            f'<label>이미지 파일 (선택, 여러 장)<input type="file" name="images" accept="image/*" multiple></label>{model}'
            f'<div style="display:flex;align-items:center;gap:12px"><button class="btn" type="submit">분석</button>'
            f'<span id="busy"><i></i>분석 중… 글 250건 기준 1~2분</span></div></form></section>')
