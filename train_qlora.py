"""QLoRA SFT + 손실 마스킹 (X2, X3, D8).

- 기본 모델: Qwen/Qwen3.5-4B (서빙 중인 Q4_K_M GGUF의 원본), 4비트 NF4로 올리고 LoRA만 학습
- LoRA 대상: 언어 모델의 attention(q/k/v/o)과 MLP(gate/up/down). 비전 인코더는 건드리지 않음
- 입력: data/train_sft.jsonl (추론과 같은 프롬프트). 프롬프트 토큰은 라벨 -100, 정답 JSON + <|im_end|>만 손실
- 출력: /root/models/qlora_adapter (어댑터), results/train_loss.json (손실 기록)
학습 중에는 llama-server를 내린다 (PLAN D8).

사용: python train_qlora.py [--epochs 2]                                   # v1 (300건)
      python train_qlora.py --data data/train_v2_sft.jsonl --bsz 4 --accum 4 \
             --out /root/models/qlora_adapter_v2 --loss-file results/train_loss_v2.json    # v2 (1,080건)
"""
import argparse
import json
import math
import os
import random
import time
from pathlib import Path

os.environ["HF_HOME"] = "/root/hf"   # 셸의 HF_HOME(볼륨)이 아니라 이미 받아 둔 컨테이너 디스크 캐시를 씀
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training

BASE = Path(__file__).parent
MODEL_ID = "Qwen/Qwen3.5-4B"
OUT = Path("/root/models/qlora_adapter")
TARGET = r".*language_model.*\.(q_proj|k_proj|v_proj|o_proj|gate_proj|up_proj|down_proj)"


def build_examples(tok, path):
    rows = [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
    out = []
    for r in rows:
        prompt = tok.apply_chat_template(r["messages"], add_generation_prompt=True, tokenize=False, enable_thinking=False)
        p_ids = tok(prompt, add_special_tokens=False)["input_ids"]
        a_ids = tok(r["answer"] + "<|im_end|>", add_special_tokens=False)["input_ids"]
        out.append({"input_ids": p_ids + a_ids, "labels": [-100] * len(p_ids) + a_ids})   # 손실 마스킹
    return out, prompt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--accum", type=int, default=8)
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--bsz", type=int, default=1, help="한 번에 넣는 예시 수 (오른쪽 패딩). 실효 배치 = bsz × accum")
    ap.add_argument("--data", default="data/train_sft.jsonl")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--loss-file", default="results/train_loss.json")
    a = ap.parse_args()
    torch.manual_seed(0); random.seed(0)

    tok = AutoTokenizer.from_pretrained(MODEL_ID)
    data, last_prompt = build_examples(tok, BASE / a.data)
    print("예시 수", len(data), "평균 토큰", sum(len(d["input_ids"]) for d in data) // len(data),
          "답 토큰", sum(sum(1 for x in d["labels"] if x != -100) for d in data) // len(data))
    print("프롬프트 끝부분:", repr(last_prompt[-80:]))

    bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.bfloat16,
                             bnb_4bit_use_double_quant=True)
    model = AutoModelForImageTextToText.from_pretrained(MODEL_ID, quantization_config=bnb, dtype=torch.bfloat16, device_map={"": 0},
                                                        use_kernels=False)   # 허브 fla 커널은 이 triton과 안 맞음 → torch 구현으로 학습
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True)
    model = get_peft_model(model, LoraConfig(r=a.r, lora_alpha=2 * a.r, lora_dropout=0.05, target_modules=TARGET, task_type="CAUSAL_LM"))
    model.print_trainable_parameters()

    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
    total_steps = math.ceil(len(data) * a.epochs / (a.accum * a.bsz))
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 5) * max(0.0, 1 - s / total_steps))
    log, step, t0 = [], 0, time.time()
    model.train()
    for ep in range(a.epochs):
        order = list(range(len(data))); random.shuffle(order)
        run = 0.0
        batches = [order[j:j + a.bsz] for j in range(0, len(order), a.bsz)]
        for i, bidx in enumerate(batches):
            L = max(len(data[k]["input_ids"]) for k in bidx)
            ids = torch.tensor([data[k]["input_ids"] + [pad] * (L - len(data[k]["input_ids"])) for k in bidx], device="cuda")
            labels = torch.tensor([data[k]["labels"] + [-100] * (L - len(data[k]["labels"])) for k in bidx], device="cuda")
            mask = torch.tensor([[1] * len(data[k]["input_ids"]) + [0] * (L - len(data[k]["input_ids"])) for k in bidx], device="cuda")
            loss = model(input_ids=ids, attention_mask=mask, labels=labels).loss / a.accum
            loss.backward()
            run += loss.item()
            if (i + 1) % a.accum == 0 or i == len(batches) - 1:
                torch.nn.utils.clip_grad_norm_(params, 1.0)
                opt.step(); sched.step(); opt.zero_grad()
                step += 1
                log.append({"step": step, "epoch": ep + 1, "loss": round(run, 4), "lr": sched.get_last_lr()[0], "sec": round(time.time() - t0, 1)})
                if step % 5 == 0 or step == 1:
                    print(log[-1], flush=True)
                run = 0.0
    model.save_pretrained(a.out)
    (BASE / a.loss_file).write_text(json.dumps({"args": vars(a), "log": log, "minutes": round((time.time() - t0) / 60, 1)},
                                                             ensure_ascii=False, indent=1), encoding="utf-8")
    print("saved", a.out, f"{(time.time() - t0) / 60:.1f}분")


if __name__ == "__main__":
    main()
