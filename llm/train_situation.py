"""LoRA fine-tune Qwen3-0.6B on the Jetson GPU: command data + situation data.

Same recipe as llm/finetune_situation.ipynb (LoRA r16, loss on the answer only),
but bf16 on the Orin GPU. Writes a merged HF model to OUT_DIR; convert it to GGUF with
llama.cpp's convert_hf_to_gguf.py afterwards.

    PYTHONPATH=~/jihun/pylibs python llm/train_situation.py
"""

import json
import random
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, get_cosine_schedule_with_warmup
from peft import LoraConfig, get_peft_model

DATA = Path(__file__).resolve().parent / "dataset"
MODEL_ID = "Qwen/Qwen3-0.6B"
OUT_DIR = sys.argv[1] if len(sys.argv) > 1 else "qwen3-safety-situation"
EPOCHS, BATCH, ACCUM, LR = 2, 1, 16, 2e-4


def load(name):
    return [json.loads(l) for l in open(DATA / name, encoding="utf-8") if l.strip()]


rows = load("train_stage2.jsonl") + load("situation_train.jsonl")
tok = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, torch_dtype=torch.bfloat16).to("cuda")


def encode(row):
    kw = dict(tools=row["tools"], enable_thinking=False)  # thinking off, like the Jetson server
    full = tok.apply_chat_template(row["messages"], tokenize=False, **kw)
    for gen in (True, False):
        prefix = tok.apply_chat_template(row["messages"][:-1], tokenize=False,
                                         add_generation_prompt=gen, **kw)
        if full.startswith(prefix):
            break
    else:
        raise ValueError("cannot split prompt and answer")
    p = tok(prefix, add_special_tokens=False)["input_ids"]
    t = tok(full[len(prefix):], add_special_tokens=False)["input_ids"]
    return p + t, [-100] * len(p) + t  # loss on the answer only


data = [encode(r) for r in rows]
print(len(data), "rows, longest", max(len(x) for x, _ in data), "tokens", flush=True)

model.gradient_checkpointing_enable()
model.enable_input_require_grads()
model = get_peft_model(model, LoraConfig(
    r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]))
trainable = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(trainable, lr=LR, weight_decay=0.0)
steps = EPOCHS * len(data) // (BATCH * ACCUM)
sched = get_cosine_schedule_with_warmup(opt, int(steps * 0.05), steps)

random.seed(0)
model.train()
step, t0 = 0, time.time()
for epoch in range(EPOCHS):
    order = list(range(len(data)))
    random.shuffle(order)
    for k, i in enumerate(order):  # BATCH = 1: no padding needed
        ids = torch.tensor([data[i][0]], device="cuda")
        lab = torch.tensor([data[i][1]], device="cuda")
        # The answer is at the end, so only those positions need vocab logits: full-length
        # logits (up to 974 x 152k) run the 8 GB Jetson out of memory.
        keep = int((lab != -100).sum()) + 1
        logits = model(input_ids=ids, logits_to_keep=keep).logits[:, :-1].float()
        loss = torch.nn.functional.cross_entropy(
            logits.reshape(-1, logits.size(-1)), lab[:, -keep + 1:].reshape(-1)) / ACCUM
        loss.backward()
        if (k + 1) % ACCUM == 0:
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            step += 1
            if step % 5 == 0:
                print(f"epoch {epoch + 1} step {step}/{steps} loss {loss.item() * ACCUM:.4f} "
                      f"({time.time() - t0:.0f}s)", flush=True)

model = model.merge_and_unload()
model.save_pretrained(OUT_DIR)
tok.save_pretrained(OUT_DIR)
print("saved", OUT_DIR, f"({time.time() - t0:.0f}s)", flush=True)
