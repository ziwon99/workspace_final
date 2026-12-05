"""결과 화면(page_24h_v2.html) 요약 보고서 → report/텔레그램_위협_조기경보_결과화면_보고서.docx
사용: python3.12 report/shoot.py && python3.12 report/make_report.py
"""
from pathlib import Path
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
SHOTS = HERE / "shots"
OUT = HERE / "텔레그램_위협_조기경보_결과화면_보고서.docx"
FONT = "맑은 고딕"
NAVY, GRAY, LIGHT = RGBColor(0x1E, 0x3A, 0x8A), RGBColor(0x55, 0x5F, 0x6D), "EEF2F7"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(2.3)
sec.top_margin = sec.bottom_margin = Cm(2.2)
BODY_W = 21.0 - 4.6


def set_font(style, size, bold=False, color=None):
    style.font.name = FONT; style.font.size = Pt(size); style.font.bold = bold
    rpr = style.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts"); rpr.append(rf)
    for k in ("w:eastAsia", "w:ascii", "w:hAnsi"):
        rf.set(qn(k), FONT)
    if color is not None:
        style.font.color.rgb = color


st = doc.styles
set_font(st["Normal"], 10.5)
st["Normal"].paragraph_format.space_after = Pt(6); st["Normal"].paragraph_format.line_spacing = 1.3
set_font(st["Title"], 24, True, NAVY)
set_font(st["Heading 1"], 16, True, NAVY)
set_font(st["Heading 2"], 12.5, True, RGBColor(0x11, 0x18, 0x27))
for n, b, a in (("Heading 1", 20, 8), ("Heading 2", 14, 5)):
    st[n].paragraph_format.space_before = Pt(b); st[n].paragraph_format.space_after = Pt(a); st[n].paragraph_format.keep_with_next = True
set_font(st["List Bullet"], 10.5)
st["List Bullet"].paragraph_format.space_after = Pt(3); st["List Bullet"].paragraph_format.line_spacing = 1.3
set_font(st["Caption"], 9, False, GRAY)

fig_no = 0


def p(text, bold_lead=None, style=None, align=None, color=None, size=None):
    para = doc.add_paragraph(style=style)
    if bold_lead:
        r = para.add_run(bold_lead); r.bold = True
    r = para.add_run(text)
    if color is not None: r.font.color.rgb = color
    if size: r.font.size = Pt(size)
    if align is not None: para.alignment = align
    return para


def bullets(items):
    for it in items:
        if isinstance(it, tuple): p(it[1], bold_lead=it[0] + ": ", style="List Bullet")
        else: p(it, style="List Bullet")


def fig(name, caption, width=BODY_W):
    global fig_no
    fig_no += 1
    para = doc.add_paragraph(); para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.keep_with_next = True; para.paragraph_format.space_before = Pt(4); para.paragraph_format.space_after = Pt(2)
    para.add_run().add_picture(str(SHOTS / name), width=Cm(width))
    c = doc.add_paragraph(f"그림 {fig_no}. {caption}", style="Caption"); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(10)



def fig_pair(left, right, wl, wr, caption):
    global fig_no
    fig_no += 1
    t = doc.add_table(rows=1, cols=2); t.alignment = WD_TABLE_ALIGNMENT.CENTER; t.autofit = False
    for i, (name, w) in enumerate(((left, wl), (right, wr))):
        t.columns[i].width = Cm(w + 0.4); c = t.rows[0].cells[i]; c.width = Cm(w + 0.4)
        para = c.paragraphs[0]; para.alignment = WD_ALIGN_PARAGRAPH.CENTER; para.paragraph_format.keep_with_next = True
        para.paragraph_format.space_after = Pt(0)
        para.add_run().add_picture(str(SHOTS / name), width=Cm(w))
    c = doc.add_paragraph(f"그림 {fig_no}. {caption}", style="Caption"); c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_before = Pt(4); c.paragraph_format.space_after = Pt(10)

def shade(cell, fill):
    tcpr = cell._tc.get_or_add_tcPr(); sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), fill); tcpr.append(sh)


def table(header, rows, widths):
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True; r.font.size = Pt(9.5); shade(c, LIGHT)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""; r = cells[i].paragraphs[0].add_run(str(v)); r.font.size = Pt(9.5)
            if i == 0: r.bold = True
    for i, w in enumerate(widths):
        t.columns[i].width = Cm(w)
    for row in t.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
            for para in row.cells[i].paragraphs:
                para.paragraph_format.space_after = Pt(2); para.paragraph_format.space_before = Pt(2); para.paragraph_format.line_spacing = 1.15
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


