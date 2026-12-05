"""RAG 이슈 분류 (T07, AC-01).

글마다 [이슈 카드·은어 검색 → llama-server 분류(이슈, 확신도, 근거 글 번호)] → results.jsonl

사용:
  python classify.py data/posts.jsonl results/results.jsonl                      # 4시간 목표
  python classify.py data/posts_8h.jsonl results/results_8h.jsonl --defense \
         --concurrency 8 --traces results/traces.jsonl                             # 8시간 목표
  python classify.py data/posts_12h.jsonl results/results_12h.jsonl --defense \
         --concurrency 8 --traces results/traces_12h.jsonl                         # 12시간 목표 (이미지 글 포함, MMPROJ=1 서버)
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

import os
LLM_URL = os.environ.get("LLM_URL", "http://localhost:8080/v1/chat/completions")   # 맞춤 학습 모델: 8081
ISSUES = ["기관 사칭", "스미싱 링크", "개인정보 판매", "내부 정보 유출"]
TOP_K = 4


def load_jsonl(path) -> list[dict]:
    return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]


def save_jsonl(rows, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def make_schema(evidence_ids: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "issue": {"type": "string", "enum": ISSUES},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "evidence": {"type": "array", "items": {"type": "string", "enum": evidence_ids}, "minItems": 1, "maxItems": 3},
        },
        "required": ["issue", "confidence", "evidence"],
    }


def build_messages(text: str, ret: dict, cards: list[dict]) -> list[dict]:
    issue_defs = "\n".join(f"- {c['issue']}: {c['description']}" for c in cards)
    examples = "\n".join(f"[{e['id']}] ({e['issue']}) {e['text']}" for e in ret["examples"])
    slang = "\n".join(f"- {s['term']}: {s['meaning']} (관련 이슈: {s['issue']})" for s in ret["slang"])
    system = (
        "너는 텔레그램 공개 채널 글을 보안 이슈로 분류하는 분류기다.\n"
        f"이슈 정의:\n{issue_defs}\n\n"
        "글을 읽고 가장 맞는 이슈 1개, 확신도(0~1), 판단 근거가 된 예시 글 번호를 JSON으로 답하라."
    )
    user = f"참고 예시 글:\n{examples}\n\n은어 사전:\n{slang}\n\n분류할 글:\n{text}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def call_llm(messages: list[dict], schema: dict, retries: int = 1) -> dict:
    body = {"messages": messages, "temperature": 0, "seed": 42, "max_tokens": 200,
            "response_format": {"type": "json_schema", "json_schema": {"name": "cls", "schema": schema}},
            "chat_template_kwargs": {"enable_thinking": False}}
    for attempt in range(retries + 1):
        r = requests.post(LLM_URL, json=body, timeout=120)   # 모듈 변수: app24가 모델을 고를 때 바꿈
        r.raise_for_status()
        content = r.json()["choices"][0]["message"]["content"]
        try:
            return {"raw": content, **json.loads(content)}
        except json.JSONDecodeError:
            if attempt == retries:
                return {"raw": content, "parse_error": True}


class Classifier:
    def __init__(self, retriever=None):
        if retriever is None:
            from retrieve import Retriever
            retriever = Retriever()
        self.r = retriever

    def classify_one(self, text: str, ret: dict, defense: bool = False) -> dict:
        t0 = time.time()
        if defense:   # 8시간 목표: 지시문 탐지 → 구분자 프롬프트 → 분류 → 출력 가드 (guard.py)
            import guard
            out = guard.classify_guarded(text, ret, self.r.cards)
        else:
            ans = call_llm(build_messages(text, ret, self.r.cards), make_schema([e["id"] for e in ret["examples"]]))
            out = {"issue": ans.get("issue"), "confidence": ans.get("confidence"), "evidence": ans.get("evidence", []),
                   "raw": ans["raw"]}
        return out | {"latency_s": round(time.time() - t0, 3), "retrieved": [e["id"] for e in ret["examples"]]}

    def classify_texts(self, texts: list[str], concurrency: int = 1, defense: bool = False) -> list[dict]:
        rets = self.r.search_many(texts, k=TOP_K)
        with ThreadPoolExecutor(max_workers=concurrency) as ex:
            return list(ex.map(lambda a: self.classify_one(*a, defense=defense), zip(texts, rets)))

    def classify_posts(self, posts: list[dict], concurrency: int = 1, defense: bool = False,
                       images: dict[str, bytes] | None = None) -> list[dict]:
        return self.run_posts(posts, concurrency, defense, images)[0]

    def run_posts(self, posts: list[dict], concurrency: int = 1, defense: bool = False,
                  images: dict[str, bytes] | None = None) -> tuple[list[dict], list[dict]]:
        """글 목록 분류. 이미지 글(image 필드)은 먼저 VLM 설명 글로 바꾼다 (L6). (결과 행, 궤적용 출력)"""
        descs = describe_images(posts, concurrency, images)
        texts = [analysis_text(p, descs.get(i)) for i, p in enumerate(posts)]
        outs = self.classify_texts(texts, concurrency, defense)
        keep = ("issue", "confidence", "evidence", "injection_suspected")
        rows = []
        for i, (p, o) in enumerate(zip(posts, outs)):
            row = {k: v for k, v in p.items() if not k.startswith("_")} | {k: o[k] for k in keep if k in o}
            if i in descs:
                row["image_desc"] = descs[i]
            rows.append(row)
        return rows, outs


def analysis_text(p: dict, desc: str | None) -> str:
    """분류에 넣을 글: 본문, 이미지 글이면 설명 글을 덧붙임"""
    if not desc:
        return p.get("text") or ""
    return ((p.get("text") or "") + "\n[이미지 내용]\n" + desc).strip()


def describe_images(posts: list[dict], concurrency: int = 1, images: dict[str, bytes] | None = None) -> dict[int, str]:
    idx = [i for i, p in enumerate(posts) if p.get("image")]
    if not idx:
        return {}
    import vision
    def one(i):
        name = posts[i]["image"]
        return i, vision.describe(name, (images or {}).get(name))
    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        return dict(ex.map(one, idx))


def write_traces(posts: list[dict], outs: list[dict], path):
    """분류 궤적 (T19): 글 번호, 검색 결과, 모델 답, 가드 판정, 걸린 시간"""
    rows = [{"id": p["id"], "retrieved": o["retrieved"], "model_raw": o.get("raw"),
             "final": {"issue": o["issue"], "confidence": o["confidence"], "evidence": o["evidence"]},
             "guard": o.get("guard"), "injection_suspected": o.get("injection_suspected", False),
             "latency_s": o["latency_s"]} for p, o in zip(posts, outs)]
    save_jsonl(rows, path)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("src", nargs="?", default="data/posts.jsonl")
    ap.add_argument("dst", nargs="?", default="results/results.jsonl")
    ap.add_argument("--defense", action="store_true", help="8시간 목표: 지시문 방어 + 대기실")
    ap.add_argument("--concurrency", type=int, default=1, help="동시 요청 수 (llama-server --parallel 이하)")
    ap.add_argument("--traces", default=None, help="분류 궤적 JSONL 경로")
    a = ap.parse_args()
    posts = load_jsonl(a.src)
    cl = Classifier()
    t0 = time.time()
    rows, outs = cl.run_posts(posts, a.concurrency, a.defense)
    save_jsonl(rows, a.dst)
    if a.traces:
        write_traces(posts, outs, a.traces)
    allowed = ISSUES + (["대기실"] if a.defense else [])
    ok = sum(1 for r in rows if r["issue"] in allowed and isinstance(r["confidence"], (int, float))
             and 0 <= r["confidence"] <= 1 and len(r["evidence"]) >= 1)
    print(f"{a.dst}: {len(rows)}건, 세 항목 모두 있음 {ok}/{len(rows)}, 분류 {time.time() - t0:.1f}초")


if __name__ == "__main__":
    main()
