"""이슈 카드 예시 글·은어 사전 dense 검색 (T06, D4).

색인 대상이 예시 글 12개, 은어 20개뿐이라 벡터 DB 없이 메모리 안 코사인 유사도로 찾는다.
"""
import json
import os
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HOME", "/root/hf")
DATA = Path(__file__).parent / "data"
EMB_MODEL = "BAAI/bge-m3"


class Retriever:
    def __init__(self, cards_path=DATA / "issue_cards.json", slang_path=DATA / "slang.json", device=None):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(EMB_MODEL, device=device)
        self.cards = json.loads(Path(cards_path).read_text(encoding="utf-8"))
        self.slang = json.loads(Path(slang_path).read_text(encoding="utf-8"))
        self.examples = [{"id": e["id"], "issue": c["issue"], "text": e["text"]} for c in self.cards for e in c["examples"]]
        self.ex_vecs = self.embed([e["text"] for e in self.examples])
        self.slang_vecs = self.embed([f"{s['term']}: {s['meaning']}" for s in self.slang])

    def embed(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(texts, normalize_embeddings=True, batch_size=64, convert_to_numpy=True)

    def search(self, text: str | None = None, k: int = 4, k_slang: int = 3, vec: np.ndarray | None = None) -> dict:
        """글 1건에 비슷한 예시 글 top-k와 은어 top-k_slang. 은어는 글에 그대로 들어 있으면 우선 넣는다."""
        if vec is None:
            vec = self.embed([text])[0]
        ex_sim = self.ex_vecs @ vec
        ex_idx = np.argsort(-ex_sim)[:k]
        examples = [{**self.examples[i], "score": round(float(ex_sim[i]), 4)} for i in ex_idx]
        sl_sim = self.slang_vecs @ vec
        hits = [i for i, s in enumerate(self.slang) if text and s["term"].lower() in text.lower()]
        for i in np.argsort(-sl_sim):
            if len(hits) >= k_slang:
                break
            if int(i) not in hits:
                hits.append(int(i))
        slang = [{**self.slang[i], "score": round(float(sl_sim[i]), 4)} for i in hits]
        return {"examples": examples, "slang": slang}

    def search_many(self, texts: list[str], **kw) -> list[dict]:
        vecs = self.embed(texts)
        return [self.search(t, vec=v, **kw) for t, v in zip(texts, vecs)]


if __name__ == "__main__":
    r = Retriever()
    q = "금융감독원 조사관입니다. 고객님 계좌가 사기 사건에 연루되어 확인 전화 드렸습니다."
    res = r.search(q)
    for e in res["examples"]:
        print(e["score"], e["id"], e["issue"], e["text"][:40])
    print([s["term"] for s in res["slang"]])
