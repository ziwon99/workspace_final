"""LoRA 어댑터를 원본 가중치에 합쳐 GGUF로 바꿈 (X4).

save_pretrained 대신, 원본 safetensors의 같은 키에 ΔW = B·A·(alpha/r)를 직접 더해 저장한다.
→ 키 이름·구조가 원본과 같아 convert_hf_to_gguf.py가 그대로 읽고, 기존 mmproj(비전 인코더)도 그대로 쓸 수 있음.

사용: python merge_lora.py   → /root/models/qwen35-4b-custom (HF), /root/models/custom-Q4_K_M.gguf
      python merge_lora.py --adapter /root/models/qlora_adapter_v2 --name custom-v2   → /root/models/custom-v2-Q4_K_M.gguf
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

os.environ["HF_HOME"] = "/root/hf"   # 셸의 HF_HOME(볼륨)이 아니라 이미 받아 둔 컨테이너 디스크 캐시를 씀
import torch
from safetensors.torch import load_file, save_file
from huggingface_hub import snapshot_download

ADAPTER = Path("/root/models/qlora_adapter")
OUT = Path("/root/models/qwen35-4b-custom")
GGUF_F16 = Path("/root/models/custom-f16.gguf")
GGUF_Q = Path("/root/models/custom-Q4_K_M.gguf")
LLAMA = Path("/root/llama.cpp")


def main():
    import argparse
    global ADAPTER, OUT, GGUF_F16, GGUF_Q
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", default=str(ADAPTER)); ap.add_argument("--name", default="custom", help="v2면 custom-v2")
    a = ap.parse_args()
    ADAPTER = Path(a.adapter)
    OUT = Path(f"/root/models/qwen35-4b-{a.name}")
    GGUF_F16, GGUF_Q = Path(f"/root/models/{a.name}-f16.gguf"), Path(f"/root/models/{a.name}-Q4_K_M.gguf")
    src = Path(snapshot_download("Qwen/Qwen3.5-4B"))
    cfg = json.loads((ADAPTER / "adapter_config.json").read_text())
    scale = cfg["lora_alpha"] / cfg["r"]
    ad = load_file(ADAPTER / "adapter_model.safetensors")
    deltas = {}
    for k, A in ad.items():
        if ".lora_A." not in k:
            continue
        B = ad[k.replace(".lora_A.", ".lora_B.")]
        # base_model.model.model.language_model.layers.0.mlp.down_proj.lora_A.weight → model.language_model.layers.0.mlp.down_proj.weight
        name = re.sub(r"^base_model\.model\.", "", k).replace(".lora_A.weight", ".weight")
        deltas[name] = (B.float().cuda() @ A.float().cuda()) * scale
    print("LoRA 대상", len(deltas), "scale", scale)

    OUT.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if not f.name.endswith(".safetensors"):
            shutil.copy(f, OUT / f.name)   # config, tokenizer, chat_template, index
    hit = 0
    for shard in sorted(src.glob("*.safetensors")):
        t = load_file(shard)
        for name in list(t):
            if name in deltas:
                w = t[name]
                t[name] = (w.float().cuda() + deltas[name]).to(w.dtype).cpu()
                hit += 1
        save_file(t, OUT / shard.name, metadata={"format": "pt"})
    assert hit == len(deltas), f"키 불일치: 합친 {hit} / 어댑터 {len(deltas)}"
    print("합친 텐서", hit)

    subprocess.run(["python3.12", str(LLAMA / "convert_hf_to_gguf.py"), str(OUT), "--outtype", "f16", "--outfile", str(GGUF_F16)], check=True)
    subprocess.run([str(LLAMA / "build/bin/llama-quantize"), str(GGUF_F16), str(GGUF_Q), "Q4_K_M"], check=True)
    GGUF_F16.unlink()
    print("saved", GGUF_Q)


if __name__ == "__main__":
    main()
