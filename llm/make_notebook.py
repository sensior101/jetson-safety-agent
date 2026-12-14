"""Build llm/finetune_situation.ipynb (Colab) from the cells below.

Based on the course notebook (Lab.3 Part E, Finetune_Colab.ipynb): same LoRA setup,
loss masking and GGUF export, changed to read our jsonl rows (tools and system
prompt come from each row) and to score multi-call answers.

    python llm/make_notebook.py
"""

import json
from pathlib import Path

CELLS = [
    ("markdown", """# Qwen3 0.6B LoRA 파인튜닝: 상황 판단 데이터 추가

기존 데이터(`train_stage2.jsonl`, 명령 → 함수 360건)에 상황 판단 데이터(`situation_train.jsonl`,
카메라·센서 값 → 함수 1320건, 자주 틀린 근접·어두움·정상 상황 보강)를 더해 다시 학습한다. 강좌 Lab.3 Part E 노트북의 학습 방식(LoRA rank 16,
정답 부분만 loss, GGUF Q8_0 변환)을 그대로 따른다.

**런타임**: `런타임 → 런타임 유형 변경 → T4 GPU`

**순서**: ① 준비·파일 업로드 → ② 학습 전 정확도 → ③ 학습 → ④ 학습 후 정확도·저장 → ⑤ GGUF 변환 → ⑥ 다운로드"""),
    ("markdown", """## ① 준비

아래 셀을 실행하고 파일 4개를 업로드한다.
- `train_stage2.jsonl`, `test_final.jsonl`, `test_multi_stage2.jsonl`: 기존 데이터 (Jetson `~/hyungkyu/evaluation/`)
- `situation_train.jsonl`, `situation_test.jsonl`: 저장소 `llm/dataset/`"""),
    ("code", """!pip install -q -U "transformers>=4.57" accelerate sentencepiece peft
import json, os, re, time, random, shutil
from collections import Counter
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, get_cosine_schedule_with_warmup

NEEDED = ["train_stage2.jsonl", "situation_train.jsonl", "test_final.jsonl",
          "test_multi_stage2.jsonl", "situation_test.jsonl"]
missing = [f for f in NEEDED if not os.path.exists(f)]
if missing:
    from google.colab import files
    print("업로드할 파일:", missing)
    files.upload()

def load(name):
    return [json.loads(l) for l in open(name, encoding="utf-8") if l.strip()]

train_rows = load("train_stage2.jsonl") + load("situation_train.jsonl")
tests = {name: load(name) for name in ["situation_test.jsonl", "test_final.jsonl", "test_multi_stage2.jsonl"]}
print(len(train_rows), "학습 /", {k: len(v) for k, v in tests.items()})

MODEL_ID, OUT_DIR = "Qwen/Qwen3-0.6B", "qwen3-safety-situation"
device = "cuda"
use_bf16 = torch.cuda.is_bf16_supported()     # T4는 False → fp32
print(torch.cuda.get_device_name(0), "| bf16:", use_bf16)
tok = AutoTokenizer.from_pretrained(MODEL_ID)
model = AutoModelForCausalLM.from_pretrained(MODEL_ID, torch_dtype=torch.float32).to(device)

def template_kw(row):
    # tools come from the row; thinking is off like the Jetson server
    return dict(tools=row["tools"], enable_thinking=False)"""),
    ("markdown", """## ② 학습 전 정확도

Jetson의 `evaluate_jetson.py`와 같은 기준: 예측한 함수 호출 묶음(이름+인자)이 정답 묶음과 완전히 같아야 정답."""),
    ("code", """QWEN_RE = re.compile(r"<tool_call>\\s*(\\{.*?\\})\\s*</tool_call>", re.S)

def parse_calls(text):
    calls = []
    for m in QWEN_RE.finditer(text):
        try:
            d = json.loads(m.group(1))
            calls.append({"name": d["name"], "arguments": d.get("arguments") or {}})
        except (ValueError, KeyError):
            calls.append({"name": "INVALID", "arguments": {}})
    return calls

def norm(calls):
    return Counter(json.dumps(c, sort_keys=True, ensure_ascii=False) for c in calls)

def predict(row):
    ids = tok.apply_chat_template(row["messages"][:-1], add_generation_prompt=True, return_tensors="pt",
                                  return_dict=True, **template_kw(row)).to(device)
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16, enabled=use_bf16):
        out = model.generate(**ids, max_new_tokens=160, do_sample=False)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=False)

def evaluate(show=0):
    model.eval()
    scores = {}
    for name, rows in tests.items():
        ok, by_cat = 0, {}
        for row in rows:
            got = parse_calls(predict(row))
            exp = [c["function"] for c in row["messages"][-1]["tool_calls"]]
            good = norm(got) == norm(exp)
            ok += good
            h, t = by_cat.get(row["category"], (0, 0))
            by_cat[row["category"]] = (h + good, t + 1)
            if not good and show > 0:
                show -= 1
                print("X", row["category"], "| 정답", exp, "| 출력", got)
        scores[name] = ok / len(rows)
        print(f"{name}: {ok}/{len(rows)} = {ok / len(rows) * 100:.1f}%")
        if name == "situation_test.jsonl":
            for cat, (h, t) in sorted(by_cat.items()):
                print(f"   {cat:28s} {h}/{t}")
    return scores

before = evaluate(show=5)"""),
    ("markdown", """## ③ 학습

강좌 노트북과 같다: 마지막 assistant 출력(함수 호출)에만 loss, LoRA rank 16 (q/k/v/o/gate/up/down)."""),
    ("code", """def encode(row):
    messages, kw = row["messages"], template_kw(row)
    full = tok.apply_chat_template(messages, tokenize=False, **kw)
    for gen in (True, False):
        prefix = tok.apply_chat_template(messages[:-1], tokenize=False, add_generation_prompt=gen, **kw)
        if full.startswith(prefix):
            break
    else:
        raise ValueError("프롬프트와 정답을 나눌 수 없음")
    p = tok(prefix, add_special_tokens=False)["input_ids"]
    t = tok(full[len(prefix):], add_special_tokens=False)["input_ids"]
    return p + t, [-100] * len(p) + t

data = [encode(r) for r in train_rows]
print("최대 길이", max(len(x) for x, _ in data), "토큰")
print("정답 부분 예:", repr(tok.decode([t for t in data[-1][1] if t != -100])))

from peft import LoraConfig, get_peft_model
lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",
                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
model = get_peft_model(model, lora)
trainable = [p for p in model.parameters() if p.requires_grad]
print(f"학습 파라미터 {sum(p.numel() for p in trainable) / 1e6:.1f}M")

EPOCHS, BATCH, ACCUM, LR = 2, 1, 16, 2e-4   # T4에서 BATCH=2는 메모리 부족
model.gradient_checkpointing_enable(); model.enable_input_require_grads()
opt = torch.optim.AdamW(trainable, lr=LR, weight_decay=0.0)
steps = EPOCHS * len(data) // (BATCH * ACCUM)
sched = get_cosine_schedule_with_warmup(opt, int(steps * 0.05), steps)
pad_id = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id

def batches():
    order = list(range(len(data)))
    random.shuffle(order)
    for i in range(0, len(order), BATCH):
        chunk = [data[j] for j in order[i:i + BATCH]]
        n = max(len(x) for x, _ in chunk)
        ids = torch.tensor([x + [pad_id] * (n - len(x)) for x, _ in chunk])
        lab = torch.tensor([y + [-100] * (n - len(y)) for _, y in chunk])
        att = torch.tensor([[1] * len(x) + [0] * (n - len(x)) for x, _ in chunk])
        yield ids.to(device), att.to(device), lab.to(device)

random.seed(0)
model.train()
step, t0 = 0, time.time()
for epoch in range(EPOCHS):
    for k, (ids, att, lab) in enumerate(batches()):
        with torch.autocast("cuda", dtype=torch.bfloat16, enabled=use_bf16):
            loss = model(input_ids=ids, attention_mask=att, labels=lab).loss / ACCUM
        loss.backward()
        if (k + 1) % ACCUM == 0:
            torch.nn.utils.clip_grad_norm_(trainable, 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            step += 1
            if step % 5 == 0:
                print(f"epoch {epoch + 1} step {step}/{steps} loss {loss.item() * ACCUM:.4f} ({time.time() - t0:.0f}s)")"""),
    ("markdown", "## ④ 학습 후 정확도와 저장"),
    ("code", """after = evaluate(show=10)
for name in tests:
    print(f"{name}: 학습 전 {before[name] * 100:.1f}% → 학습 후 {after[name] * 100:.1f}%")
json.dump({"before": before, "after": after}, open("situation_scores.json", "w"), indent=2)

model = model.merge_and_unload()
model.save_pretrained(OUT_DIR)

# 토크나이저는 학습하지 않았으므로 원본 파일을 복사한다 (GGUF 변환기의 어휘 크기 검사 대비)
from huggingface_hub import hf_hub_download, list_repo_files
TOKENIZER_FILES = {"tokenizer.json", "tokenizer.model", "tokenizer_config.json", "special_tokens_map.json",
                   "added_tokens.json", "chat_template.jinja", "vocab.json", "merges.txt"}
for name in list_repo_files(MODEL_ID):
    if name in TOKENIZER_FILES:
        shutil.copy(hf_hub_download(MODEL_ID, name), os.path.join(OUT_DIR, name))
print(sorted(os.listdir(OUT_DIR)))"""),
    ("markdown", "## ⑤ GGUF 변환 (Q8_0, 약 610MB)"),
    ("code", """if not os.path.exists("llama.cpp"):
    !git clone -q --depth 1 https://github.com/ggml-org/llama.cpp.git
!pip install -q gguf sentencepiece protobuf
!python llama.cpp/convert_hf_to_gguf.py {OUT_DIR} --outfile {OUT_DIR}-Q8_0.gguf --outtype q8_0
!ls -lh *.gguf"""),
    ("markdown", """## ⑥ 다운로드 → Jetson

1. 아래 셀로 GGUF와 점수 파일을 받는다.
2. PC에서 `scp qwen3-safety-situation-Q8_0.gguf hansungai@100.96.35.78:~/models/`
3. Jetson에서 `llama-server -m ~/models/qwen3-safety-situation-Q8_0.gguf ... --port 8081 --jinja`를 켜고
   `python3 llm/eval/eval_situation.py`로 다시 측정한다."""),
    ("code", """from google.colab import files
files.download("situation_scores.json")
files.download(f"{OUT_DIR}-Q8_0.gguf")"""),
]


def cell(kind, text):
    lines = text.splitlines(keepends=True)
    c = {"cell_type": kind, "metadata": {}, "source": lines}
    if kind == "code":
        c.update(execution_count=None, outputs=[])
    return c


nb = {
    "nbformat": 4, "nbformat_minor": 0,
    "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                 "kernelspec": {"name": "python3", "display_name": "Python 3"}},
    "cells": [cell(k, t) for k, t in CELLS],
}
out = Path(__file__).resolve().parent / "finetune_situation.ipynb"
out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
print("wrote", out)
