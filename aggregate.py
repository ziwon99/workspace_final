"""채널 × 이슈 집계와 급증 판정 (T08, T15, AC-02·03·04·07·08).

- 오늘: 기준 날짜(기본은 결과 파일의 가장 늦은 날짜)
- 평소: 오늘 전 7일의 하루 평균
- 급증: 증가율 +100% 이상이고 오늘 5건 이상. 평소 평균이 0이면 오늘 5건 이상일 때 '신규' 급증, 아니면 '평소 수준'
- 대기실(8시간 목표): 이슈가 '대기실'이거나 확신도가 기준(0.5) 미만인 글. 16칸 집계에서 뺀다
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

CHANNELS = ["재테크방", "중고장터", "해외직구정보", "익명게시판"]
ISSUES = ["기관 사칭", "스미싱 링크", "개인정보 판매", "내부 정보 유출"]
SPIKE_GROWTH = 100.0
SPIKE_MIN_TODAY = 5
WAITROOM_THRESHOLD = 0.5


def is_waitroom(r: dict, threshold: float | None) -> bool:
    if r.get("issue") not in ISSUES:
        return True
    return threshold is not None and (r.get("confidence") or 0) < threshold


def aggregate(rows: list[dict], today: str | None = None, threshold: float | None = WAITROOM_THRESHOLD) -> dict:
    today_d = date.fromisoformat(today) if today else max(date.fromisoformat(r["time"][:10]) for r in rows)
    base_days = {str(today_d - timedelta(days=i)) for i in range(1, 8)}
    channels = CHANNELS + sorted({r["channel"] for r in rows} - set(CHANNELS))
    waitroom = [r for r in rows if is_waitroom(r, threshold)]
    classified = [r for r in rows if not is_waitroom(r, threshold)]

    cells = {}
    for ch in channels:
        for iss in ISSUES:
            mine = [r for r in classified if r["channel"] == ch and r["issue"] == iss]
            today_posts = [r for r in mine if r["time"][:10] == str(today_d)]
            base_n = sum(1 for r in mine if r["time"][:10] in base_days)
            avg = base_n / 7
            n = len(today_posts)
            if avg > 0:
                growth = (n - avg) / avg * 100
                spike = growth >= SPIKE_GROWTH and n >= SPIKE_MIN_TODAY
                label = f"{growth:+.0f}%"
            else:
                growth = None
                spike = n >= SPIKE_MIN_TODAY
                label = "신규" if spike else "평소 수준"
            rep = None
            if spike:   # 대표 글: 오늘 글 중 확신도가 가장 높은 글, 같으면 먼저 올라온 글
                rep = sorted(today_posts, key=lambda r: (-(r.get("confidence") or 0), r["time"]))[0]
            cells[(ch, iss)] = {"channel": ch, "issue": iss, "today": n, "base_avg": round(avg, 2),
                                "growth": None if growth is None else round(growth, 1), "label": label,
                                "spike": spike, "rep": rep, "all_count": len(mine),
                                # 칸에 들어간 글 전체(평소 7일 + 오늘, 그 밖의 날짜 포함). 최근 글이 위
                                "posts": sorted(mine, key=lambda r: r["time"], reverse=True)}
    total_cells = sum(c["all_count"] for c in cells.values())
    return {"today": str(today_d), "channels": channels, "issues": ISSUES, "cells": cells,
            "waitroom": sorted(waitroom, key=lambda r: r["time"]),
            "counts": {"total": len(rows), "cells_sum": total_cells, "waitroom": len(waitroom),
                       "check_ok": total_cells + len(waitroom) == len(rows)},
            "threshold": threshold}


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "results/results.jsonl"
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    agg = aggregate(rows)
    print("기준 날짜", agg["today"], agg["counts"])
    for c in agg["cells"].values():
        mark = "★급증" if c["spike"] else ""
        print(f"{c['channel']:<8} {c['issue']:<10} 오늘 {c['today']:>2} 평소 {c['base_avg']:>4} {c['label']:>8} {mark}")