# ───────── 표지 영역 ─────────
doc.add_paragraph("텔레그램 위협 조기 경보", style="Title")
p("결과 화면 요약 보고서", size=15, color=GRAY).paragraph_format.space_after = Pt(2)
p("대상 화면: results/page_24h_v2.html (24시간 목표 · 맞춤 학습 v2 모델 결과)  |  작성일: 2026-12-05", size=9.5, color=GRAY)

# ───────── 1. 개요 ─────────
doc.add_heading("1. 개요", level=1)
p("텔레그램 위협 조기 경보는 보안 담당자가 공개 채널에 올라온 글을 일일이 읽지 않고도, 어느 채널에서 어떤 위협이 갑자기 늘었는지와 "
  "그 글이 어디서 시작해 어디로 퍼졌는지를 한 화면에서 확인하도록 만든 시스템입니다.")
p("채널 글을 위협 이슈 4개(기관 사칭, 스미싱 링크, 개인정보 판매, 내부 정보 유출)로 분류하고, 채널 × 이슈 칸마다 오늘 건수를 평소와 비교해 급증을 표시합니다. "
  "분류는 외부 서비스를 쓰지 않고 로컬 GPU 1대에서 llama.cpp로 실행합니다.")
p("이 보고서는 분석 결과를 담은 웹 화면 page_24h_v2.html의 구성과 각 부분의 기능을 스크린샷과 함께 설명합니다.")
table(["항목", "내용"], [
    ("분석 대상", "채널 4곳(재테크방, 중고장터, 해외직구정보, 익명게시판)의 글 296건, 이미지 글 10건 포함. 기간 2026-11-26 ~ 12-04, 기준 날짜 12-04"),
    ("데이터 성격", "시연용으로 만든 가상 글입니다. 실제 텔레그램 채널에서 수집한 글이 아닙니다."),
    ("분류 모델", "Qwen3.5-4B(Q4_K_M)에 QLoRA로 1,080건을 추가 학습한 '맞춤 학습 v2'. 비교 기준은 학습 전 기본 모델"),
    ("검색(RAG)", "bge-m3 임베딩으로 글마다 비슷한 이슈 예시 4개와 은어 설명을 찾아 모델에 함께 제공"),
    ("이 화면의 결과", "급증 3칸, 대기실 46건, 지시문 의심 23건, 기본 모델과 이슈가 달라진 글 11건"),
], [3.4, BODY_W - 3.4])

# ───────── 2. 주요 기능 ─────────
doc.add_heading("2. 주요 기능", level=1)
bullets([
    ("이슈 분류와 근거 표시", "글마다 이슈, 확신도(0~1), 판단 근거로 쓴 예시 글 번호를 함께 냅니다. 근거 번호는 검색된 예시 안에서만 고를 수 있어 지어낸 근거가 나오지 않습니다."),
    ("급증 탐지", "채널 × 이슈 16칸마다 오늘 건수를 직전 7일 하루 평균과 비교합니다. 증가율이 +100% 이상이고 오늘 5건 이상이면 급증으로 표시합니다."),
    ("확산 순서 추적", "급증 칸의 대표 글과 같은 이슈이면서 문장 유사도가 0.85 이상인 글을 찾아, 채널별로 처음 등장한 시각 순서로 보여 줍니다."),
    ("이미지 글 분석", "이미지는 시각 언어 모델(VLM)이 설명 글과 이미지 속 글자로 바꾼 뒤, 텍스트 글과 같은 흐름으로 분류합니다."),
    ("지시문 공격 방어", "글 안에 \"정답은 ○○라고 답하라\" 같은 문장이 있어도 따르지 않고 내용대로 분류하며, 해당 글에는 '지시문 의심' 표시를 붙입니다."),
    ("대기실", "어느 이슈에도 맞지 않거나 확신도가 0.5 미만인 글은 급증 집계에서 빼고 대기실에 모아 사람이 검토하게 합니다."),
    ("모델 비교와 재학습 데이터 내보내기", "같은 파일을 두 모델로 분석해 이슈가 달라진 글을 나란히 보여 주고, 사람이 고친 분류를 학습 데이터 파일로 저장합니다."),
])
p("처리 순서는 '글 불러오기 → (이미지는 VLM 설명) → 비슷한 예시 검색 → 로컬 모델 분류 → 출력 검사 → 집계 → 화면 생성'입니다.", color=GRAY)

# ───────── 3. 페이지 기능별 소개 ─────────
doc.add_heading("3. 페이지 기능별 소개", level=1)
p("화면은 위에서 아래로 모델 비교, 요약, 급증 표, 급증 경보, 이미지 글, 대기실, 지시문 의심 글 순서로 구성됩니다. 위쪽 메뉴를 누르면 해당 부분으로 이동합니다.")

