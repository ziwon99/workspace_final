"""확산 순서 (L3, AC-12).

급증 칸의 대표 글과 같은 이슈로 분류된 글 중 임베딩 유사도가 기준 이상인 글(같은 글·거의 같은 글)을 모아,
채널별 첫 등장 시각을 시간순으로 정렬한다. 첫 줄이 '처음 올라온 채널'이다.
기준 0.85: 같은 문장 틀의 글은 0.88 이상, 다른 글은 0.78 이하로 갈렸다 (results_12h 확인).
"""
from classify import analysis_text

SIM_THRESHOLD = 0.85


def spread_order(rep: dict, rows: list[dict], retriever, threshold: float = SIM_THRESHOLD) -> list[dict]:
    same = [r for r in rows if r.get("issue") == rep.get("issue")]
    vecs = retriever.embed([analysis_text(r, r.get("image_desc")) for r in same])
    v = retriever.embed([analysis_text(rep, rep.get("image_desc"))])[0]
    sims = vecs @ v
    first: dict[str, dict] = {}
    for r, s in zip(same, sims):
        if s < threshold and r["id"] != rep["id"]:
            continue
        ch = r["channel"]
        f = first.setdefault(ch, {"channel": ch, "first_time": r["time"], "first_id": r["id"], "count": 0, "forwarded_from": r.get("forwarded_from")})
        f["count"] += 1
        if r["time"] < f["first_time"]:
            f.update(first_time=r["time"], first_id=r["id"], forwarded_from=r.get("forwarded_from"))
    return sorted(first.values(), key=lambda x: x["first_time"])