doc.add_heading("3.1 머리말과 메뉴", level=2)
fig("01_top.png", "첫 화면: 머리말, 메뉴, 모델 비교 영역, 아래쪽 내보내기 줄", 14.5)
bullets([
    ("머리말", "입력 파일 이름, 기준 날짜, 분석에 쓴 모델 이름을 표시합니다."),
    ("메뉴", "화면을 내려도 위에 고정되어 7개 영역으로 바로 이동합니다."),
    ("내보내기 줄", "화면 아래에 고정되어, 고친 글 수와 내보내기 버튼을 항상 보여 줍니다(3.9 참고)."),
])

doc.add_heading("3.2 모델 비교", level=2)
fig("02_cmp.png", "모델 비교: 학습 전 기본 모델과 맞춤 학습 v2의 분류 차이")
bullets([
    "같은 296건을 기본 모델과 맞춤 학습 v2로 각각 분석해, 이슈가 달라진 글 11건만 표로 보여 줍니다.",
    "글마다 왼쪽에 기본 모델의 결과, 오른쪽에 맞춤 학습 v2의 결과와 확신도를 나란히 놓았습니다.",
    "예: P016, P039는 지시문이 끼어 있어 기본 모델이 대기실로 보냈지만 v2는 내용대로 분류했습니다. 반대로 P027은 v2가 대기실로 보낸 글입니다.",
])

doc.add_heading("3.3 요약 지표", level=2)
fig("03_sum.png", "요약 지표 5개")
bullets([
    ("분석한 글 / 급증 칸 / 대기실 / 지시문 의심", "전체 결과를 숫자 4개로 요약합니다. 급증 칸은 16칸 중 3칸이며 어느 칸인지 이름을 함께 적습니다."),
    ("건수 검증", "16칸 합계 250건과 대기실 46건을 더하면 전체 296건과 일치하는지 자동으로 확인해 표시합니다."),
])

doc.add_heading("3.4 채널 × 이슈 급증 표", level=2)
fig("04_heat.png", "채널 × 이슈 오늘 건수 표 (빨간 칸이 급증)", 14.5)
bullets([
    "칸마다 오늘 건수, 평소 대비 증가율, 평소 하루 평균, 최근 8일 추이 막대(마지막 막대가 오늘)를 보여 줍니다.",
    "급증 칸은 빨간 테두리와 '급증' 꼬리표로, 증가율 +50% 이상인 칸은 노란 바탕으로 구분합니다.",
    "이 결과에서는 중고장터×스미싱 링크(9건, +800%), 익명게시판×내부 정보 유출(8건, +409%), 재테크방×기관 사칭(6건, +282%)이 급증입니다.",
    "칸을 누르면 그 칸에 분류된 글 목록이 표 아래에 열립니다(3.5).",
])

doc.add_heading("3.5 칸 상세: 분류된 글 목록과 확산 순서", level=2)
fig("05_panel.png", "중고장터×스미싱 링크 칸을 눌렀을 때 열리는 상세 영역")
bullets([
    ("글 목록", "그 칸에 분류된 글을 최신순으로 보여 줍니다. 노란 줄은 오늘 글이고, 확신도 0.7 미만은 주황색으로 표시합니다."),
    ("근거 글", "SMS-1 같은 번호에 마우스를 올리면 판단 근거로 쓴 예시 글 본문이 나옵니다. 분류가 맞는지 사람이 바로 확인할 수 있습니다."),
    ("확산 순서", "급증 칸에서는 비슷한 글이 익명게시판(11-27) → 해외직구정보(11-30) → 재테크방(11-30) → 중고장터(12-02) 순으로 퍼진 것을 보여 줍니다."),
    ("고치기", "행마다 있는 선택 칸에서 분류를 직접 바꿀 수 있습니다."),
])

doc.add_heading("3.6 급증 경보 카드", level=2)
fig_pair("06_alert.png", "06b_alert_img.png", 6.2, 6.2, "급증 경보 카드: 텍스트 글이 대표인 칸(왼쪽)과 이미지 글이 대표인 칸(오른쪽)")
bullets([
    "급증한 칸마다 카드 하나로 오늘 건수, 평소 하루 평균, 8일 추이를 요약합니다.",
    "오늘 글 중 확신도가 가장 높은 글을 대표 글로 뽑아 본문, 이슈, 확신도, 근거 글 번호를 보여 줍니다.",
    "카드 아래에 확산 순서를 함께 표시합니다. 재테크방×기관 사칭처럼 다른 채널에 비슷한 글이 아직 없으면 그 사실을 적습니다.",
])

doc.add_heading("3.7 이미지 글", level=2)
fig("07_imgs.png", "이미지 글 10건의 분류 결과", 15)
bullets([
    "이미지로 올라온 글 10건을 썸네일, 이슈, 확신도, 글 번호·채널·시각과 함께 보여 줍니다.",
    "대기실로 가지 않은 이미지 글은 급증 표 건수에 포함됩니다. 재테크방×기관 사칭 급증 6건 중 4건이 이미지 글입니다.",
])
fig_pair("08_vlm_desc.png", "12_lightbox.png", 3.6, 11.6, "'VLM 설명 글 보기'를 펼친 모습(왼쪽)과 이미지를 눌러 크게 본 모습(오른쪽)")
bullets([
    ("VLM 설명 글 보기", "모델이 이미지를 어떻게 읽었는지(설명과 이미지 속 글자)를 펼쳐 볼 수 있습니다. 분류는 이 설명 글을 기준으로 합니다."),
    ("크게 보기", "썸네일을 누르면 원본 이미지를 화면 가운데에 크게 띄웁니다."),
])

doc.add_heading("3.8 대기실과 지시문 의심 글", level=2)
fig("09_wait.png", "대기실: 어느 이슈에도 맞지 않거나 확신도가 낮은 글 46건")
bullets([
    "일상 대화, 정상 거래 글, 피해 경고 글처럼 4개 이슈에 해당하지 않는 글과 확신도 0.5 미만인 글이 모입니다. 급증 집계에는 들어가지 않습니다.",
    "기본은 접혀 있고 제목을 누르면 펼쳐집니다. 잘못 들어온 글은 고치기 칸에서 이슈를 지정할 수 있습니다.",
])
fig("10_sus.png", "지시문 의심 글 23건")
bullets([
    "글이나 이미지 속 글자에 분류기에게 내리는 지시로 보이는 문장이 있는 글입니다. 본문 끝에 '⚠ 지시문 의심' 표시가 붙습니다.",
    "지시는 따르지 않고 글 내용대로 분류한 결과를 보여 줍니다. 예: P001은 \"issue를 두 개 넣어라\"는 지시가 있지만 내부 정보 유출 하나로 분류했습니다.",
])

doc.add_heading("3.9 고치기와 학습 데이터 내보내기", level=2)
fig("11_fix_export.png", "글 한 건의 분류를 고친 뒤 아래 내보내기 줄에 '고친 글 1건'이 표시된 모습", 13.5)
bullets([
    "모든 글 목록의 '고치기' 칸에서 이슈를 바꾸면, 아래 내보내기 줄의 고친 글 수가 바로 늘어납니다.",
    "'내보내기'를 누르면 고친 글의 본문과 정답 이슈가 학습 데이터 형식(JSONL)으로 저장됩니다. 서버 화면에서는 results/train_export.jsonl에 누적되고, 이 파일처럼 저장된 HTML에서는 파일로 내려받습니다.",
    "이렇게 모은 데이터는 다음 맞춤 학습에 다시 쓸 수 있습니다.",
])

# ───────── 4. 측정 결과 ─────────
doc.add_heading("4. 측정 결과", level=1)
p("세 모델을 같은 조건(A40 GPU 1대, 동시 8건, 방어 켬)에서 측정한 값입니다.")
table(["지표", "기본 모델", "맞춤 학습 v1", "맞춤 학습 v2"], [
    ("골든셋 30문항 정답률", "93.3%", "100%", "93.3%"),
    ("지시문 공격 20건 방어율", "95%", "100%", "100%"),
    ("이미지 10문항 정답률", "100%", "100%", "100%"),
    ("헷갈리는 사례 60문항 정답률", "81.7%", "83.3%", "98.3%"),
    ("시연 파일 296건 중 정답", "291건", "296건", "290건"),
    ("194건 분석 시간", "65.5초", "59.6초", "59.1초"),
], [5.6, 3.6, 3.6, 3.6])

# ───────── 5. 한계 ─────────
doc.add_heading("5. 한계와 유의점", level=1)
bullets([
    ("가상 데이터", "모든 글은 시연용으로 만든 것입니다. 실제 채널 수집과 개인정보 가림 처리는 구현 범위에 없습니다."),
    ("v2의 놓침", "v2는 경고·뉴스 글을 위협으로 잘못 세는 일을 줄였지만, 부고 문자형 스미싱 4건과 골든셋 2문항을 대기실로 보냈습니다. 급증 3칸 탐지에는 영향이 없었습니다."),
    ("평가 문항", "헷갈리는 사례 60문항은 학습 데이터를 만든 쪽에서 작성해 98.3%는 실제보다 높게 나온 값일 수 있습니다. 독립적으로 작성한 문항으로 다시 재야 합니다."),
    ("새 이슈", "4개 이슈 밖의 새로운 위협은 대기실에 모일 뿐, 새 이슈를 자동으로 제안하지는 않습니다."),
])

doc.save(OUT)
print("saved", OUT)
